# alert-to-ticket

[![CD](https://github.com/ariel07/alert-to-ticket/actions/workflows/cd.yml/badge.svg)](https://github.com/ariel07/alert-to-ticket/actions/workflows/cd.yml)

Turns AWS CloudWatch alarms into Jira Service Management tickets, with no one in between.

When an alarm goes off, a Python Lambda function creates a ticket. If the same alarm goes off again or recovers while that ticket is open, the function adds a comment instead of opening a new one.

**Built with:** Python, AWS Lambda, CloudWatch, SNS, SQS, Secrets Manager, AWS SAM, GitHub Actions with OIDC, and the Jira Cloud REST API.

## How it works

```mermaid
flowchart LR
    alarm[CloudWatch alarm] --> topic[SNS topic]
    topic --> fn[Lambda<br/>Python 3.14]
    secret[(Secrets Manager)] -. Jira token .-> fn
    fn --> jira[Jira Service<br/>Management]
    fn -. every attempt failed .-> queue[SQS queue<br/>kept 14 days]
    fn -. JSON logs .-> logs[CloudWatch Logs]
```

| New alarm state | Open ticket for this alarm? | Action |
|---|---|---|
| `ALARM` | No | Create a ticket |
| `ALARM` or `OK` | Yes | Comment on the ticket |
| `OK` | No | Ignore |
| `INSUFFICIENT_DATA` | Either | Ignore |

Each alarm gets its own Jira label, built from a hash of the alarm's ARN. The function searches for that label to find the open ticket.

## Status

- Running in a development stack on AWS. A real CloudWatch alarm created a ticket, and when the alarm recovered, the function added a comment.
- Every pull request must pass CI before it can be merged.
- Every merge to `main` deploys to that stack, and a smoke test then checks that it still works.

## Design choices

**Failures**
- If Jira is rate limiting or does not reply, the error is raised so that Lambda tries again. Other Jira errors are logged, and the next alarm continues.
- If every attempt fails, Lambda sends the event to an SQS queue, which keeps it for 14 days.

**Security**
- The Jira token lives in Secrets Manager. It is never in the code, the template or the logs.
- The function can write logs, read its own secret and send to its own failure queue. Nothing else.
- Jira requests go only to `https://api.atlassian.com`. Redirects are refused, so the token cannot follow one to another site.
- Alarm data and Jira replies are checked before they are used.

**Code layout**
- `app/src/core/` holds the logic: read the alarm, choose the action, build the ticket. It makes no network calls.
- `app/src/infrastructure/` holds the Jira client, the HTTPS transport and the secret reader.
- Dependencies are passed in, so the tests never touch the network.

## CI/CD

```mermaid
flowchart LR
    pr[Pull request] --> ci[CI<br/>4 required checks]
    ci --> merge[Merge to main]
    merge --> deploy[Deploy to dev]
    deploy --> smoke[Smoke test]
```

**Every pull request to `main`** must pass four checks before it can be merged:

| Check | What it runs |
|---|---|
| Lint, format and types | ruff, mypy in strict mode, ShellCheck, checkov and file checks, through pre-commit |
| Unit and integration tests | More than 150 pytest tests |
| Dependency audit | pip-audit |
| Validate and build | `sam validate --lint` on both templates, and `sam build` |

**Every merge to `main`** starts two jobs, one after the other:

| Job | What it does |
|---|---|
| Deploy to dev | Builds the Lambda package and updates the stack |
| Smoke test in dev | Sends three messages to the alarm topic and reads the function's log. A new alarm must create a ticket, the same alarm again must add a comment, and a broken message must be rejected |

If the smoke test fails, the run turns red, and the new version stays in dev. To go back, revert the pull request, and the same pipeline deploys the previous version.

**Security of the pipeline**
- No AWS keys are stored in GitHub. The jobs sign in with OpenID Connect (OIDC) and get temporary credentials, and AWS accepts only jobs that run from `main` in the `dev` environment.
- The deploy role can update only the function. Changes to the rest of the stack, such as its IAM roles, are deployed by hand first.
- GitHub Actions are pinned to full commit hashes, and the workflow token can only read the code.
- CodeQL scans the Python code and the workflows. Dependabot looks for updates every week.

The Lambda's packages are locked in `app/requirements.txt`, with exact versions and file hashes. To change one, edit `app/requirements.in` and run `pip-compile --generate-hashes --strip-extras requirements.in` in the `app/` folder.

## Requirements

- Python 3.14
- AWS SAM CLI 1.176.0, to build and deploy
- AWS CLI version 2, only for the smoke test
- An AWS account and a Jira Cloud site, only to deploy

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate          # Git Bash on Windows: source .venv/Scripts/activate
python -m pip install -r requirements-dev.txt
python -m pip install -r app/requirements.txt

pytest
```

Print the ticket that a sample alarm would create, without calling Jira:

```bash
PYTHONPATH=app python -m scripts.preview_ticket scripts/fixtures/metric_alarm_alarm.json
```

## Deploy it

The stack name and Region are in `samconfig.toml`. The Jira values are passed on the command line, so no account details are stored in the repository.

```bash
sam build
sam deploy --parameter-overrides \
  JiraCloudId=<cloud-id> \
  JiraEmail=<account-email> \
  JiraProjectKey=<project-key> \
  JiraIssueTypeId=<issue-type-id>
```

SAM shows the planned changes and waits for a yes. After the first deploy, open the new secret in the Secrets Manager console and enter a scoped Jira API token on its **Plaintext** tab.

To check the deployment, set the AWS CLI to the same Region and run `bash scripts/smoke_test.sh`. It creates one test ticket, which you can cancel afterwards.

After this first deployment, your own copy on GitHub can deploy too:

1. In `infra/github-access.yaml` and `tests/test_github_access.py`, change the `sub` value to match your repository.
2. Run `sam deploy --config-env github`. It creates the sign-in for GitHub and the deploy role, and shows the role's ARN.
3. On GitHub, create an environment named `dev` that only `main` can use, and add that ARN to it as a secret named `AWS_DEPLOY_ROLE_ARN`.

## Known limits

- Only metric alarms are supported, by design. Composite, log and contributor alarms are recognized, logged and skipped.
- Jira's search needs a moment to find a new ticket, so the same alarm arriving twice within seconds can create two tickets. A retry after a lost reply can do the same. An extra ticket is a smaller problem than a lost alarm.
- The failure queue is set up but has not been tested on AWS yet. Nothing sends an alert when an event lands in it, or when the function logs an error.

## Data

All sample data is synthetic. Tickets are created on a demo Jira site.

## How it was built

I'm a cloud developer, and I built this project to take one service all the way from code to a tested, automatic deployment on AWS. I worked with an AI assistant (Claude), which suggested designs and code in small steps and reviewed my work. I made the decisions, tested every step, and tracked down the problems along the way.

## License

[MIT](LICENSE)

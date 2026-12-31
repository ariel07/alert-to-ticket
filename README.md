# alert-to-ticket

Turns AWS CloudWatch alarms into Jira Service Management tickets, with no one in between.

When an alarm goes off, a Python Lambda function creates a ticket. If the same alarm goes off again or recovers while that ticket is open, the function adds a comment instead of opening a new one.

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

- Running in a development stack on AWS. A real CloudWatch alarm created a ticket, and its recovery added a comment 6 minutes later.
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

## CI

Four checks run on every pull request to `main`, and all four are required:

| Check | What it runs |
|---|---|
| Lint, format and types | ruff, mypy in strict mode, ShellCheck, checkov and file checks, through pre-commit |
| Unit and integration tests | More than 150 pytest tests |
| Dependency audit | pip-audit |
| Validate and build | `sam validate --lint` and `sam build` |

GitHub Actions are pinned to full commit hashes, and the workflow token is read-only.

The Lambda's packages are locked in `app/requirements.txt`, with exact versions and file hashes. To change one, edit `app/requirements.in` and run `pip-compile --generate-hashes --strip-extras requirements.in` in the `app/` folder.

## Requirements

- Python 3.14
- AWS SAM CLI 1.176.0, to build and deploy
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

## Known limits

- Only metric alarms are supported. Other alarm types are logged and skipped.
- Jira's search can lag behind new tickets, so two notifications at almost the same moment can create two tickets. A retry after a lost reply can do the same.
- The failure queue is set up but has not been tested on AWS yet, and nothing sends an alert when an event lands in it.

## Data

All sample data is synthetic. Tickets are created on a demo Jira site.

## How it was built

I built this project to learn DevOps by doing it. I used an AI assistant (Claude) as a mentor: it explained concepts, suggested designs and code in small steps, and reviewed my work. I made the decisions, ran and tested every step, and tracked down the problems along the way.

## License

[MIT](LICENSE)

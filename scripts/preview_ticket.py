"""Preview the Jira ticket that a fixture alarm would create.

Runs offline: It never calls Jira and never reads token.
"""

import argparse
import json
from pathlib import Path

from src.core.alarm import parse_alarm_message
from src.core.ticket import build_issue_payload


def main() -> None:
    """Parse the fixture given on the command line and print the payload."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path, help="alarm message JSON file")
    args = parser.parse_args()

    alarm = parse_alarm_message(args.fixture.read_text(encoding="utf-8"))
    payload = build_issue_payload(alarm, project_key="IT", issue_type_id="10003")
    print(json.dumps(payload, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

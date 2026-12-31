#!/usr/bin/env bash
# Smoke test: send test alarms to the dev stack and check what the function does.
set -euo pipefail

# A new alarm name for every run, so the first message always creates a ticket.
RUN="smoke-test-$(date +%s)"
mkdir -p logs
sed "s/demo-api-errors/$RUN/" scripts/fixtures/metric_alarm_alarm.json > logs/alarm.json

# Ask the stack for the topic's real address.
TOPIC_ARN=$(aws cloudformation describe-stack-resource --stack-name alert-to-ticket-dev --logical-resource-id AlarmTopic --query StackResourceDetail.PhysicalResourceId --output text | tr -d '\r')

# Ask for the function's real name, and note the time before the test.
FUNCTION=$(aws cloudformation describe-stack-resource --stack-name alert-to-ticket-dev --logical-resource-id AlertToTicketFunction --query StackResourceDetail.PhysicalResourceId --output text | tr -d '\r')
START=$(date -u +%Y-%m-%dT%H:%M:%SZ)

# Wait until the function's log shows a text. Give up after about 2 minutes.
wait_for_log() {
  for _ in {1..18}; do
    sleep 5
    NEW_LINES=$(MSYS_NO_PATHCONV=1 aws logs tail "/aws/lambda/$FUNCTION" --since "$START" --format short)
    if grep -q "$1" <<< "$NEW_LINES"; then
      echo "PASS: $1"
      return 0
    fi
  done
  echo "FAIL: the log never showed: $1"
  return 1
}

# Send the new alarm. It must create a ticket.
aws sns publish --topic-arn "$TOPIC_ARN" --message file://logs/alarm.json --query MessageId --output text
wait_for_log "state=ALARM action=create_tickets"

# The same alarm again must add a comment. Jira's search needs time to find the new ticket.
sleep 60
aws sns publish --topic-arn "$TOPIC_ARN" --message file://logs/alarm.json --query MessageId --output text
wait_for_log "state=ALARM action=add_comment"

# A broken message must be rejected.
aws sns publish --topic-arn "$TOPIC_ARN" --message "not an alarm" --query MessageId --output text
wait_for_log "rejected alarm: alarm message is not valid JSON"

echo "Smoke test passed."

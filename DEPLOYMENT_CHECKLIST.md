# Deployment checklist

## Before AWS

- [ ] Create a small monthly AWS Budget alert.
- [ ] Install Python 3.12, AWS CLI v2, AWS SAM CLI, and Git.
- [ ] Run `aws sts get-caller-identity`.
- [ ] Use `us-east-1` consistently for the first deployment.
- [ ] Run `pip install -r requirements-dev.txt`.
- [ ] Run Python compile, unit tests, `cfn-lint template.yaml`, and simulator dry run.

## Deploy

- [ ] Run `sam validate`.
- [ ] Run `sam build`.
- [ ] Run `sam deploy --guided` with stack name `epm`.
- [ ] Accept the explicit warning that the read-only Function URL is public for this demo.
- [ ] Confirm the SNS subscription email.
- [ ] Record the `ReadApiUrl` stack output.
- [ ] Run `scripts/configure_dashboard.py`.
- [ ] Serve `docs/` locally and run the API smoke test.

## Test

- [ ] Healthy profile stays OK and produces no alarm email.
- [ ] Degrading profile shows a rising trend and RUL range before ALARM.
- [ ] Vibration and temperature alarms enter ALARM.
- [ ] One notification is received per alarm transition.
- [ ] Recovery sends a genuine ALARM → OK message.
- [ ] DynamoDB items include state, slope, explanation, and RUL fields.
- [ ] CloudWatch dashboard and Lambda logs show the same run.

## Portfolio

- [ ] Push the repository with a passing GitHub Actions workflow.
- [ ] Enable GitHub Pages from `/docs`.
- [ ] Restrict CORS to the GitHub Pages origin.
- [ ] Add screenshots for healthy, WARN/RUL, ALARM, SNS email, and CI.
- [ ] Record a 2–3 minute narrated demo.
- [ ] Put the architecture, limitations, security note, and teardown in the README.

## Teardown or maintenance

- [ ] Run `sam delete --stack-name epm --region us-east-1` when finished.
- [ ] Check Free Tier/credits and Cost Explorer.
- [ ] If leaving the demo online, periodically verify the public Function URL and budget alerts.

# Explainable Predictive Maintenance on AWS

A serverless portfolio project that ingests synthetic CNC telemetry through **AWS IoT Core**, calculates an explainable vibration trend and a remaining-useful-life range, stores the result in DynamoDB, visualizes it in a browser, and sends transition-based notifications through CloudWatch and SNS.

> This demonstrates an event-driven monitoring architecture and a transparent current-rate projection. It does **not** claim to be a validated machine-learning failure model.

## 🎥 Project Demo

### Explainable Predictive Maintenance on AWS

[![Explainable Predictive Maintenance on AWS – IoT Core, Lambda & CloudWatch](https://img.youtube.com/vi/ChP6dGrRIlg/maxresdefault.jpg)](https://www.youtube.com/watch?v=ChP6dGrRIlg)

▶ **[Watch the Full Project Walkthrough on YouTube](https://youtu.be/ChP6dGrRIlg)**

See how AWS IoT Core, Lambda, DynamoDB, CloudWatch and SNS work together to monitor CNC machine telemetry, explain vibration trends, estimate Remaining Useful Life (RUL), and send automated maintenance alerts.

## What employers can evaluate

| Demonstrates | Deliberately does not claim |
|---|---|
| AWS IoT Core → Lambda → DynamoDB/CloudWatch → SNS architecture | Production RUL accuracy |
| Infrastructure as code with AWS SAM | Universal thresholds for every machine |
| Healthy-vs-degrading discrimination | Measured ROI for a real factory |
| Explainable trend and RUL range | A trained AI/ML model |
| Tests, CI validation, least-privilege publisher policy, and teardown | Production authentication on the public demo API |

## Architecture

```mermaid
flowchart LR
  S[simulate.py] -->|HTTPS publish / SigV4| I[AWS IoT Core]
  I --> R[IoT Rule]
  R --> C[Compute Lambda]
  C --> D[(DynamoDB)]
  C --> M[CloudWatch custom metrics]
  M --> A[CloudWatch alarms]
  A --> N[SNS email]
  D --> API[Read API Lambda URL]
  API --> UI[Static dashboard / GitHub Pages]
```

## Important implementation choices

- Standard-resolution custom metrics and 60-second CloudWatch alarm periods.
- RUL is a range based on the least-squares vibration slope over the latest readings.
- SNS payload filtering delivers ALARM events and genuine ALARM → OK recoveries while suppressing an initial INSUFFICIENT_DATA → OK message.
- Lambda Function URL CORS is configured in SAM only; the handler does not add duplicate CORS headers.
- DynamoDB TTL deletes demo readings automatically.
- The static site falls back to a clearly labelled bundled snapshot when no live data exists.

## Prerequisites

- AWS account
- Python 3.12+
- AWS CLI v2
- AWS SAM CLI
- Git
- An authenticated AWS CLI profile with permission to deploy the stack

Verify your shell identity:

```bash
aws sts get-caller-identity
aws configure get region
```

Use one region everywhere. The examples use `us-east-1`.

## 1. Cost guardrail

Before deployment, create a small monthly AWS Budget alert. This project is low-volume, but a budget is still part of the engineering story.

## 2. Local validation

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1

pip install boto3 cfn-lint
python -m py_compile app.py read_api.py simulate.py
python -m unittest discover -s tests -v
cfn-lint template.yaml
python simulate.py --dry-run --profile degrading
```

The dry run should climb from OK to WARN to ALARM and then recover without contacting AWS.

## 3. Deploy the AWS backend

```bash
sam validate
sam build
sam deploy --guided
```

Recommended guided answers:

- Stack name: `epm`
- Region: `us-east-1`
- `AlertEmail`: your email address
- `DashboardAllowedOrigin`: `*` for the first local test
- Allow IAM role creation: `Y`
- Confirm changes before deploy: `Y`
- Save arguments to `samconfig.toml`: `Y`

Confirm the single SNS subscription email after the stack is created.

Get the outputs:

```bash
aws cloudformation describe-stacks \
  --stack-name epm \
  --region us-east-1 \
  --query "Stacks[0].Outputs" \
  --output table
```

## 4. Configure and open the dashboard

```bash
python scripts/configure_dashboard.py --stack epm --region us-east-1
python -m http.server 8000 --directory docs
```

Open `http://localhost:8000`.

Smoke-test the API directly:

```bash
READ_API_URL=$(aws cloudformation describe-stacks \
  --stack-name epm --region us-east-1 \
  --query "Stacks[0].Outputs[?OutputKey=='ReadApiUrl'].OutputValue" \
  --output text)
python scripts/smoke_test.py "$READ_API_URL"
```

## 5. Publish telemetry

Your current AWS CLI identity needs `iot:Publish` for `factory/cnc/line3`. If your personal sandbox identity already has administrator permissions, the first run will work. For a least-privilege identity, render the provided publisher policy:

```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
python scripts/render_publisher_policy.py \
  --account-id "$ACCOUNT_ID" \
  --region us-east-1
```

Attach `publisher-policy.resolved.json` to the IAM user or role that runs the simulator.

Healthy test:

```bash
python simulate.py --profile healthy --region us-east-1
```

Expected result: dashboard remains OK, no alarm notification.

Degrading test:

```bash
python simulate.py --profile degrading --region us-east-1
```

Expected result: the dashboard shows a rising slope and shrinking RUL range before the CloudWatch alarm notification. Later readings cross the critical threshold and then recover.

## 6. Verify each layer

```bash
aws logs tail /aws/lambda/epm-compute --since 10m --region us-east-1

aws cloudwatch describe-alarms \
  --alarm-name-prefix epm- \
  --region us-east-1 \
  --query "MetricAlarms[].{Name:AlarmName,State:StateValue}" \
  --output table

aws dynamodb query \
  --table-name epm-readings \
  --key-condition-expression "pk = :machine" \
  --expression-attribute-values '{":machine":{"S":"CNC-Line3"}}' \
  --scan-index-forward false \
  --limit 5 \
  --region us-east-1
```

In the AWS console, also inspect:

- IoT Core → Message routing → Rules
- CloudWatch → Metrics → `Factory/CNC`
- CloudWatch → Dashboards → `epm-Factory-Monitor`
- DynamoDB → Tables → `epm-readings`
- Lambda → `epm-compute` and `epm-read-api`

## 7. Publish the frontend with GitHub Pages

1. Create a public GitHub repository and push this project.
2. In repository **Settings → Pages**, choose **Deploy from a branch**.
3. Select branch `main` and folder `/docs`.
4. After Pages is enabled, keep `docs/config.js` committed so the page can reach the public read API.
5. Restrict CORS from `*` to your Pages origin, for example `https://YOUR-NAME.github.io`:

```bash
sam deploy --parameter-overrides \
  AlertEmail=YOUR_EMAIL \
  DashboardAllowedOrigin=https://YOUR-NAME.github.io
```

The Pages site uses a bundled snapshot when the one-hour DynamoDB TTL has removed the live run, so recruiters still see the intended UI without the page pretending the snapshot is live.

## 8. Portfolio evidence

Capture these four items:

1. Healthy run: green state and no alarm.
2. Mid-degradation: WARN state with a visible RUL range.
3. ALARM state plus the SNS email.
4. CloudFormation/SAM stack and passing GitHub Actions workflow.

A strong demo narration is: **“The system does not just alert at the threshold. It estimates how many readings remain at the current trend, explains the exact value and slope, and sends only state-transition notifications.”**

## Security note

The Function URL uses `AuthType: NONE` so a public static page can read synthetic demo data. It is read-only and concurrency-limited, but it is still public. A production version should use authenticated API access, restricted CORS, abuse protection, and equipment-specific thresholds.

## Teardown

```bash
sam delete --stack-name epm --region us-east-1
aws freetier get-free-tier-usage --region us-east-1
```

The SAM stack also owns the Lambda log groups, so deletion removes them rather than leaving logs behind.

## Current managed-ML extension

The deterministic analysis is intentionally auditable. With real historical equipment data, replace only the analysis step with AWS IoT SiteWise native anomaly detection or a SageMaker model while retaining the ingestion, storage, alerting, and presentation layers.

## Troubleshooting notes

- **Publish succeeds but no data appears:** verify the simulator and stack use the same Region.
- **Browser reports a CORS error:** rerun `scripts/configure_dashboard.py`, check `docs/config.js`, and make sure `DashboardAllowedOrigin` matches the page origin exactly.
- **Unexpected initial OK email immediately after deployment:** SNS subscription filter changes can be eventually consistent. Check that the subscription shows `FilterPolicyScope=MessageBody` and the `$or` filter before recording the final demo.
- **No RUL appears:** at least four readings are required and the slope must be above the noise threshold.
- **Alarm remains INSUFFICIENT_DATA:** check that the metric dimension is exactly `MachineId=CNC-Line3`.

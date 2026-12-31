# AutoBlueprint on AWS: private-access infrastructure lab

> **Prepared and tested locally, not deployed to AWS.** The repository includes
> a working application container, AWS infrastructure configuration and an
> opt-in deployment workflow. Mock tests validate the configuration and
> rollback logic but do not prove IAM authorization, cloud-init, SSM,
> CloudWatch delivery, ECR scanning or an actual EC2 deployment works. The
> owner must authorize provisioning and pay any resulting charges before
> running the real AWS steps. Do not run the real steps merely to inspect the
> code.

## Goal and architecture

This is a cost-conscious, single-instance infrastructure and operations
portfolio lab. The existing FastAPI and React application is stateless and
already packaged together in a tested non-root Docker image. It needs no
database, paid API, custom domain, load balancer or NAT gateway.

The EC2 instance lives in an isolated VPC and an outbound internet-enabled
subnet, with an automatically assigned public IPv4 solely for outbound
connectivity. **No ingress is permitted by its security group**, and Docker
publishes the application to host loopback only. A signed-in, authorized
operator can access the demo through AWS Systems Manager Session Manager
local port forwarding; the application is not a public website.

```mermaid
flowchart LR
    Operator["Authorized operator\nAWS CLI + Session Manager plugin"]
    GH["GitHub Actions\nmanual protected aws-demo environment"]
    STS["AWS STS\nOIDC temporary role"]
    ECR["Private Amazon ECR\nimmutable, scanned images"]
    SSM["AWS Systems Manager\nprivate demo access + digest-only deploy"]
    CW["CloudWatch\n7-day application logs + EC2 alarms"]
    subgraph VPC["Dedicated VPC 10.20.0.0/16"]
        IGW["Internet gateway\noutbound only by SG"]
        subgraph Subnet["Subnet 10.20.1.0/24"]
            EC2["t3.small AL2023 EC2\nIMDSv2, encrypted gp3, no inbound"]
            App["Non-root AutoBlueprint container\n127.0.0.1:8000"]
            EC2 --> App
        end
        EC2 -->|HTTPS outbound| IGW
    end
    GH -->|OIDC| STS
    STS -->|Scoped role| GH
    GH -->|Tested image push| ECR
    GH -->|SSM SendCommand\nexact doc + target| SSM
    Operator -->|SSM tunnel| SSM
    EC2 <-->|Agent outbound HTTPS| SSM
    EC2 -->|Pull by digest| ECR
    EC2 -->|stdout/stderr + basic EC2 metrics| CW
```

```mermaid
sequenceDiagram
    participant G as Protected GitHub workflow
    participant E as ECR
    participant S as SSM custom command
    participant H as EC2 deployment script
    G->>G: Build and smoke-test exact image
    G->>E: Push immutable tag, resolve sha256 digest
    G->>S: Send digest only
    S->>H: Execute fixed command
    H->>E: Pull repository@sha256
    H->>H: Start separate loopback candidate on 18000
    alt Candidate healthy
        H->>H: Preserve and stop previous container
        H->>H: Start new container on 8000 and health-check
        alt New deployment healthy
            H->>H: Save current/prior digest and remove backup
            H-->>G: Success
        else New deployment unhealthy
            H->>H: Remove new container and restore previous
            H-->>G: Failure, rollback outcome logged
        end
    else Candidate unhealthy
        H->>H: Remove candidate; keep current app
        H-->>G: Failure
    end
```

## Infrastructure and security controls

| Component | Implementation |
| --- | --- |
| VPC/subnet | Dedicated network, Internet Gateway, default route, public IPv4; security group has zero ingress and allows TCP/443 egress only. DNS for the VPC resolver is provided by AWS. |
| EC2 | Pinned standard AL2023 x86_64 AMI, t3.small with standard CPU credits, 16 GiB encrypted gp3 and deletion on termination. Basic monitoring; no key pair, no SSH. |
| Image | Private ECR repository, immutable tags, scan on push (non-blocking, not a vulnerability gate), AES-256 encryption; deploy by exact manifest digest. |
| Runtime | Non-root UID 10001, read-only root filesystem, bounded tmpfs, no Linux capabilities, no-new-privileges, localhost bind, Docker health check. |
| Instance IAM | AWS standard managed SSM instance-core policy for agent registration; repository-scoped ECR pull and log-group-scoped CloudWatch write policy. No app AWS credentials. |
| Workflow IAM | GitHub OIDC with exact repository and environment subject plus STS audience; short-lived sessions; ECR push and SSM command restricted to the lab's repository, fixed deployment document and instance. No generic SSM shell command or IAM-management privilege. |
| Monitoring | Application stdout/stderr forwarded via Docker awslogs driver; 7-day retention, CPU and status-check alarms. |
| Deployment | Manual workflow only; GitHub environment approval, exact confirmation string, separate enable variable, immutable digest, candidate health test and automatic rollback. |

AWS authorization rules require all-resource permissions for
`ecr:GetAuthorizationToken` and `ssm:GetCommandInvocation`; these actions are
separate from scoped ECR and SSM mutation permissions. The standard SSM agent
policy is AWS-managed, not an unrestricted administrator policy.

This is not production HA: one instance/AZ, brief downtime during port handoff,
no external uptime monitoring, horizontal scaling, WAF or persistent application
storage. Session Manager traffic is encrypted, but AWS does not record the
contents of port-forwarded data in session logs. The app should remain demo-only,
and no real customer credentials or sensitive plans should be submitted.

## 1. Validate offline (safe; no AWS account needed)

Install Terraform 1.17.3 and run these checks. The provider installation uses
HashiCorp's public registry and does not need AWS credentials. The test file
uses a mocked AWS provider and only `command = plan`.

```bash
cd infra/aws
terraform fmt -check -recursive
terraform init -backend=false -input=false -lockfile=readonly
terraform validate
terraform test
bash tests/test_deploy.sh
```

The Bash harness uses mocked `aws`, `docker`, and app health responses, not a
real daemon. It covers first deploy, healthy replacement, idempotency, candidate
failure before cutover, failed replacement rollback, pull failure, failed
initial deployment, invalid input, foreign running container, stale candidate,
failed metadata commit (including an unexpected directory), and cleanup-only
failure after commit.
No AWS account configuration is exercised by those tests. The existing
`AutoBlueprint CI` tests the real container separately on GitHub Actions.
`AWS infrastructure checks (mocked)` is the infrastructure validation workflow.

## 2. Owner-only: approve and provision a temporary lab

**This section incurs AWS charges.** Do not run until the account owner approves
the estimate below, checks account service quotas and chosen region, and sets a
budget. Use a dedicated sandbox account with MFA and an existing trusted admin
or provisioning identity. Never provide access keys in GitHub, in files committed
to Git, or in chat. The deployment workflow cannot provision infrastructure.

The commands below are for a future authorized AWS session. Use the AWS CLI
authenticated locally through the owner's normal secure method (for example IAM
Identity Center) and confirm the intended account and region before planning.

```bash
export AWS_REGION=ap-south-1
aws sts get-caller-identity
# Public AWS parameter identifies an AL2023 standard x86_64 AMI.
# Copy the returned AMI ID into terraform.tfvars to pin that release.
aws ssm get-parameter \
  --region "$AWS_REGION" \
  --name /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 \
  --query Parameter.Value --output text

cd infra/aws
cp terraform.tfvars.example terraform.tfvars
# Edit the account ID and pinned AMI to the actual values, never commit the file.
```

The AWS account must have an IAM identity provider for GitHub Actions. The
configuration creates one when none is supplied. If the account already has an
OIDC provider at `https://token.actions.githubusercontent.com`, set its exact
ARN in `existing_oidc_provider_arn` so this lab does not manage or delete it.
Check that the AMI is the official standard Amazon Linux 2023 x86_64 image with
SSM Agent and AWS CLI v2 installed. The EC2 user data installs Docker from the
system package repository and starts the agent; ensure the SSM Agent is version
3.3.2746.0 or newer, otherwise digest deployment fails closed.

```bash
terraform init -input=false -lockfile=readonly
terraform plan -out=demo.tfplan
terraform show demo.tfplan
# STOP. Check account, region, resource list, zero ingress and costs.
# Only the owner runs this next command after reviewing and approving the plan.
terraform apply demo.tfplan
terraform output
```

Local state is suitable only for a single-owner lab; it is ignored from Git and
must be backed up securely. A team or production stack should use a managed,
encrypted remote backend and locking. Never publish plan files, state or
credential material. Updates to bootstrap content or AMI replace the instance;
review every later plan, refresh workflow variables after replacement, and
redeploy the tested digest only after approval.

## 3. Owner-only: configure the protected GitHub environment

Create a GitHub environment named **aws-demo** in this repository's Settings.
Restrict permitted deployment branches to **main** only, enable required
reviewers and use the available deployment protection rules. Do not set the
enable flag until the owner has reviewed the AWS role, account and budget. If
environment protection cannot be configured, leave deployment disabled.

Set these protected environment variables and identifier secrets. No AWS access keys are needed:

| Variable | Value |
| --- | --- |
| `AWS_DEMO_DEPLOY_ENABLED` | Initially `false`; change to `true` only after approval |
| `AWS_REGION` | Terraform output `aws_region` |
| `AWS_ACCOUNT_ID` (**environment secret**) | The approved 12-digit account |
| `AWS_DEPLOY_ROLE_ARN` (**environment secret**) | Terraform output `github_deploy_role_arn` |
| `AWS_ECR_REPOSITORY` | Terraform output `ecr_repository` |
| `AWS_INSTANCE_ID` (**environment secret**) | Terraform output `instance_id` |
| `AWS_DEPLOY_DOCUMENT` | Terraform output `ssm_document_name` |

The trust policy defaults to
`repo:RandellRonald/AutoBlueprint:environment:aws-demo`. If the repository's
GitHub OIDC configuration uses immutable subject identifiers, set
`github_oidc_subject` to the exact subject for this repo/environment instead.
Do not broaden it with a wildcard. GitHub OIDC environment subjects omit the
branch, so the main-only environment protection rule is important. The deploy job
only runs approved trusted main code. Build/smoke and credential exchange run
in the same job; this does not create a credential-isolated build boundary.
Never approve unreviewed or untrusted code.

After cloud-init completes, open **Actions → AWS demo deploy (opt-in) → Run
workflow** on `main`; type `DEPLOY_DEMO`, leave the optional digest empty, and
review/approve the protected environment. This workflow builds the app, runs the
existing packaged-app HTTP smoke test on the exact image, exchanges OIDC for
short-lived AWS credentials, pushes an immutable tag, resolves its digest and
invokes the custom SSM command. It polls for an actual terminal command result;
it fails rather than claiming success if a result cannot be observed.

A new build uses a unique commit/run/attempt tag, so it cannot silently replace
an existing immutable ECR tag. Base image tags may change across builds; the
deployed content digest identifies the exact artifact that was built and tested.
A first deployment has no prior image to restore. Future failed preflight
checks leave the old app untouched; a failed cutover attempts a health-checked
rollback and returns failure even if recovery succeeds.

## 4. Verify using the application's private-access entry point

These commands are for the approved demo instance only. Install the AWS CLI and
[Session Manager plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html).
An operator identity needs narrow permission to start a port-forwarding session
on the selected instance and document and to end their own sessions.

```bash
INSTANCE_ID="$(terraform -chdir=infra/aws output -raw instance_id)"
aws ssm start-session \
  --region ap-south-1 \
  --target "$INSTANCE_ID" \
  --document-name AWS-StartPortForwardingSession \
  --parameters '{"portNumber":["8000"],"localPortNumber":["8000"]}'
```

With that tunnel open, on the local computer:

```bash
curl --fail http://127.0.0.1:8000/healthz
python3 scripts/smoke_packaged_app.py http://127.0.0.1:8000
```

Open `http://127.0.0.1:8000` in the browser and verify the UI and generate a
sample blueprint. Save a sanitized screenshot of the health check, UI, GitHub
deployment run and CloudWatch evidence; record the date, exact digest and
actual measured costs. Do not expose account identifiers, tokens, users or
client data. Close the tunnel when finished.

The SSM tunnel is for authorized demo access, not a publicly accessible URL.
Only an actual cloud run and these checks can support a claim of AWS deployment.

## 5. Monitor, recover, and roll back

For the authorized owner, inspect CloudWatch Logs and alarms in the console.
Application stdout/stderr are collected into `/autoblueprint/demo` (7-day
retention) by Docker's CloudWatch driver. Example owner-only diagnostic:

```bash
aws logs tail /autoblueprint/demo --region ap-south-1 --since 15m
aws cloudwatch describe-alarms --region ap-south-1 \
  --alarm-name-prefix autoblueprint-demo
```

Two basic EC2 alarms provide CPU/status-check visibility; there are no notification
actions configured and no continuous application uptime probe. No memory or disk
custom agent is included. Missing metrics while stopped are non-breaching; alarm
states alone do not prove application health. A user-facing health probe is
required through SSM after deployment.

For manual rollback, find the earlier **known healthy image digest** in the
deployment run summary or the host's root-owned
`/var/lib/autoblueprint/deployment-state` (`previous=`). Confirm the digest still exists in the
private ECR repository and choose that exact digest as the workflow's optional
`existing_digest`; retain the confirmation and environment approval. That path
verifies the digest exists, uses the same fixed SSM document and repeats the
candidate/cutover health checks without building a new image. Preserve the old
digest while retaining rollback capability.

If a deployment or rollback is interrupted, first inspect the SSM command
status. A forced termination may leave a candidate or prior container behind;
the script refuses to overwrite a stale candidate/backup. An authorized
administrator may use an SSM administrative session to inspect `docker ps -a`,
`docker inspect`, `cloud-init status --long` and the application logs. Verify
which container and digest is healthy before removing or renaming anything.
Do not rerun commands repeatedly or delete the prior container blindly.
The `deployment-state` file commits both digests in one atomic rename only after
the replacement passes health checks. A failed metadata write attempts rollback;
a cleanup-only failure after commit keeps the healthy app and the prior container
for manual review.

Each app/candidate container is limited to 640 MiB RAM (no additional swap),
0.75 CPU and 128 processes. Two simultaneous containers thus leave room on the
2 GiB t3.small for the OS, Docker and SSM. The resource limits are unverified
under real load; request-size and domain-specific input validation also remain
follow-up hardening before considering public exposure.

The 16 GiB host disk is intentionally small. After verifying current and previous
digests in `deployment-state`, inspect `docker system df` and
`docker image ls --digests` in a trusted SSM admin session. Remove only individually
reviewed unused **demo ECR** `repository@sha256:...` references with
`docker image rm <specific-unused-reference>`; retain current and previous and
any image referenced by a container. Do not use blind `docker system prune` or
`docker image prune -a`; do not force removal. ECR retention is separate, and
previous known healthy digests must remain available for rollback. Inspect ECR
scan findings as an owner before approval; scan-on-push alone is not a deployment
security gate.

## 6. Estimated cost (ap-south-1, Mumbai; USD)

Illustrative on-demand pricing verified 2026-12-31 using AWS public regional
price lists. No free-tier or promotional credits are assumed. Prices are
estimates, not a quote or billing guarantee. The demo has no NAT gateway, ALB,
RDS, EKS, EIP or other deliberately always-billed infrastructure.

| Billable item | Rate | Always-on 730h/month | Temporary 4h lab, then fully deleted |
| --- | ---: | ---: | ---: |
| Linux shared t3.small | $0.0224/hr | $16.35 | $0.0896 |
| In-use public IPv4 | $0.005/hr | $3.65 | $0.02 |
| 16 GiB single-AZ gp3 root storage | $0.0912/GB-month | $1.46 | ~$0.0080 |
| Private ECR image storage (assume total 1 GB) | $0.10/GB-month | $0.10 | ~$0.0006 |
| Standard CloudWatch log ingestion | $0.67/GB | $0.67 (1 GB) | $0.067 (0.1 GB) |
| CloudWatch log storage | $0.03/GB-month | ~$0.0075 (0.25 GB-month) | <$0.001 (0.1 GB for 4h) |
| Two standard CloudWatch metric alarms | $0.10/alarm-month | $0.20 | ~$0.0011 prorated |
| **Illustrative subtotal** | | **~$22.44/month** | **~$0.19 for 4h; ~$0.39 if conservatively budgeting both alarm-months** |

The 4-hour example assumes all resources are actually deleted at the end,
storage is prorated using 730 hours/month, and little data is transferred.
Billing granularity, image size, log volume, taxes, cross-region/internet data
transfer, query scanning, enhanced ECR scans if enabled on the account, and
other account-level features can increase the total. Budget more than the
estimate; costs are not guaranteed to be zero. T3 standard CPU credits avoid
surplus credit charges, but may throttle the application under heavy CPU load.

Stopping the EC2 instance normally stops compute and automatically assigned
IPv4 charges, but EBS storage, retained ECR images/logs, alarms and other
resources can still cost money. Reduce lab runtime and destroy the stack after
collecting evidence.

### Official pricing sources

Public anonymous AWS price-list files (not account billing data; retrieved
2026-12-31):

- [EC2 ap-south-1 offer](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/ap-south-1/index.json), published 2026-12-29: shared Linux t3.small SKU `QYQXSB5RHTECU8TP`; single-AZ gp3 storage SKU `D7RMW443YWTMZ4V5`.
- [ECR ap-south-1 offer](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonECR/current/ap-south-1/index.json), published 2026-12-10: storage SKU `WRGBK4S2T45GRPMB`.
- [CloudWatch ap-south-1 offer](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonCloudWatch/current/ap-south-1/index.json), published 2026-12-17: standard logs `JBQP6QEETS2BK5DQ`; storage `M9PG5USRE2QBB6FU`; standard alarms `MBFPHE42AKJWSCZH`.
- [AWS VPC public IPv4 pricing](https://aws.amazon.com/vpc/pricing/).
- [AWS EBS pricing](https://aws.amazon.com/ebs/pricing/).
- [Systems Manager pricing](https://aws.amazon.com/systems-manager/pricing/) (standard EC2 Session Manager sessions are not a separate session charge; associated logs and data can be billable).

## 7. Owner-only teardown

1. Disable `AWS_DEMO_DEPLOY_ENABLED` and ensure no deployment is running; close
   all SSM sessions. Export sanitized evidence and keep only files you are
   authorized to retain.
2. Review the ECR image list for **this exact demo repository**; it is configured
   with `force_delete = false` to prevent accidental image destruction. Only
   after confirming that no other user needs its images, delete the listed
   lab image digests individually using the AWS console or documented ECR CLI.
   Do not delete a shared repository or an unrelated image.
3. Under the approved account and region, propose the Terraform destroy plan,
   verify that only the demo stack is included, and explicitly approve it.
   If this lab manages an account-wide OIDC provider, ensure no other GitHub role
   depends on it before deletion; reused providers are intentionally unmanaged.

```bash
cd infra/aws
terraform plan -destroy -out=destroy.tfplan
terraform show destroy.tfplan
# STOP. Confirm all destroy effects and costs before the owner applies.
terraform apply destroy.tfplan
terraform state list
```

4. Confirm the EC2 instance and encrypted root EBS volume are terminated/deleted,
   the auto-assigned IPv4 is released, ECR repo/images and log group/alarms are
   gone, and the VPC/network/IAM/SSM resources managed by the stack are deleted.
   Recheck the AWS billing dashboard later because charges may be delayed.
5. Remove this demo's GitHub environment configuration or leave it disabled.
   Store or remove local state backups/plan files securely, according to your
   retention decision. Never commit them.

## References

- [Terraform provider mocking](https://developer.hashicorp.com/terraform/language/tests/mocking)
- [GitHub OIDC for AWS and environment conditions](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)
- [AWS Session Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager.html)
- [Start a session and port forwarding](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html)
- [SSM secure String parameters](https://docs.aws.amazon.com/systems-manager/latest/userguide/documents-syntax-data-elements-parameters.html)
- [AWS Systems Manager service authorization reference](https://docs.aws.amazon.com/service-authorization/latest/reference/list_awssystemsmanager.html)
- [Amazon Linux 2023 package management](https://docs.aws.amazon.com/linux/al2023/ug/package-management.html)
- [Docker awslogs logging driver](https://docs.docker.com/engine/logging/drivers/awslogs/)

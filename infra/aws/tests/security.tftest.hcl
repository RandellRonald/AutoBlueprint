# Every run is a mocked PLAN. Terraform does not call AWS or create resources.
mock_provider "aws" {
  mock_resource "aws_ecr_repository" {
    override_during = plan
    defaults = {
      arn            = "arn:aws:ecr:ap-south-1:123456789012:repository/autoblueprint-demo"
      repository_url = "123456789012.dkr.ecr.ap-south-1.amazonaws.com/autoblueprint-demo"
    }
  }

  mock_resource "aws_instance" {
    override_during = plan
    defaults = {
      id  = "i-0123456789abcdef0"
      arn = "arn:aws:ec2:ap-south-1:123456789012:instance/i-0123456789abcdef0"
    }
  }

  mock_resource "aws_ssm_document" {
    override_during = plan
    defaults = {
      arn = "arn:aws:ssm:ap-south-1:123456789012:document/autoblueprint-demo-deploy-digest"
    }
  }

  mock_resource "aws_iam_openid_connect_provider" {
    override_during = plan
    defaults = {
      arn = "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
    }
  }
}

variables {
  aws_account_id = "123456789012"
  ami_id         = "ami-0123456789abcdef0"
}

run "private_application_and_cost_controls" {
  command = plan

  assert {
    condition     = length(aws_security_group.demo.ingress) == 0
    error_message = "No ingress, including SSH or application port, is allowed."
  }

  assert {
    condition     = length(aws_security_group.demo.egress) == 1 && one(aws_security_group.demo.egress).from_port == 443 && one(aws_security_group.demo.egress).to_port == 443 && one(aws_security_group.demo.egress).protocol == "tcp"
    error_message = "Outbound service access must be HTTPS-only."
  }

  assert {
    condition     = aws_instance.demo.instance_type == "t3.small" && one(aws_instance.demo.credit_specification).cpu_credits == "standard" && aws_instance.demo.monitoring == false
    error_message = "Demo uses standard CPU credits and basic monitoring."
  }

  assert {
    condition     = one(aws_instance.demo.root_block_device).encrypted == true && one(aws_instance.demo.root_block_device).delete_on_termination == true && one(aws_instance.demo.root_block_device).volume_size == 16
    error_message = "Demo storage must be encrypted, bounded and deleted with the instance."
  }

  assert {
    condition     = one(aws_instance.demo.metadata_options).http_tokens == "required" && one(aws_instance.demo.metadata_options).http_put_response_hop_limit == 1
    error_message = "Require IMDSv2 with hop limit 1."
  }

  assert {
    condition     = aws_ecr_repository.app.image_tag_mutability == "IMMUTABLE" && one(aws_ecr_repository.app.image_scanning_configuration).scan_on_push == true && aws_ecr_repository.app.force_delete == false
    error_message = "Immutable tags, scan-on-push and non-destructive default deletion required."
  }

  assert {
    condition     = aws_cloudwatch_log_group.app.retention_in_days == 7
    error_message = "Logs must have bounded retention."
  }

  assert {
    condition     = aws_cloudwatch_metric_alarm.cpu.metric_name == "CPUUtilization" && aws_cloudwatch_metric_alarm.status.metric_name == "StatusCheckFailed"
    error_message = "EC2 operational alarms must exist."
  }
}

run "exact_oidc_and_digest_only" {
  command = plan

  assert {
    condition     = jsondecode(aws_iam_role.github.assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:sub"] == "repo:RandellRonald/AutoBlueprint:environment:aws-demo"
    error_message = "Trust must use the exact repo/environment subject."
  }

  assert {
    condition     = jsondecode(aws_iam_role.github.assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:aud"] == "sts.amazonaws.com"
    error_message = "Only the STS audience is allowed."
  }

  assert {
    condition     = jsondecode(aws_ssm_document.deploy.content).parameters.ImageDigest.allowedPattern == "^sha256:[0-9a-f]{64}$" && jsondecode(aws_ssm_document.deploy.content).parameters.ImageDigest.interpolationType == "ENV_VAR"
    error_message = "The deploy document may accept only a validated digest via environment variable."
  }

  assert {
    condition     = length(jsondecode(aws_iam_role_policy.deploy.policy).Statement[2].Resource) == 2 && contains(jsondecode(aws_iam_role_policy.deploy.policy).Statement[2].Resource, "arn:aws:ssm:ap-south-1:123456789012:document/autoblueprint-demo-deploy-digest") && contains(jsondecode(aws_iam_role_policy.deploy.policy).Statement[2].Resource, "arn:aws:ec2:ap-south-1:123456789012:instance/i-0123456789abcdef0")
    error_message = "SSM SendCommand must be scoped to the exact document and instance."
  }

  assert {
    condition     = jsondecode(aws_iam_role_policy.instance_app.policy).Statement[1].Resource == "arn:aws:ecr:ap-south-1:123456789012:repository/autoblueprint-demo"
    error_message = "The node may pull only from this ECR repository."
  }
}

run "reuse_existing_provider" {
  command = plan
  variables {
    existing_oidc_provider_arn = "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
  }

  assert {
    condition     = length(aws_iam_openid_connect_provider.github) == 0
    error_message = "Reusing an account-wide identity provider must not create a duplicate."
  }
}

run "reject_wildcard_oidc" {
  command = plan
  variables {
    github_oidc_subject = "repo:RandellRonald/*"
  }
  expect_failures = [var.github_oidc_subject]
}

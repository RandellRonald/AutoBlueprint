output "instance_id" {
  value       = aws_instance.demo.id
  description = "Systems Manager target; no direct inbound application or SSH access."
}

output "ecr_repository" {
  value       = aws_ecr_repository.app.name
  description = "Repository name for deployment workflow variable AWS_ECR_REPOSITORY."
}

output "ecr_repository_url" {
  value       = aws_ecr_repository.app.repository_url
  description = "Private ECR repository URL for published immutable images."
}

output "github_deploy_role_arn" {
  value       = aws_iam_role.github.arn
  description = "Role ARN for deployment workflow variable AWS_DEPLOY_ROLE_ARN."
}

output "ssm_document_name" {
  value       = aws_ssm_document.deploy.name
  description = "Custom digest-only SSM deployment document name."
}

output "log_group" {
  value       = aws_cloudwatch_log_group.app.name
  description = "Application stdout/stderr streams with seven-day retention."
}

output "aws_region" {
  value       = var.aws_region
  description = "AWS deployment region."
}

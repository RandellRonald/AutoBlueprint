variable "aws_region" {
  description = "Commercial AWS region in which to create this single-instance demo."
  type        = string
  default     = "ap-south-1"

  validation {
    condition     = can(regex("^[a-z]{2}(-[a-z]+)+-[0-9]+$", var.aws_region))
    error_message = "Set an AWS region such as ap-south-1."
  }
}

variable "aws_account_id" {
  description = "Expected AWS account ID. This prevents deploying in an unintended account."
  type        = string

  validation {
    condition     = can(regex("^[0-9]{12}$", var.aws_account_id))
    error_message = "Provide exactly 12 decimal digits."
  }
}

variable "ami_id" {
  description = "Pinned Amazon Linux 2023 standard x86_64 AMI ID for the selected region."
  type        = string

  validation {
    condition     = can(regex("^ami-[0-9a-f]{8,17}$", var.ami_id))
    error_message = "Provide an AL2023 AMI ID for the target region."
  }
}

variable "existing_oidc_provider_arn" {
  description = "Optional ARN of an existing GitHub Actions OIDC provider in this AWS account. Null creates a provider managed by this stack."
  type        = string
  default     = null

  validation {
    condition     = var.existing_oidc_provider_arn == null ? true : var.existing_oidc_provider_arn == "arn:aws:iam::${var.aws_account_id}:oidc-provider/token.actions.githubusercontent.com"
    error_message = "Use only the GitHub Actions OIDC provider in the target account."
  }
}

variable "github_oidc_subject" {
  description = "Exact subject for this repo's protected aws-demo GitHub environment. Only override for the repo's verified immutable-ID format."
  type        = string
  default     = "repo:RandellRonald/AutoBlueprint:environment:aws-demo"

  validation {
    condition     = can(regex("^repo:RandellRonald(@[0-9]+)?/AutoBlueprint(@[0-9]+)?:environment:aws-demo$", var.github_oidc_subject))
    error_message = "Use an exact GitHub subject for RandellRonald/AutoBlueprint environment aws-demo; wildcards are not allowed."
  }
}

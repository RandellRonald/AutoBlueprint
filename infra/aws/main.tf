locals {
  name       = "autoblueprint-demo"
  repository = "autoblueprint-demo"
  log_group  = "/autoblueprint/demo"
  logs_arn   = "arn:aws:logs:${var.aws_region}:${var.aws_account_id}:log-group:${local.log_group}"
}

resource "aws_vpc" "demo" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = { Name = local.name }
}

resource "aws_subnet" "demo" {
  vpc_id                  = aws_vpc.demo.id
  cidr_block              = "10.20.1.0/24"
  map_public_ip_on_launch = false

  tags = { Name = "${local.name}-outbound" }
}

resource "aws_internet_gateway" "demo" {
  vpc_id = aws_vpc.demo.id

  tags = { Name = local.name }
}

resource "aws_route_table" "demo" {
  vpc_id = aws_vpc.demo.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.demo.id
  }

  tags = { Name = local.name }
}

resource "aws_route_table_association" "demo" {
  subnet_id      = aws_subnet.demo.id
  route_table_id = aws_route_table.demo.id
}

resource "aws_security_group" "demo" {
  name        = local.name
  description = "No inbound rules: outbound HTTPS for Systems Manager, ECR, logs and updates"
  vpc_id      = aws_vpc.demo.id
  ingress     = []

  egress {
    description = "HTTPS only (SSM, ECR/S3, CloudWatch, package repositories)"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = local.name }
}

resource "aws_ecr_repository" "app" {
  name                 = local.repository
  image_tag_mutability = "IMMUTABLE"
  force_delete         = false

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "AES256"
  }
}

resource "aws_cloudwatch_log_group" "app" {
  name              = local.log_group
  retention_in_days = 7
}

resource "aws_iam_role" "instance" {
  name = "${local.name}-instance"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.instance.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy" "instance_app" {
  name = "${local.name}-pull-logs"
  role = aws_iam_role.instance.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "EcrRegistryAuthentication"
        Effect   = "Allow"
        Action   = ["ecr:GetAuthorizationToken"]
        Resource = "*"
      },
      {
        Sid      = "PullOnlyThisRepository"
        Effect   = "Allow"
        Action   = ["ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
        Resource = aws_ecr_repository.app.arn
      },
      {
        Sid      = "DescribeOnlyOurLogGroup"
        Effect   = "Allow"
        Action   = ["logs:DescribeLogStreams"]
        Resource = ["${local.logs_arn}:*", local.logs_arn]
      },
      {
        Sid      = "WriteOnlyOurLogStreams"
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${local.logs_arn}:log-stream:*"
      }
    ]
  })
}

resource "aws_iam_instance_profile" "demo" {
  name = local.name
  role = aws_iam_role.instance.name
}

resource "aws_instance" "demo" {
  ami                         = var.ami_id
  instance_type               = "t3.small"
  subnet_id                   = aws_subnet.demo.id
  vpc_security_group_ids      = [aws_security_group.demo.id]
  iam_instance_profile        = aws_iam_instance_profile.demo.name
  associate_public_ip_address = true # Outbound internet without paid NAT; no inbound rule permits access.
  monitoring                  = false

  root_block_device {
    encrypted             = true
    volume_type           = "gp3"
    volume_size           = 16
    delete_on_termination = true
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
    instance_metadata_tags      = "disabled"
  }

  credit_specification {
    cpu_credits = "standard" # Prevent T3 Unlimited surplus CPU charges.
  }

  user_data_replace_on_change = true
  user_data = templatefile("${path.module}/templates/bootstrap.sh.tftpl", {
    deploy_script_b64 = base64encode(file("${path.module}/scripts/deploy.sh"))
    config_b64 = base64encode(join("\n", [
      "AWS_REGION=${var.aws_region}",
      "ECR_REPOSITORY=${aws_ecr_repository.app.repository_url}",
      "LOG_GROUP=${aws_cloudwatch_log_group.app.name}",
      ""
    ]))
  })

  depends_on = [
    aws_route_table_association.demo,
    aws_iam_role_policy_attachment.ssm,
    aws_iam_role_policy.instance_app,
  ]

  tags = { Name = local.name }
}

resource "aws_cloudwatch_metric_alarm" "cpu" {
  alarm_name          = "${local.name}-high-cpu"
  alarm_description   = "CPU above 75% over three basic-monitoring periods; inspect, do not autoscale."
  namespace           = "AWS/EC2"
  metric_name         = "CPUUtilization"
  statistic           = "Average"
  period              = 300
  evaluation_periods  = 3
  datapoints_to_alarm = 3
  threshold           = 75
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  dimensions          = { InstanceId = aws_instance.demo.id }
}

resource "aws_cloudwatch_metric_alarm" "status" {
  alarm_name          = "${local.name}-instance-status-failed"
  alarm_description   = "EC2 status check failure (not an application health probe)."
  namespace           = "AWS/EC2"
  metric_name         = "StatusCheckFailed"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 2
  datapoints_to_alarm = 2
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  dimensions          = { InstanceId = aws_instance.demo.id }
}

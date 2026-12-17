terraform {
  required_providers {
    random = { source = "hashicorp/random" }
  }
}

variable "resource_prefix" { type = string }
variable "ami_id" { type = string }
variable "instance_type" { type = string }
variable "subnet_ids" { type = list(string) }
variable "db_sg_id" { type = string }
variable "lab_instance_profile_name" { type = string }
variable "azs" { type = list(string) }
variable "bucket_name" { type = string }
variable "backup_retention_days" { type = number }

resource "random_password" "mysql_admin" {
  length  = 20
  special = false
}
resource "random_password" "mysql_rw" {
  length  = 20
  special = false
}
resource "random_password" "mysql_ro" {
  length  = 20
  special = false
}
resource "random_password" "mysql_repl" {
  length  = 20
  special = false
}
resource "random_password" "secret_key" {
  length  = 48
  special = false
}

resource "aws_ssm_parameter" "mysql_admin" {
  name   = "/${var.resource_prefix}/mysql/admin"
  type   = "SecureString"
  value  = random_password.mysql_admin.result
  key_id = "alias/aws/ssm"
}

resource "aws_ssm_parameter" "mysql_rw" {
  name   = "/${var.resource_prefix}/mysql/app_rw"
  type   = "SecureString"
  value  = random_password.mysql_rw.result
  key_id = "alias/aws/ssm"
}

resource "aws_ssm_parameter" "mysql_ro" {
  name   = "/${var.resource_prefix}/mysql/app_ro"
  type   = "SecureString"
  value  = random_password.mysql_ro.result
  key_id = "alias/aws/ssm"
}

resource "aws_ssm_parameter" "mysql_repl" {
  name   = "/${var.resource_prefix}/mysql/replication"
  type   = "SecureString"
  value  = random_password.mysql_repl.result
  key_id = "alias/aws/ssm"
}

resource "aws_ssm_parameter" "secret_key" {
  name   = "/${var.resource_prefix}/app/secret-key"
  type   = "SecureString"
  value  = random_password.secret_key.result
  key_id = "alias/aws/ssm"
}

locals {
  db_user_data = <<-EOF
    #!/bin/bash
    set -euo pipefail
    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    apt-get upgrade -y
    apt-get install -y mysql-server mysql-client awscli unzip unattended-upgrades amazon-ssm-agent
    systemctl enable --now unattended-upgrades amazon-ssm-agent
    snap start amazon-ssm-agent 2>/dev/null || true
  EOF
}

resource "aws_instance" "mysql" {
  count                       = 2
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.subnet_ids[count.index]
  vpc_security_group_ids      = [var.db_sg_id]
  iam_instance_profile        = var.lab_instance_profile_name
  associate_public_ip_address = false
  ebs_optimized               = true
  user_data                   = local.db_user_data
  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }
  root_block_device {
    volume_type           = "gp3"
    volume_size           = 20
    encrypted             = true
    delete_on_termination = true
  }
  tags = { Name = "${var.resource_prefix}-mysql-${count.index == 0 ? "primary" : "replica"}-${count.index + 1}", Role = "mysql" }
}

resource "aws_ebs_volume" "mysql_data" {
  count             = 2
  availability_zone = var.azs[count.index]
  size              = 20
  type              = "gp3"
  encrypted         = true
  tags              = { Name = "${var.resource_prefix}-mysql-data-${count.index + 1}", Project = var.resource_prefix }
}

resource "aws_volume_attachment" "mysql_data" {
  count       = 2
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.mysql_data[count.index].id
  instance_id = aws_instance.mysql[count.index].id
}

resource "aws_dlm_lifecycle_policy" "mysql_snapshots" {
  description        = "${var.resource_prefix} MySQL data snapshots"
  execution_role_arn = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:role/LabRole"
  state              = "ENABLED"

  policy_details {
    resource_types = ["VOLUME"]
    target_tags    = { Project = var.resource_prefix }
    schedule {
      name = "hourly-rpo"
      create_rule {
        interval      = 1
        interval_unit = "HOURS"
        times         = ["00:00"]
      }
      retain_rule { count = var.backup_retention_days }
      copy_tags = true
    }
  }
}

data "aws_caller_identity" "current" {}

output "primary_private_ip" { value = aws_instance.mysql[0].private_ip }
output "replica_private_ip" { value = aws_instance.mysql[1].private_ip }

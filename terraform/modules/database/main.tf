terraform {
  required_providers {
    random = { source = "hashicorp/random" }
  }
}

variable "resource_prefix" { type = string }
variable "aws_region" { type = string }
variable "ami_id" { type = string }
variable "instance_type" { type = string }
variable "subnet_ids" { type = list(string) }
variable "db_sg_id" { type = string }
variable "lab_instance_profile_name" { type = string }
variable "azs" { type = list(string) }
variable "backup_retention_days" { type = number }

resource "random_password" "mysql_admin" {
  length      = 20
  special     = false
  min_lower   = 1
  min_upper   = 1
  min_numeric = 1
}
resource "random_password" "mysql_rw" {
  length      = 20
  special     = false
  min_lower   = 1
  min_upper   = 1
  min_numeric = 1
}
resource "random_password" "mysql_ro" {
  length      = 20
  special     = false
  min_lower   = 1
  min_upper   = 1
  min_numeric = 1
}
resource "random_password" "mysql_repl" {
  length      = 20
  special     = false
  min_lower   = 1
  min_upper   = 1
  min_numeric = 1
}
resource "random_password" "secret_key" {
  length      = 48
  special     = false
  min_lower   = 1
  min_upper   = 1
  min_numeric = 1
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
  mysql_bootstrap = file("${path.root}/../scripts/mysql-bootstrap.sh")
  backup_script   = file("${path.root}/../scripts/logical-backup.sh")
  snapshot_script = file("${path.root}/../scripts/snapshot_db_volume.py")
}

resource "aws_launch_template" "mysql" {
  count         = 2
  name_prefix   = "${var.resource_prefix}-mysql-${count.index}-"
  image_id      = var.ami_id
  instance_type = var.instance_type
  ebs_optimized = "true"
  iam_instance_profile { name = var.lab_instance_profile_name }
  user_data = base64encode(replace(<<-EOF
    #!/bin/bash
    export RESOURCE_PREFIX="${var.resource_prefix}"
    export AWS_REGION="${var.aws_region}"
    export DB_ROLE="${count.index == 0 ? "primary" : "replica"}"
    export BACKUP_RETENTION_DAYS="${var.backup_retention_days}"
    export DB_DATA_VOLUME_NAME="${var.resource_prefix}-mysql-data-${count.index + 1}"
    install -d -m 700 /usr/local/sbin
    cat > /usr/local/sbin/transport-routes-logical-backup <<'BACKUP_SCRIPT'
    ${local.backup_script}
    BACKUP_SCRIPT
    cat > /usr/local/sbin/transport-routes-snapshot <<'SNAPSHOT_SCRIPT'
    ${local.snapshot_script}
    SNAPSHOT_SCRIPT
    chmod 700 /usr/local/sbin/transport-routes-logical-backup /usr/local/sbin/transport-routes-snapshot
    ${local.mysql_bootstrap}
  EOF
  , "\r\n", "\n"))
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  block_device_mappings {
    device_name = "/dev/sda1"
    ebs {
      encrypted             = "true"
      delete_on_termination = "true"
      volume_type           = "gp3"
      volume_size           = 20
    }
  }
}

resource "aws_instance" "mysql" {
  count                       = 2
  depends_on                  = [aws_ssm_parameter.mysql_admin, aws_ssm_parameter.mysql_rw, aws_ssm_parameter.mysql_ro, aws_ssm_parameter.mysql_repl, aws_ssm_parameter.secret_key]
  subnet_id                   = var.subnet_ids[count.index]
  associate_public_ip_address = false
  vpc_security_group_ids      = [var.db_sg_id]
  launch_template {
    id      = aws_launch_template.mysql[count.index].id
    version = aws_launch_template.mysql[count.index].latest_version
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

output "primary_private_ip" { value = aws_instance.mysql[0].private_ip }
output "replica_private_ip" { value = aws_instance.mysql[1].private_ip }

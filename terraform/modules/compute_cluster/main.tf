variable "resource_prefix" { type = string }
variable "ami_id" { type = string }
variable "instance_type" { type = string }
variable "subnet_ids" { type = list(string) }
variable "app_sg_id" { type = string }
variable "lab_instance_profile_name" { type = string }
variable "azs" { type = list(string) }

locals {
  node_count = 3
  k3s_script = file("${path.root}/../scripts/k3s-node.sh")
}

resource "aws_launch_template" "k3s" {
  count         = local.node_count
  name_prefix   = "${var.resource_prefix}-k3s-${count.index}-"
  image_id      = var.ami_id
  instance_type = var.instance_type
  ebs_optimized = "true"
  iam_instance_profile { name = var.lab_instance_profile_name }
  user_data = base64encode(replace(<<-EOF
    #!/bin/bash
    export RESOURCE_PREFIX="${var.resource_prefix}"
    export AWS_REGION="us-east-1"
    export K3S_ROLE="${count.index == 0 ? "server" : "agent"}"
    ${local.k3s_script}
  EOF
  , "\r\n", "\n"))
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 2
  }
  block_device_mappings {
    device_name = "/dev/sda1"
    ebs {
      encrypted             = "true"
      delete_on_termination = "true"
      volume_type           = "gp3"
      volume_size           = 30
    }
  }
}

resource "aws_instance" "k3s" {
  count = local.node_count

  subnet_id                   = var.subnet_ids[count.index % 2]
  associate_public_ip_address = false
  vpc_security_group_ids      = [var.app_sg_id]
  launch_template {
    id      = aws_launch_template.k3s[count.index].id
    version = aws_launch_template.k3s[count.index].latest_version
  }
  tags = { Name = "${var.resource_prefix}-k3s-node-${count.index + 1}", Role = "k3s" }
}

output "instance_ids" { value = aws_instance.k3s[*].id }

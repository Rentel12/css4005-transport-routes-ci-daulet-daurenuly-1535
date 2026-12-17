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

resource "aws_instance" "k3s" {
  count                       = local.node_count
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.subnet_ids[count.index % 2]
  vpc_security_group_ids      = [var.app_sg_id]
  iam_instance_profile        = var.lab_instance_profile_name
  associate_public_ip_address = false
  ebs_optimized               = true

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 30
    encrypted             = true
    delete_on_termination = true
  }

  user_data = <<-EOF
    #!/bin/bash
    export RESOURCE_PREFIX="${var.resource_prefix}"
    export AWS_REGION="us-east-1"
    export K3S_ROLE="${count.index == 0 ? "server" : "agent"}"
    ${local.k3s_script}
  EOF

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 2
  }

  tags = { Name = "${var.resource_prefix}-k3s-node-${count.index + 1}", Role = "k3s" }
}

output "instance_ids" { value = aws_instance.k3s[*].id }

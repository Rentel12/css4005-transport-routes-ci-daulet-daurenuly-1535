variable "resource_prefix" { type = string }
variable "aws_region" { type = string }

resource "terraform_data" "data_bucket" {
  input = {
    name   = "${var.resource_prefix}-data"
    region = var.aws_region
  }

  triggers_replace = [
    var.resource_prefix,
    var.aws_region,
    filesha256("${path.root}/../scripts/manage_s3_bucket.py"),
  ]

  provisioner "local-exec" {
    command = "python ../scripts/manage_s3_bucket.py ensure ${self.input.name} ${self.input.region}"
  }

  provisioner "local-exec" {
    when    = destroy
    command = "python ../scripts/manage_s3_bucket.py destroy-if-empty ${self.input.name} ${self.input.region}"
  }
}

resource "aws_ecr_repository" "app" {
  name                 = "${var.resource_prefix}-app"
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration { scan_on_push = true }
  encryption_configuration { encryption_type = "AES256" }
  tags = { Name = "${var.resource_prefix}-app" }
}

output "bucket_name" { value = terraform_data.data_bucket.input.name }
output "ecr_url" { value = aws_ecr_repository.app.repository_url }

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "resource_prefix" {
  type    = string
  default = "ci-daulet-daurenuly-1535"
}

variable "vpc_cidr" {
  type    = string
  default = "10.184.0.0/16"
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

variable "db_instance_type" {
  type    = string
  default = "t3.micro"
}

variable "monthly_budget_usd" {
  type    = number
  default = 40
}

variable "alert_cpu_pct" {
  type    = number
  default = 70
}

variable "alert_5xx_per_min" {
  type    = number
  default = 20
}

variable "backup_retention_days" {
  type    = number
  default = 30
}

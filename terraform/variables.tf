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

variable "allow_paid_apply" {
  type        = bool
  description = "Explicit approval to create billable AWS resources after reviewing cost and current Learner Lab credit."
  default     = false
}

variable "estimated_monthly_usd" {
  type        = number
  description = "Lower-bound monthly estimate for the always-on topology; update only with a documented pricing calculation."
  default     = 134.56
}

variable "enable_cloud_budget" {
  type        = bool
  description = "Disable in AWS Academy Learner Lab, which uses its own spend counter."
  default     = false
}

variable "budget_email" {
  type    = string
  default = ""
}

variable "tls_certificate_arn" {
  type        = string
  description = "Imported ACM certificate ARN; keep empty until an ACM certificate is available."
  default     = ""
}

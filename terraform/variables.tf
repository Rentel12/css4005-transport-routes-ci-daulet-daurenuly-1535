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
  validation {
    condition     = var.monthly_budget_usd == 40
    error_message = "This personal variant's monthly budget cap must remain $40."
  }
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

variable "deployment_mode" {
  type        = string
  description = "Select always_on (monthly cap enforced) or ephemeral (explicitly approved, time-boxed classroom run)."
  default     = "always_on"
  validation {
    condition     = contains(["always_on", "ephemeral"], var.deployment_mode)
    error_message = "deployment_mode must be always_on or ephemeral."
  }
}

variable "estimated_monthly_usd" {
  type        = number
  description = "Lower-bound monthly estimate for the always-on topology; update only with a documented pricing calculation."
  default     = 134.56
}

variable "ephemeral_run_approved" {
  type        = bool
  description = "Separate explicit approval for one temporary classroom run; does not change the always-on estimate."
  default     = false
}

variable "ephemeral_estimated_cost_usd" {
  type        = number
  description = "Known-cost planning subtotal for a six-hour run plus the conservative snapshot allowance; variable charges are extra."
  default     = 15.19
  validation {
    condition     = var.ephemeral_estimated_cost_usd >= 15.19
    error_message = "Do not enter less than the documented $15.19 known-cost subtotal without updating the cost model."
  }
}

variable "ephemeral_max_duration_hours" {
  type        = number
  description = "Maximum operator-controlled ephemeral resource window."
  default     = 6
  validation {
    condition     = var.ephemeral_max_duration_hours > 0 && var.ephemeral_max_duration_hours <= 6
    error_message = "The ephemeral run window must be greater than 0 and no more than 6 hours."
  }
}

variable "learner_lab_credit_verified" {
  type        = bool
  description = "Manual attestation that the Learner Lab portal credit balance was checked immediately before launch."
  default     = false
}

variable "learner_lab_credit_remaining_usd" {
  type        = number
  description = "Manually entered available Learner Lab credit; the AWS CLI cannot verify this value."
  default     = 0
  validation {
    condition     = var.learner_lab_credit_remaining_usd >= 0
    error_message = "Learner Lab credit cannot be negative."
  }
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

variable "theme" {
  type = string
  validation {
    condition     = var.theme == "Transport routes"
    error_message = "The assigned theme must match the application and runbooks."
  }
}
variable "traffic_pattern" {
  type = string
  validation {
    condition     = var.traffic_pattern == "steady"
    error_message = "The assigned traffic_pattern must match the application and runbooks."
  }
}
variable "rpo_minutes" {
  type = number
  validation {
    condition     = var.rpo_minutes == 60
    error_message = "The assigned rpo_minutes must match the application and runbooks."
  }
}
variable "rto_minutes" {
  type = number
  validation {
    condition     = var.rto_minutes == 60
    error_message = "The assigned rto_minutes must match the application and runbooks."
  }
}
variable "db_engine" {
  type = string
  validation {
    condition     = var.db_engine == "mysql"
    error_message = "The assigned db_engine must match the application and runbooks."
  }
}
variable "clickhouse_required" {
  type = bool
  validation {
    condition     = var.clickhouse_required == false
    error_message = "The assigned clickhouse_required must match the application and runbooks."
  }
}
variable "cluster" {
  type = string
  validation {
    condition     = var.cluster == "k3s-fixed-3-nodes"
    error_message = "The assigned cluster must match the application and runbooks."
  }
}
variable "hpa_cpu_target" {
  type = number
  validation {
    condition     = var.hpa_cpu_target == 50
    error_message = "The assigned hpa_cpu_target must match the application and runbooks."
  }
}
variable "password_min_length" {
  type = number
  validation {
    condition     = var.password_min_length == 12
    error_message = "The assigned password_min_length must match the application and runbooks."
  }
}
variable "password_require_symbol" {
  type = bool
  validation {
    condition     = var.password_require_symbol == false
    error_message = "The assigned password_require_symbol must match the application and runbooks."
  }
}

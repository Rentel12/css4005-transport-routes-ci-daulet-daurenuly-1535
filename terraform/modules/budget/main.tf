variable "resource_prefix" { type = string }
variable "monthly_budget_usd" { type = number }
variable "enable_cloud_budget" { type = bool }
variable "notification_email" { type = string }

resource "terraform_data" "email_validation" {
  input = var.notification_email
  lifecycle {
    precondition {
      condition     = !var.enable_cloud_budget || can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.notification_email))
      error_message = "Set a valid notification_email when enable_cloud_budget is true."
    }
  }
}

resource "aws_budgets_budget" "monthly" {
  count        = var.enable_cloud_budget ? 1 : 0
  name         = "${var.resource_prefix}-monthly-budget"
  budget_type  = "COST"
  limit_amount = tostring(var.monthly_budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  cost_filter {
    name   = "TagKeyValue"
    values = ["user:Project$${var.resource_prefix}"]
  }

  depends_on = [terraform_data.email_validation]

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 50
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.notification_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.notification_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.notification_email]
  }
}

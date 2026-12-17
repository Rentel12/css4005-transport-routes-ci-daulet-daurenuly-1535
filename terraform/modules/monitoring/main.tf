variable "resource_prefix" { type = string }
variable "alert_cpu_pct" { type = number }
variable "alert_5xx_per_min" { type = number }
variable "cluster_instance_ids" { type = list(string) }
variable "lb_arn_suffix" { type = string }
variable "tg_arn_suffix" { type = string }

resource "aws_cloudwatch_metric_alarm" "cpu" {
  alarm_name          = "${var.resource_prefix}-cpu-over-${var.alert_cpu_pct}"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "CPUUtilization"
  namespace           = "AWS/EC2"
  period              = 300
  statistic           = "Average"
  threshold           = var.alert_cpu_pct
  alarm_description   = "Variant CPU alarm; threshold 70 percent"
  dimensions          = { InstanceId = var.cluster_instance_ids[0] }
}

resource "aws_cloudwatch_metric_alarm" "five_xx" {
  alarm_name          = "${var.resource_prefix}-5xx-over-${var.alert_5xx_per_min}"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "HTTPCode_ELB_5XX_Count"
  namespace           = "AWS/ApplicationELB"
  period              = 60
  statistic           = "Sum"
  threshold           = var.alert_5xx_per_min
  alarm_description   = "Variant 5xx alarm; threshold 20 per minute"
  dimensions = {
    LoadBalancer = var.lb_arn_suffix
  }
}

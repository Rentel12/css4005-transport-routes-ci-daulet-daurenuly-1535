variable "resource_prefix" { type = string }
variable "alert_cpu_pct" { type = number }
variable "alert_5xx_per_min" { type = number }
variable "cluster_instance_ids" { type = list(string) }
variable "lb_arn_suffix" { type = string }
variable "tg_arn_suffix" { type = string }

resource "aws_cloudwatch_metric_alarm" "cpu" {
  count               = length(var.cluster_instance_ids)
  alarm_name          = "${var.resource_prefix}-cpu-node-${count.index + 1}-over-${var.alert_cpu_pct}"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "CPUUtilization"
  namespace           = "AWS/EC2"
  period              = 300
  statistic           = "Average"
  threshold           = var.alert_cpu_pct
  alarm_description   = "Variant CPU alarm: node CPU above ${var.alert_cpu_pct} percent"
  dimensions          = { InstanceId = var.cluster_instance_ids[count.index] }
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
  alarm_description   = "Variant ALB 5xx alarm: above ${var.alert_5xx_per_min} per minute"
  dimensions          = { LoadBalancer = var.lb_arn_suffix }
}

resource "aws_cloudwatch_metric_alarm" "unhealthy_targets" {
  alarm_name          = "${var.resource_prefix}-unhealthy-targets"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "UnHealthyHostCount"
  namespace           = "AWS/ApplicationELB"
  period              = 60
  statistic           = "Maximum"
  threshold           = 0
  alarm_description   = "ALB has at least one unhealthy target"
  dimensions = {
    LoadBalancer = var.lb_arn_suffix
    TargetGroup  = var.tg_arn_suffix
  }
}

resource "aws_cloudwatch_metric_alarm" "target_latency_p95" {
  alarm_name          = "${var.resource_prefix}-target-latency-p95"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "TargetResponseTime"
  namespace           = "AWS/ApplicationELB"
  period              = 60
  extended_statistic  = "p95"
  threshold           = 1
  alarm_description   = "ALB target p95 response time above 1 second"
  dimensions = {
    LoadBalancer = var.lb_arn_suffix
    TargetGroup  = var.tg_arn_suffix
  }
}

resource "aws_cloudwatch_log_group" "app" {
  name              = "/${var.resource_prefix}/kubernetes/app"
  retention_in_days = 30
}

resource "aws_cloudwatch_dashboard" "platform" {
  dashboard_name = "${var.resource_prefix}-platform"
  dashboard_body = jsonencode({
    widgets = [
      {
        type = "metric", x = 0, y = 0, width = 12, height = 6,
        properties = {
          title  = "ALB requests and 5xx"
          region = "us-east-1"
          metrics = [
            ["AWS/ApplicationELB", "RequestCount", "LoadBalancer", var.lb_arn_suffix],
            [".", "HTTPCode_ELB_5XX_Count", ".", "."],
          ]
          period = 60
          stat   = "Sum"
        }
      },
      {
        type = "metric", x = 12, y = 0, width = 12, height = 6,
        properties = {
          title  = "ALB target response p95"
          region = "us-east-1"
          metrics = [
            ["AWS/ApplicationELB", "TargetResponseTime", "LoadBalancer", var.lb_arn_suffix, "TargetGroup", var.tg_arn_suffix, { stat = "p95" }],
          ]
          period = 60
        }
      },
    ]
  })
}

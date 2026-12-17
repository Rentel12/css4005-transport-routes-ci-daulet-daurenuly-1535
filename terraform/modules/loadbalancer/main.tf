variable "resource_prefix" { type = string }
variable "vpc_id" { type = string }
variable "public_subnet_ids" { type = list(string) }
variable "lb_sg_id" { type = string }
variable "node_instance_ids" { type = list(string) }
variable "tls_certificate_arn" { type = string }

resource "aws_lb" "app" {
  name               = "${var.resource_prefix}-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [var.lb_sg_id]
  subnets            = var.public_subnet_ids
  tags               = { Name = "${var.resource_prefix}-alb" }
}

resource "aws_lb_target_group" "app" {
  name     = "${var.resource_prefix}-tg"
  port     = 30080
  protocol = "HTTP"
  vpc_id   = var.vpc_id

  health_check {
    enabled             = true
    path                = "/readyz"
    matcher             = "200"
    interval            = 15
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }

  tags = { Name = "${var.resource_prefix}-tg" }
}

resource "aws_lb_target_group_attachment" "app" {
  count            = length(var.node_instance_ids)
  target_group_arn = aws_lb_target_group.app.arn
  target_id        = var.node_instance_ids[count.index]
  port             = 30080
}

resource "aws_lb_listener" "http" {
  count             = var.tls_certificate_arn == "" ? 1 : 0
  load_balancer_arn = aws_lb.app.arn
  port              = 80
  protocol          = "HTTP"
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.app.arn
  }
}

resource "aws_lb_listener" "http_redirect" {
  count             = var.tls_certificate_arn == "" ? 0 : 1
  load_balancer_arn = aws_lb.app.arn
  port              = 80
  protocol          = "HTTP"
  default_action {
    type = "redirect"
    redirect {
      port        = "443"
      protocol    = "HTTPS"
      status_code = "HTTP_301"
    }
  }
}

resource "aws_lb_listener" "https" {
  count             = var.tls_certificate_arn == "" ? 0 : 1
  load_balancer_arn = aws_lb.app.arn
  port              = 443
  protocol          = "HTTPS"
  certificate_arn   = var.tls_certificate_arn
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.app.arn
  }
}

output "dns_name" { value = aws_lb.app.dns_name }
output "lb_arn_suffix" { value = aws_lb.app.arn_suffix }
output "tg_arn_suffix" { value = aws_lb_target_group.app.arn_suffix }

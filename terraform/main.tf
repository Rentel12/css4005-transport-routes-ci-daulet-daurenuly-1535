data "aws_availability_zones" "available" {
  state = "available"
}

data "aws_ssm_parameter" "ubuntu_ami" {
  name = "/aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id"
}

data "aws_iam_instance_profile" "lab" {
  name = "LabInstanceProfile"
}

resource "terraform_data" "budget_gate" {
  input = {
    deployment_mode                  = var.deployment_mode
    allow_paid_apply                 = var.allow_paid_apply
    estimated_monthly_usd            = var.estimated_monthly_usd
    monthly_budget_usd               = var.monthly_budget_usd
    ephemeral_run_approved           = var.ephemeral_run_approved
    ephemeral_estimated_cost_usd     = var.ephemeral_estimated_cost_usd
    ephemeral_max_duration_hours     = var.ephemeral_max_duration_hours
    learner_lab_credit_verified      = var.learner_lab_credit_verified
    learner_lab_credit_remaining_usd = var.learner_lab_credit_remaining_usd
  }

  triggers_replace = timestamp()

  provisioner "local-exec" {
    command = "python ../scripts/check_budget.py --deployment-mode ${var.deployment_mode} --allow-paid-apply ${var.allow_paid_apply} --estimated-monthly-usd ${var.estimated_monthly_usd} --monthly-budget-usd ${var.monthly_budget_usd} --ephemeral-run-approved ${var.ephemeral_run_approved} --ephemeral-estimated-cost-usd ${var.ephemeral_estimated_cost_usd} --ephemeral-max-duration-hours ${var.ephemeral_max_duration_hours} --learner-lab-credit-verified ${var.learner_lab_credit_verified} --learner-lab-credit-remaining-usd ${var.learner_lab_credit_remaining_usd}"
  }
}

module "network" {
  source          = "./modules/network"
  resource_prefix = var.resource_prefix
  vpc_cidr        = var.vpc_cidr
  azs             = slice(data.aws_availability_zones.available.names, 0, 2)
  depends_on      = [terraform_data.budget_gate]
}

module "storage" {
  source          = "./modules/storage"
  resource_prefix = var.resource_prefix
  aws_region      = var.aws_region
  depends_on      = [terraform_data.budget_gate]
}

module "security" {
  source              = "./modules/security"
  resource_prefix     = var.resource_prefix
  vpc_id              = module.network.vpc_id
  public_subnet_cidrs = ["10.184.0.0/24", "10.184.1.0/24"]
  app_subnet_cidrs    = ["10.184.16.0/24", "10.184.17.0/24"]
  db_subnet_cidrs     = ["10.184.32.0/24", "10.184.33.0/24"]
  depends_on          = [terraform_data.budget_gate]
}

module "cluster" {
  source                    = "./modules/compute_cluster"
  resource_prefix           = var.resource_prefix
  ami_id                    = data.aws_ssm_parameter.ubuntu_ami.value
  instance_type             = var.instance_type
  subnet_ids                = module.network.app_subnet_ids
  app_sg_id                 = module.security.app_sg_id
  lab_instance_profile_name = data.aws_iam_instance_profile.lab.name
  azs                       = slice(data.aws_availability_zones.available.names, 0, 2)
  depends_on                = [terraform_data.budget_gate, module.network, module.security]
}

module "database" {
  source                    = "./modules/database"
  resource_prefix           = var.resource_prefix
  aws_region                = var.aws_region
  ami_id                    = data.aws_ssm_parameter.ubuntu_ami.value
  instance_type             = var.db_instance_type
  subnet_ids                = module.network.db_subnet_ids
  db_sg_id                  = module.security.db_sg_id
  lab_instance_profile_name = data.aws_iam_instance_profile.lab.name
  azs                       = slice(data.aws_availability_zones.available.names, 0, 2)
  backup_retention_days     = var.backup_retention_days
  depends_on                = [terraform_data.budget_gate, module.network, module.security]
}

module "loadbalancer" {
  source              = "./modules/loadbalancer"
  resource_prefix     = var.resource_prefix
  access_logs_bucket  = module.storage.bucket_name
  vpc_id              = module.network.vpc_id
  public_subnet_ids   = module.network.public_subnet_ids
  lb_sg_id            = module.security.lb_sg_id
  node_instance_ids   = module.cluster.instance_ids
  tls_certificate_arn = var.tls_certificate_arn
  depends_on          = [terraform_data.budget_gate]
}

module "monitoring" {
  source               = "./modules/monitoring"
  resource_prefix      = var.resource_prefix
  alert_cpu_pct        = var.alert_cpu_pct
  alert_5xx_per_min    = var.alert_5xx_per_min
  cluster_instance_ids = module.cluster.instance_ids
  lb_arn_suffix        = module.loadbalancer.lb_arn_suffix
  tg_arn_suffix        = module.loadbalancer.tg_arn_suffix
  depends_on           = [terraform_data.budget_gate]
}

module "budget" {
  source              = "./modules/budget"
  resource_prefix     = var.resource_prefix
  monthly_budget_usd  = var.monthly_budget_usd
  enable_cloud_budget = var.enable_cloud_budget
  notification_email  = var.budget_email
  depends_on          = [terraform_data.budget_gate]
}

output "alb_dns_name" { value = module.loadbalancer.dns_name }
output "ecr_repository_url" { value = module.storage.ecr_url }
output "bucket_name" { value = module.storage.bucket_name }
output "mysql_primary_private_ip" { value = module.database.primary_private_ip }
output "mysql_replica_private_ip" { value = module.database.replica_private_ip }

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateRange(40, 1000000)]
    [decimal]$LearnerLabCreditRemainingUsd,

    [switch]$ConfirmApply
)

$ErrorActionPreference = "Stop"

if (-not $ConfirmApply) {
    throw "No resources created. Re-run with -ConfirmApply only after checking the Learner Lab portal and reviewing the plan."
}

$terraformCommand = Get-Command terraform -ErrorAction SilentlyContinue
if (-not $terraformCommand) {
    throw "Terraform CLI was not found on PATH."
}

$awsCommand = Get-Command aws -ErrorAction SilentlyContinue
if (-not $awsCommand) {
    $knownAwsPath = "C:\Program Files\Amazon\AWSCLIV2\aws.exe"
    if (Test-Path $knownAwsPath) {
        $awsExecutable = $knownAwsPath
    } else {
        throw "AWS CLI was not found on PATH or at $knownAwsPath."
    }
} else {
    $awsExecutable = $awsCommand.Source
}

& $awsExecutable sts get-caller-identity --query Account --output text | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "AWS authentication failed; no resources were created."
}

$terraformDir = Join-Path (Split-Path -Parent $PSScriptRoot) "terraform"
$statePath = Join-Path $terraformDir "terraform.tfstate"
if (Test-Path $statePath) {
    $state = Get-Content -Raw $statePath | ConvertFrom-Json
    $trackedCount = @($state.resources).Count
    if ($trackedCount -gt 0) {
        throw "Terraform state already tracks $trackedCount resources. Inspect and reconcile state before using this runner."
    }
}

$terraformArgs = @(
    "-var=deployment_mode=ephemeral",
    "-var=allow_paid_apply=true",
    "-var=ephemeral_run_approved=true",
    "-var=ephemeral_estimated_cost_usd=15.19",
    "-var=ephemeral_max_duration_hours=6",
    "-var=learner_lab_credit_verified=true",
    "-var=learner_lab_credit_remaining_usd=$LearnerLabCreditRemainingUsd"
)

Write-Host "Always-on estimate remains $134.56/month against the fixed $40/month cap."
Write-Host "Ephemeral known-cost subtotal is at least $15.19 plus variable charges; maximum run window is six hours."
Write-Host "The provided credit value is a manual portal reading, not an AWS-enforced spending limit."

Push-Location $terraformDir
$cleanupRequired = $false
$deadline = (Get-Date).AddHours(6)
try {
    & $terraformCommand.Source plan -input=false @terraformArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Terraform plan failed; no apply was started."
    }

    $confirmation = Read-Host "Review the plan above. Type APPLY to create the temporary resources"
    if ($confirmation -cne "APPLY") {
        throw "Apply was not confirmed; no resources were created."
    }

    $cleanupRequired = $true
    & $terraformCommand.Source apply -input=false -auto-approve @terraformArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Terraform apply failed; cleanup will be attempted."
    }

    Write-Host "Temporary-run cutoff: $($deadline.ToString('yyyy-MM-dd HH:mm:ss zzz')). Press D to destroy now."
    while ((Get-Date) -lt $deadline) {
        if ([Console]::KeyAvailable) {
            $key = [Console]::ReadKey($true)
            if ($key.KeyChar -eq "d" -or $key.KeyChar -eq "D") {
                break
            }
        }
        Start-Sleep -Seconds 5
    }

    & $terraformCommand.Source destroy -input=false -auto-approve @terraformArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Terraform destroy failed. Billable resources may remain; inspect AWS immediately."
    }
    $cleanupRequired = $false
} finally {
    try {
        if ($cleanupRequired) {
            Write-Warning "Attempting fail-safe terraform destroy because the run did not complete normally."
            & $terraformCommand.Source destroy -input=false -auto-approve @terraformArgs
            if ($LASTEXITCODE -ne 0) {
                Write-Error "Fail-safe destroy failed. Billable resources may remain; inspect AWS immediately."
            }
        }
    } finally {
        Pop-Location
    }
}

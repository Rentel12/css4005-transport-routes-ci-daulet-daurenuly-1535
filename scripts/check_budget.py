import argparse

MIN_EPHEMERAL_ESTIMATE_USD = 15.19
MIN_ALWAYS_ON_ESTIMATE_USD = 134.56
VARIANT_MONTHLY_CAP_USD = 40
MAX_EPHEMERAL_HOURS = 6


def parse_bool(value: str) -> bool:
    normalized = value.lower()
    if normalized not in ("true", "false"):
        raise argparse.ArgumentTypeError("expected true or false")
    return normalized == "true"


def validate_budget(
    *,
    deployment_mode: str,
    allow_paid_apply: bool,
    estimated_monthly_usd: float,
    monthly_budget_usd: float,
    ephemeral_run_approved: bool,
    ephemeral_estimated_cost_usd: float,
    ephemeral_max_duration_hours: float,
    learner_lab_credit_verified: bool,
    learner_lab_credit_remaining_usd: float,
) -> None:
    if monthly_budget_usd != VARIANT_MONTHLY_CAP_USD:
        raise SystemExit(f"Blocked: this personal variant's monthly cap is fixed at ${VARIANT_MONTHLY_CAP_USD:.2f}.")
    if estimated_monthly_usd < MIN_ALWAYS_ON_ESTIMATE_USD:
        raise SystemExit(
            f"Blocked: do not lower the documented always-on estimate below "
            f"${MIN_ALWAYS_ON_ESTIMATE_USD:.2f}/month to bypass the gate."
        )
    if not allow_paid_apply:
        raise SystemExit(
            "Blocked before AWS resource creation: set allow_paid_apply=true only after "
            "reviewing this run and checking current Learner Lab credit."
        )

    if deployment_mode == "always_on":
        if estimated_monthly_usd > monthly_budget_usd:
            raise SystemExit(
                f"Blocked before AWS resource creation: estimated always-on cost "
                f"${estimated_monthly_usd:.2f}/month exceeds the "
                f"${monthly_budget_usd:.2f} variant cap."
            )
        return

    if deployment_mode != "ephemeral":
        raise SystemExit("Blocked: deployment_mode must be always_on or ephemeral.")
    if not ephemeral_run_approved:
        raise SystemExit("Blocked: set ephemeral_run_approved=true only after reviewing the run plan.")
    if not learner_lab_credit_verified:
        raise SystemExit("Blocked: verify Learner Lab credit in its portal before an ephemeral apply.")
    if learner_lab_credit_remaining_usd < monthly_budget_usd:
        raise SystemExit(
            f"Blocked: reserve at least the full ${monthly_budget_usd:.2f} variant cap "
            "in verified Learner Lab credit before launch."
        )
    if ephemeral_estimated_cost_usd < MIN_EPHEMERAL_ESTIMATE_USD:
        raise SystemExit(
            f"Blocked: ephemeral estimate cannot be below the documented "
            f"${MIN_EPHEMERAL_ESTIMATE_USD:.2f} known-cost subtotal."
        )
    if ephemeral_estimated_cost_usd > monthly_budget_usd:
        raise SystemExit(
            f"Blocked: estimated ephemeral run cost ${ephemeral_estimated_cost_usd:.2f} "
            f"exceeds the ${monthly_budget_usd:.2f} variant cap."
        )
    if not 0 < ephemeral_max_duration_hours <= MAX_EPHEMERAL_HOURS:
        raise SystemExit(f"Blocked: ephemeral duration must be greater than 0 and at most {MAX_EPHEMERAL_HOURS} hours.")
    if learner_lab_credit_remaining_usd < ephemeral_estimated_cost_usd:
        raise SystemExit("Blocked: verified Learner Lab credit is below the estimated ephemeral run cost.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fail-closed AWS cost gate for always-on or temporary deployments.")
    parser.add_argument("--deployment-mode", required=True)
    parser.add_argument("--allow-paid-apply", required=True, type=parse_bool)
    parser.add_argument("--estimated-monthly-usd", required=True, type=float)
    parser.add_argument("--monthly-budget-usd", required=True, type=float)
    parser.add_argument("--ephemeral-run-approved", required=True, type=parse_bool)
    parser.add_argument("--ephemeral-estimated-cost-usd", required=True, type=float)
    parser.add_argument("--ephemeral-max-duration-hours", required=True, type=float)
    parser.add_argument("--learner-lab-credit-verified", required=True, type=parse_bool)
    parser.add_argument("--learner-lab-credit-remaining-usd", required=True, type=float)
    args = parser.parse_args()
    validate_budget(**vars(args))


if __name__ == "__main__":
    main()

import sys


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit("usage: check_budget.py ALLOW_PAID_APPLY ESTIMATED_MONTHLY_USD BUDGET_USD")
    approved, estimate, cap = sys.argv[1:]
    estimated_monthly_usd = float(estimate)
    budget_usd = float(cap)
    if approved.lower() != "true":
        raise SystemExit(
            "Blocked before AWS resource creation: set allow_paid_apply=true only after "
            "checking current credits and spend."
        )
    if estimated_monthly_usd > budget_usd:
        raise SystemExit(
            f"Blocked before AWS resource creation: estimated always-on cost ${estimated_monthly_usd:.2f}/month "
            f"exceeds the ${budget_usd:.2f} variant cap."
        )


if __name__ == "__main__":
    main()

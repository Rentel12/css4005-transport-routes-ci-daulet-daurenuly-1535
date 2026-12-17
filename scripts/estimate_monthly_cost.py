"""Print lower-bound always-on and time-boxed us-east-1 cost estimates."""

HOURS_PER_MONTH = 730
RATES_USD_PER_HOUR = {
    "k3s_nodes_3_t3_small": 3 * 0.0208,
    "mysql_nodes_2_t3_micro": 2 * 0.0104,
    "one_nat_gateway": 0.045,
    "one_application_load_balancer": 0.0225,
    "three_public_ipv4_addresses": 3 * 0.005,
}
EBS_GB = 3 * 30 + 2 * 20 + 2 * 20
GP3_USD_PER_GB_MONTH = 0.08
GP3_BILLING_HOURS_PER_MONTH = 30 * 24
SNAPSHOT_USD_PER_GB_MONTH = 0.05

compute = sum(RATES_USD_PER_HOUR.values()) * HOURS_PER_MONTH
ebs = EBS_GB * GP3_USD_PER_GB_MONTH
total = compute + ebs
compute_hourly = RATES_USD_PER_HOUR["k3s_nodes_3_t3_small"] + RATES_USD_PER_HOUR["mysql_nodes_2_t3_micro"]
metered_network_hourly = (
    RATES_USD_PER_HOUR["one_nat_gateway"]
    + RATES_USD_PER_HOUR["one_application_load_balancer"]
    + RATES_USD_PER_HOUR["three_public_ipv4_addresses"]
)
ebs_hourly = ebs / GP3_BILLING_HOURS_PER_MONTH
four_hour_base = (compute_hourly + metered_network_hourly + ebs_hourly) * 4
four_hour_rounded = (compute_hourly + ebs_hourly) * 4 + metered_network_hourly * 5
six_hour_rounded = (compute_hourly + ebs_hourly) * 6 + metered_network_hourly * 7
snapshot_max_gb = 7 * 2 * 20
snapshot_retention = snapshot_max_gb * SNAPSHOT_USD_PER_GB_MONTH

print("Lower-bound us-east-1 monthly estimate (730 hours):")
for name, hourly in RATES_USD_PER_HOUR.items():
    print(f"- {name}: ${hourly * HOURS_PER_MONTH:.2f}")
print(f"- gp3 ({EBS_GB} GB): ${ebs:.2f}")
print(f"TOTAL BEFORE LCU, NAT data, snapshots, transfer and taxes: ${total:.2f}")
print("Variant cap: $40.00")
print("Budget check:", "OVER CAP" if total > 40 else "WITHIN CAP")
print(f"Four billable hours, prorated base: ${four_hour_base:.2f}")
print(f"Four-hour window with partial-hour rounding: ${four_hour_rounded:.2f}")
print(f"Six-hour window with partial-hour rounding: ${six_hour_rounded:.2f}")
print(f"30-day snapshot upper estimate ({snapshot_max_gb} GB used-block maximum): ${snapshot_retention:.2f}")
print(
    "Six-hour window plus snapshot upper estimate, before variable charges: "
    f"${six_hour_rounded + snapshot_retention:.2f}"
)

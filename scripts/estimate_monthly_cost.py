"""Print a lower-bound 730-hour us-east-1 estimate for the fixed variant topology."""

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

compute = sum(RATES_USD_PER_HOUR.values()) * HOURS_PER_MONTH
ebs = EBS_GB * GP3_USD_PER_GB_MONTH
total = compute + ebs
print("Lower-bound us-east-1 monthly estimate (730 hours):")
for name, hourly in RATES_USD_PER_HOUR.items():
    print(f"- {name}: ${hourly * HOURS_PER_MONTH:.2f}")
print(f"- gp3 ({EBS_GB} GB): ${ebs:.2f}")
print(f"TOTAL BEFORE LCU, NAT data, snapshots, transfer and taxes: ${total:.2f}")
print("Variant cap: $40.00")
print("Budget check:", "OVER CAP" if total > 40 else "WITHIN CAP")

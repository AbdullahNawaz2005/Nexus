"""Experimental renewal policy, called only at reservation-safe green expiry."""
BASELINE = "ruleset-v1"
RETENTION = "ruleset-v2-retention"
FAIR = "ruleset-v3-fair-selection"
RULE_SETS = (BASELINE, RETENTION, FAIR)
MAX_CONTINUOUS_S = 24.0
RENEWAL_S = 2.0


def renewal(now, start, current, queues, inbound):
    remaining = round(start + MAX_CONTINUOUS_S - now, 9)
    if remaining <= 0:
        return 0.0, "budget_exhausted"
    if not queues[current]:
        return 0.0, "current_queue_empty"
    if any(q for d, q in queues.items() if d != current):
        return 0.0, "competing_queue"
    if any(d != current for d in inbound):
        return 0.0, "competing_inbound"
    return min(RENEWAL_S, remaining), "eligible"

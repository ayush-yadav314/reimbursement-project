from agent_core import BY_ID, rules_decision

def run(**changes):
    claim = dict(claim_id="TEST", employee="Test", purpose="Business trip",
                 start="2026-06-10", end="2026-06-12", submitted="2026-06-20",
                 items=[])
    claim.update(changes)
    BY_ID["TEST"] = claim
    return rules_decision("TEST")

def item(category, amount, receipt=True, description="test"):
    return dict(category=category, description=description,
                amount=amount, receipt=receipt, units=1)

cases = [
    ("Meals cap", run(items=[item("meals", 100)]), "PARTIAL_APPROVE"),
    ("Only alcohol", run(items=[item("alcohol", 50)]), "REJECT"),
    ("Missing receipt", run(items=[item("lodging", 150, False)]), "MANUAL_REVIEW"),
    ("Late claim", run(submitted="2026-08-01", items=[item("meals", 50)]), "MANUAL_REVIEW"),
    ("Business class", run(items=[item("airfare", 900, description="Business class flight")]), "MANUAL_REVIEW"),
    ("Above 2000", run(items=[item("conference_fees", 2500)]), "MANUAL_REVIEW"),
]

expected = ["APPROVE", "REJECT", "PARTIAL_APPROVE", "MANUAL_REVIEW", "MANUAL_REVIEW"]
for n, want in enumerate(expected, 1):
    cid = f"CLM-00{n}"
    cases.append((cid, rules_decision(cid), want))

passed = 0
for name, result, want in cases:
    ok = result["decision"] == want
    passed += ok
    print("PASS" if ok else "FAIL", name, "->", result["decision"])

print(f"{passed}/{len(cases)} passed")
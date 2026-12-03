"""Generate a synthetic policy library (~500 pages) that mimics a payments
company: payment, refund, chargeback, risk, KYC, settlement policies, each
with sections, numbers, tables-as-text, and ACL metadata. Deterministic
(seeded) so the golden set stays aligned with the corpus."""
import json, os, random

random.seed(7)
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "corpus")

TOPICS = [
    ("refund", "Refund Policy", "all"),
    ("chargeback", "Chargeback Handling Policy", "all"),
    ("payment_failure", "Payment Failure and Retry Policy", "all"),
    ("settlement", "Settlement and Payout Policy", "all"),
    ("kyc", "KYC and Onboarding Policy", "all"),
    ("risk_review", "Risk Review Policy", "risk"),
    ("fraud_escalation", "Fraud Escalation Playbook", "risk"),
    ("vendor_contracts", "Vendor Contract Policy", "legal"),
    ("data_retention", "Data Retention Policy", "all"),
    ("access_mgmt", "Access Management Policy", "security"),
]
REGIONS = ["US", "Canada", "UK", "EU", "Australia"]

def money(lo, hi): return f"{random.randrange(lo, hi, 50):,} USD"
def days(lo, hi): return f"{random.randint(lo, hi)} business days"

def sections_for(key, title, region):
    s = []
    if key == "refund":
        win = random.choice([30, 45, 60, 90])
        cap = money(2000, 8000)
        s = [
            ("Eligibility", f"A payment made in {region} can be refunded within {win} days of the transaction date if it has not been settled to the biller. Refunds after settlement require a reversal request instead."),
            ("Approval thresholds", f"Support agents may approve refunds up to 100 USD automatically. Refunds between 100 USD and 1,000 USD require a support lead. Refunds between 1,000 USD and 5,000 USD require a manager. Refunds above {cap} require a director and a risk review."),
            ("Processing time", f"Approved refunds in {region} are returned to the customer within {days(3, 10)}."),
            ("Exceptions", f"Duplicate payments and confirmed fraud cases in {region} bypass the standard window and may be refunded at any time with manager approval."),
        ]
    elif key == "chargeback":
        s = [
            ("Response timelines", f"Chargeback disputes in {region} must be answered within {days(7, 14)} of notification. Missing the deadline forfeits the dispute."),
            ("Evidence requirements", "A dispute response must include the transaction record, delivery or service confirmation, customer communication history, and the applicable policy text."),
            ("Thresholds", f"Chargebacks above {money(1000, 4000)} are escalated to the risk team before a response is filed."),
        ]
    elif key == "payment_failure":
        s = [
            ("Retry schedule", f"Failed payments in {region} are retried automatically after 1 hour, 24 hours, and 72 hours. After three failed retries the payment is marked unrecoverable."),
            ("Customer notification", f"Customers in {region} are notified after the first and third failure. Notifications include the failure reason code."),
            ("Common failure codes", "Code 101 means insufficient funds. Code 205 means an expired payment method. Code 310 means the biller rejected the payment. Code 400 means a risk hold."),
        ]
    elif key == "settlement":
        s = [
            ("Payout schedule", f"Settlements to billers in {region} run on business days at 14:00 local time. Funds settle within {days(1, 3)}."),
            ("Holds", f"A settlement in {region} is held when the risk score of the batch exceeds 7 out of 10, or when total batch value exceeds {money(50000, 200000)}."),
        ]
    elif key == "kyc":
        s = [
            ("Verification levels", f"Level 1 verification in {region} requires name, address, and date of birth. Level 2 adds a government ID. Level 3 adds proof of funds and is required for cumulative payments above {money(10000, 40000)} per year."),
            ("Re-verification", f"Accounts in {region} are re-verified every {random.choice([12, 24, 36])} months or after any high-risk event."),
        ]
    elif key == "risk_review":
        s = [
            ("Escalation", f"Transactions in {region} with a model risk score of 8 or higher are queued for manual review before settlement. Scores between 6 and 8 settle but are sampled at 20 percent."),
            ("Review SLA", f"Manual reviews in {region} must complete within {days(1, 2)}. Overdue reviews auto-escalate to the risk manager."),
            ("Model overrides", "A reviewer may override the model score with a documented reason. Overrides are audited monthly, and reviewers with an override precision below 60 percent receive recalibration training."),
        ]
    elif key == "fraud_escalation":
        s = [
            ("Immediate actions", f"Confirmed fraud in {region}: suspend the account, freeze pending settlements, notify the biller within 24 hours, and open an incident record."),
            ("Law enforcement", f"Cases above {money(5000, 20000)} in {region} are reported to law enforcement within {days(2, 5)}."),
        ]
    elif key == "vendor_contracts":
        s = [
            ("Penalty clauses", f"Vendor contracts in {region} include a late-delivery penalty of 2 percent of monthly fees per week, capped at 10 percent."),
            ("Renewal", f"Contracts in {region} auto-renew unless cancelled {days(30, 60)} before the end date."),
        ]
    elif key == "data_retention":
        s = [
            ("Retention periods", f"Transaction records in {region} are kept for {random.choice([5, 7, 10])} years. Support chat logs are kept for {random.choice([1, 2, 3])} years. Model training snapshots are kept for 18 months."),
            ("Deletion requests", f"Verified customer deletion requests in {region} are completed within {days(10, 30)}, except records under a legal hold."),
        ]
    elif key == "access_mgmt":
        s = [
            ("Access reviews", f"System access in {region} is reviewed quarterly. Unused accounts are disabled after {random.choice([30, 60, 90])} days of inactivity."),
            ("Offboarding", "When an employee leaves, identity is disabled in the central directory, sessions are revoked, and tool access is removed within 24 hours."),
        ]
    return s

def main():
    os.makedirs(OUT, exist_ok=True)
    manifest = []
    for key, title, acl in TOPICS:
        for region in REGIONS:
            doc_id = f"{key}_{region.lower()}"
            lines = [f"# {title} ({region})", ""]
            secs = sections_for(key, title, region)
            secs = secs + [
                ("Roles and responsibilities", f"The {title.lower()} in {region} is owned by its policy team. Agents apply the policy, leads review exceptions, managers approve threshold cases, and the policy owner team maintains the text."),
                ("Audit and reporting", f"All decisions under this policy in {region} are logged with a case id and reviewed monthly. Exception rates above 5 percent trigger a process review."),
            ]
            for name, text in secs:
                lines += [f"## {name}", "", text, ""]
                # pad each section with procedural filler so the corpus reaches ~500 pages
                for i in range(random.randint(16, 22)):
                    lines += [f"Procedure note {i+1} for {name.lower()} in {region}: the agent opens the case record, "
                              f"confirms the customer identity against the account profile, checks the current policy "
                              f"version and its effective date, records the decision with a reason code, attaches the "
                              f"supporting evidence, routes threshold cases to the approver queue, and logs the final "
                              f"outcome in the operations tool so the monthly audit can trace every step of the case.", ""]
            md = "\n".join(lines)
            meta = {"owner_team": {"refund": "payments", "chargeback": "payments",
                                   "payment_failure": "payments", "settlement": "treasury",
                                   "kyc": "compliance", "risk_review": "risk",
                                   "fraud_escalation": "risk", "vendor_contracts": "legal",
                                   "data_retention": "compliance", "access_mgmt": "security"}[key],
                    "allowed_roles": ["all"] if acl == "all" else [acl],
                    "region": region, "topic": key}
            with open(os.path.join(OUT, doc_id + ".md"), "w") as f:
                f.write(md)
            manifest.append({"doc_id": doc_id, "title": f"{title} ({region})",
                             "sections": [n for n, _ in secs], **meta})
    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    words = sum(len(open(os.path.join(OUT, m["doc_id"] + ".md")).read().split()) for m in manifest)
    print(f"{len(manifest)} documents, ~{words} words (~{words//450} pages at 450 words/page)")

if __name__ == "__main__":
    main()

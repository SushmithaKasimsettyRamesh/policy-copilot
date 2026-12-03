"""Build the GOLDEN DATASET: 150 policy questions written against known
sections, each with the expected doc, section, and a reference answer.
In the real company flow these are written by the ops/support team and
APPROVED BY MANAGERS before they count — the file carries an approval field
to mimic that workflow."""
import json, os, random, re

random.seed(11)
BASE = os.path.join(os.path.dirname(__file__), "..", "data")

TEMPLATES = {
    "Eligibility": ["How long do I have to refund a payment in {region}?",
                    "Can a settled payment in {region} be refunded directly?"],
    "Approval thresholds": ["Who approves a refund of 3,000 USD in {region}?",
                            "What refund amount needs a director in {region}?"],
    "Processing time": ["How fast does a customer in {region} get an approved refund?",
                        "What is the refund processing time in {region}?"],
    "Exceptions": ["Do duplicate payments in {region} follow the normal refund window?"],
    "Response timelines": ["How quickly must a chargeback in {region} be answered?"],
    "Evidence requirements": ["What evidence goes into a chargeback response?"],
    "Thresholds": ["When is a chargeback in {region} escalated to the risk team?"],
    "Retry schedule": ["What is the retry schedule for failed payments in {region}?"],
    "Common failure codes": ["What does payment failure code 205 mean?"],
    "Payout schedule": ["When do settlements run in {region}?"],
    "Holds": ["When is a settlement batch held in {region}?"],
    "Verification levels": ["What does Level 2 KYC verification require in {region}?"],
    "Re-verification": ["How often are accounts in {region} re-verified?"],
    "Escalation": ["What risk score sends a transaction in {region} to manual review?"],
    "Review SLA": ["How fast must a manual risk review in {region} finish?",
                   "What happens to overdue risk reviews in {region}?"],
    "Model overrides": ["Can a reviewer override the model risk score?"],
    "Immediate actions": ["What happens right after fraud is confirmed in {region}?"],
    "Retention periods": ["How long are transaction records in {region} kept?"],
    "Deletion requests": ["How fast are customer deletion requests in {region} completed?"],
    "Access reviews": ["How often is system access reviewed in {region}?"],
    "Offboarding": ["What happens to access when an employee leaves?",
                    "How fast is tool access removed after offboarding?"],
    "Law enforcement": ["When is fraud in {region} reported to law enforcement?"],
    "Customer notification": ["When are customers in {region} told about a failed payment?"],
    "Penalty clauses": ["What is the late-delivery penalty for vendors in {region}?"],
    "Renewal": ["How far in advance must a vendor contract in {region} be cancelled?"],
}

def main():
    manifest = json.load(open(os.path.join(BASE, "corpus", "manifest.json")))
    golden = []
    for m in manifest:
        md = open(os.path.join(BASE, "corpus", m["doc_id"] + ".md")).read()
        for section in m["sections"]:
            qs = TEMPLATES.get(section)
            if not qs:
                continue
            picks = random.sample(qs, k=min(2, len(qs)))
            # the reference answer is the section's first policy sentence
            sec = re.search(rf"## {re.escape(section)}\n\n(.+?)\n", md)
            for q in picks:
              q = q.format(region=m["region"])
              golden.append({
                "qid": f"g{len(golden):03d}", "question": q,
                "expected_doc": m["doc_id"], "expected_section": section,
                "reference_answer": sec.group(1) if sec else "",
                "allowed_roles": m["allowed_roles"],
                "written_by": "ops_team", "approved_by": "manager_payments",
                "approved": True})
    random.shuffle(golden)
    golden = golden[:150]
    with open(os.path.join(BASE, "golden", "golden.jsonl"), "w") as f:
        for g in golden:
            f.write(json.dumps(g) + "\n")
    print(f"{len(golden)} golden questions")

if __name__ == "__main__":
    main()

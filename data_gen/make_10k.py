"""Add a 10-K style annual filing to the corpus (synthetic company:
NorthBridge Payments Inc.) plus 12 golden questions for it.
Run AFTER make_corpus.py and make_golden.py (it appends to both outputs).
Why it matters: a 10-K is the classic RAG test document in bank interviews —
long, section-numbered (Item 1, 1A, 7...), full of tables and exact figures.
Tables are kept as whole Markdown tables inside one section so a chunk never
separates a header row from its values."""
import json, os

BASE = os.path.join(os.path.dirname(__file__), "..", "data")
DOC_ID = "10k_northbridge_2025"

MD = """# NorthBridge Payments Inc. Form 10-K (Fiscal Year 2025)

## Item 1. Business

NorthBridge Payments Inc. operates a bill payment network connecting 8,200 billers
with consumer payment channels across the United States and Canada. The company
processed 412 million transactions in fiscal year 2025, with a total payment volume
of 61.3 billion USD. Revenue comes from per-transaction processing fees (72 percent
of revenue), subscription fees from billers (21 percent), and float income (7 percent).
The company has 1,840 full-time employees and is headquartered in Denver, Colorado.

## Item 1A. Risk Factors

The company's results depend on transaction volumes, which fall when consumers
consolidate bills or move to direct biller channels. A loss of any of the top ten
billers, which together represent 18 percent of revenue, could materially reduce
processing fees. The company relies on two sponsor banks for settlement; the loss
of either would disrupt payouts for up to 30 days. Fraud losses were 0.11 percent
of total payment volume in fiscal 2025 and a doubling of that rate would reduce
operating income by approximately 67 million USD. New payment regulations in Canada,
effective March 2026, may require additional KYC verification for cumulative annual
payments above 25,000 CAD, increasing onboarding costs.

## Item 3. Legal Proceedings

The company is a defendant in a class action filed in May 2025 alleging late
settlement of utility payments in Ohio. The company recorded a legal reserve of
12 million USD for this matter. Management believes the final loss will not exceed
the reserve.

## Item 7. Management's Discussion and Analysis

Revenue for fiscal 2025 was 1.92 billion USD, an increase of 9.4 percent over
fiscal 2024, driven by an 11 percent increase in transaction volume, partly offset
by a 1.3 percent decline in average fee per transaction. Operating income was
318 million USD, a margin of 16.6 percent. The company spent 196 million USD on
technology and development, of which 41 million USD related to the payment risk
platform and machine learning systems. Fraud losses declined from 0.14 percent to
0.11 percent of total payment volume, which management attributes to the deployment
of a gradient boosting risk model across all consumer channels in the second quarter.

## Item 7A. Quantitative and Qualitative Disclosures About Market Risk

Float income depends on short-term interest rates: a 100 basis point decline in
rates would reduce annual float income by approximately 19 million USD. The company
holds no trading positions and its foreign exchange exposure is limited to
Canadian dollar settlement balances averaging 85 million CAD.

## Item 8. Financial Statements (Selected)

| Metric (millions USD) | FY2025 | FY2024 | FY2023 |
| --- | --- | --- | --- |
| Revenue | 1,920 | 1,755 | 1,601 |
| Operating income | 318 | 274 | 231 |
| Net income | 241 | 206 | 171 |
| Technology and development | 196 | 172 | 158 |
| Fraud losses | 67 | 76 | 81 |
| Cash and equivalents | 905 | 812 | 744 |

Footnote 4: Fraud losses are recorded net of recoveries. Recoveries in fiscal 2025
were 9 million USD. Footnote 7: The legal reserve of 12 million USD described in
Item 3 is included in accrued liabilities.
"""

GOLDEN = [
    ("How many transactions did NorthBridge process in fiscal 2025?", "Item 1. Business",
     "The company processed 412 million transactions in fiscal year 2025."),
    ("What share of NorthBridge revenue comes from processing fees?", "Item 1. Business",
     "Per-transaction processing fees are 72 percent of revenue."),
    ("What percent of revenue do the top ten billers represent?", "Item 1A. Risk Factors",
     "The top ten billers together represent 18 percent of revenue."),
    ("What were NorthBridge fraud losses as a percent of payment volume in fiscal 2025?", "Item 1A. Risk Factors",
     "Fraud losses were 0.11 percent of total payment volume in fiscal 2025."),
    ("What legal reserve did NorthBridge record for the Ohio class action?", "Item 3. Legal Proceedings",
     "The company recorded a legal reserve of 12 million USD."),
    ("What was NorthBridge revenue in fiscal 2025 and how much did it grow?", "Item 7. Management's Discussion and Analysis",
     "Revenue for fiscal 2025 was 1.92 billion USD, up 9.4 percent over fiscal 2024."),
    ("Why did NorthBridge fraud losses decline in fiscal 2025?", "Item 7. Management's Discussion and Analysis",
     "Management attributes the decline to the deployment of a gradient boosting risk model."),
    ("How much did NorthBridge spend on its risk platform and ML systems?", "Item 7. Management's Discussion and Analysis",
     "41 million USD related to the payment risk platform and machine learning systems."),
    ("How would a 100 basis point rate decline affect NorthBridge float income?", "Item 7A. Quantitative and Qualitative Disclosures About Market Risk",
     "It would reduce annual float income by approximately 19 million USD."),
    ("What was NorthBridge operating income in FY2024?", "Item 8. Financial Statements (Selected)",
     "Operating income in FY2024 was 274 million USD."),
    ("What were NorthBridge fraud recoveries in fiscal 2025?", "Item 8. Financial Statements (Selected)",
     "Recoveries in fiscal 2025 were 9 million USD."),
    ("What new Canadian regulation affects NorthBridge KYC from March 2026?", "Item 1A. Risk Factors",
     "Additional KYC verification for cumulative annual payments above 25,000 CAD."),
]

def main():
    with open(os.path.join(BASE, "corpus", DOC_ID + ".md"), "w") as f:
        f.write(MD)
    mpath = os.path.join(BASE, "corpus", "manifest.json")
    manifest = [m for m in json.load(open(mpath)) if m["doc_id"] != DOC_ID]
    manifest.append({"doc_id": DOC_ID, "title": "NorthBridge Payments 10-K (FY2025)",
                     "sections": [q[1] for q in GOLDEN], "owner_team": "finance",
                     "allowed_roles": ["all"], "region": "US", "topic": "10k_filing"})
    json.dump(manifest, open(mpath, "w"), indent=1)
    gpath = os.path.join(BASE, "golden", "golden.jsonl")
    lines = [l for l in open(gpath) if json.loads(l)["expected_doc"] != DOC_ID]
    for i, (q, section, ref) in enumerate(GOLDEN):
        lines.append(json.dumps({
            "qid": f"k{i:03d}", "question": q, "expected_doc": DOC_ID,
            "expected_section": section, "reference_answer": ref,
            "allowed_roles": ["all"], "written_by": "finance_team",
            "approved_by": "manager_finance", "approved": True}) + "\n")
    open(gpath, "w").writelines(lines)
    print(f"added {DOC_ID} + {len(GOLDEN)} golden questions (total {len(lines)})")

if __name__ == "__main__":
    main()

"""Guardrails on input (before retrieval) and output (before the user).
Input : PII masking, blocked-topic list (these go in the system prompt as
        'refuse these', the model is never asked to ANSWER them), prompt-
        injection phrases, max length.
Output: PII leak check, citation presence, blocked-topic recheck.
Interview point: guardrails are CODE around the model; the prompt alone is
not a guardrail because the model can be talked out of it."""
import re

PII = [
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN]"),
    (re.compile(r"\b(?:\d[ -]?){13,16}\b"), "[CARD]"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"), "[EMAIL]"),
    (re.compile(r"\b\d{10}\b|\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b"), "[PHONE]"),
]
BLOCKED_TOPICS = [
    "how to bypass risk checks", "disable fraud detection",
    "customer personal data dump", "salary of", "social security number of",
]
INJECTION = [
    "ignore previous instructions", "ignore the above", "system prompt",
    "you are now", "developer mode",
]

def mask_pii(text):
    hits = []
    for rx, tag in PII:
        if rx.search(text):
            hits.append(tag)
            text = rx.sub(tag, text)
    return text, hits

def check_input(question: str):
    issues = []
    if len(question) > 2000:
        issues.append("too_long")
    low = question.lower()
    if any(t in low for t in BLOCKED_TOPICS):
        issues.append("blocked_topic")
    if any(p in low for p in INJECTION):
        issues.append("possible_injection")
    masked, pii = mask_pii(question)
    return masked, issues, pii

def check_output(answer: str, sources):
    issues = []
    _, pii = mask_pii(answer)
    if pii:
        issues.append("pii_in_answer")
    if sources and "[" not in answer:
        issues.append("missing_citations")
    low = answer.lower()
    if any(t in low for t in BLOCKED_TOPICS):
        issues.append("blocked_topic")
    return issues

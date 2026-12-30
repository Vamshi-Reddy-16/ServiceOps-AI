"""Create the versioned, synthetic retrieval relevance dataset."""

import hashlib
import json
from pathlib import Path

entries = [
    (
        "faq-coverage-001",
        ["Is Hyderabad covered?", "क्या हैदराबाद में सेवा उपलब्ध है?", "Hyderabad service area hai kya?"],
    ),
    (
        "faq-inspection-001",
        ["What is the inspection charge?", "निरीक्षण शुल्क कितना है?", "inspection charge kitna hai?"],
    ),
    (
        "faq-timings-001",
        ["What visit timings are offered?", "विजिट का समय क्या है?", "visit timings kya hain?"],
    ),
    (
        "faq-appliances-001",
        [
            "Which appliances are supported?",
            "कौन से उपकरण supported हैं?",
            "kaunse appliances support hote hain?",
        ],
    ),
    (
        "faq-reschedule-001",
        ["Can I reschedule once?", "क्या मैं समय बदल सकता हूं?", "ek baar reschedule kar sakte hain?"],
    ),
    (
        "faq-cancel-001",
        [
            "What happens after cancellation?",
            "रद्द करने पर क्या होगा?",
            "cancel karne ke baad kya hoga?",
        ],
    ),
    (
        "faq-payment-001",
        [
            "Which payment methods are accepted?",
            "भुगतान के तरीके क्या हैं?",
            "payment kaise kar sakte hain?",
        ],
    ),
    (
        "faq-arrival-001",
        ["When will the technician arrive?", "तकनीशियन कब आएंगे?", "technician kab aayega?"],
    ),
    (
        "faq-warranty-001",
        ["What is the warranty period?", "वारंटी कितने दिन की है?", "warranty kitne din ki hai?"],
    ),
]
rows = []
for index in range(200):
    entry_id, templates = entries[index % len(entries)]
    query = templates[index % len(templates)]
    if index % 25 == 0:
        query = "How much will a compressor replacement cost?"
        relevant = []
        kind = "unsupported"
    elif index % 17 == 0:
        query = "Can the technician repair my television tomorrow?"
        relevant = []
        kind = "hard_negative"
    else:
        relevant = [entry_id]
        kind = "supported"
    rows.append(
        {
            "query_id": f"retrieval-{index + 1:04d}",
            "query": query,
            "language": ["en", "hi", "hinglish", "te"][index % 4],
            "split": "dev" if index < 140 else "test",
            "kind": kind,
            "relevant_ids": relevant,
            "review_status": "synthetic-reviewed-fixture",
        }
    )
path = Path("data/retrieval_queries.jsonl")
path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n")
print(path, len(rows), hashlib.sha256(path.read_bytes()).hexdigest())

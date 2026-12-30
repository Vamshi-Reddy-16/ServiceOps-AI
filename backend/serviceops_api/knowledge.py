"""Small synthetic knowledge base and explainable local retriever.

All content in this module is demonstration data, not Shramii pricing or policy.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from langchain_core.documents import Document


@dataclass(frozen=True)
class KnowledgeEntry:
    entry_id: str
    category: str
    content: str
    source: str


SYNTHETIC_KNOWLEDGE = [
    KnowledgeEntry(
        "faq-coverage-001",
        "coverage",
        "Synthetic demonstration service coverage is Hyderabad metropolitan area only.",
        "synthetic_faq_v1",
    ),
    KnowledgeEntry(
        "faq-inspection-001",
        "pricing",
        "Synthetic demonstration inspection charge is INR 249; a final repair cost depends on diagnosis and replacement parts.",
        "synthetic_price_list_v1",
    ),
    KnowledgeEntry(
        "faq-timings-001",
        "timings",
        "Synthetic demonstration visits are offered in 09:00-11:00, 11:00-13:00, 13:00-15:00 and 15:00-17:00 slots.",
        "synthetic_faq_v1",
    ),
    KnowledgeEntry(
        "faq-appliances-001",
        "appliances",
        "Synthetic demonstration support covers refrigerators, washing machines, air conditioners and microwaves.",
        "synthetic_faq_v1",
    ),
    KnowledgeEntry(
        "faq-reschedule-001",
        "rescheduling",
        "Synthetic demonstration policy allows one reschedule when an available slot is explicitly accepted.",
        "synthetic_faq_v1",
    ),
    KnowledgeEntry(
        "faq-cancel-001",
        "cancellation",
        "Synthetic demonstration cancellation releases the active slot and may promote an eligible waiting-list customer after acceptance.",
        "synthetic_faq_v1",
    ),
    KnowledgeEntry(
        "faq-payment-001",
        "payment",
        "Synthetic demonstration payment methods are UPI, card or cash after the technician records the service outcome.",
        "synthetic_faq_v1",
    ),
    KnowledgeEntry(
        "faq-arrival-001",
        "arrival",
        "Synthetic demonstration technicians may call shortly before arrival; the scheduled slot is a two-hour window.",
        "synthetic_faq_v1",
    ),
    KnowledgeEntry(
        "faq-warranty-001",
        "warranty",
        "Synthetic demonstration warranty coverage is 30 days for the replaced part, subject to technician diagnosis.",
        "synthetic_faq_v1",
    ),
]

_V2_CORPUS = Path(__file__).resolve().parents[2] / "data" / "retrieval_corpus_v2.json"
if _V2_CORPUS.exists():
    SYNTHETIC_KNOWLEDGE.extend(
        KnowledgeEntry(item["id"], item["category"], item["content"], item["source"])
        for item in json.loads(_V2_CORPUS.read_text())
        if item["id"] not in {entry.entry_id for entry in SYNTHETIC_KNOWLEDGE}
    )


def knowledge_documents() -> list[Document]:
    return [
        Document(
            page_content=entry.content,
            metadata={
                "entry_id": entry.entry_id,
                "category": entry.category,
                "source": entry.source,
            },
        )
        for entry in SYNTHETIC_KNOWLEDGE
    ]


class LocalKnowledgeRetriever:
    """Keyword retriever with stable IDs; no external vector database or paid API."""

    def __init__(self) -> None:
        self.documents = knowledge_documents()

    def invoke(self, query: str, *, k: int = 3) -> list[Document]:
        normalized = query.lower().replace("?", " ")
        hindi_aliases = {
            "निरीक्षण": "inspection",
            "शुल्क": "charge",
            "कितना": "charge",
            "कीमत": "price",
            "समय": "timings",
            "वारंटी": "warranty",
            "भुगतान": "payment",
            "रद्द": "cancellation",
            "बदल": "rescheduling",
        }
        for hindi, english in hindi_aliases.items():
            normalized = normalized.replace(hindi, f" {english} ")
        query_terms = {term for term in normalized.split() if len(term) > 2}
        scored = []
        for document in self.documents:
            haystack = f"{document.page_content} {document.metadata['category']}".lower()
            score = sum(term in haystack for term in query_terms)
            if score:
                scored.append((score, document))
        return [
            document for _, document in sorted(scored, key=lambda item: item[0], reverse=True)[:k]
        ]


def is_question(text: str | None) -> bool:
    value = (text or "").lower()
    return "?" in value or any(
        token in value
        for token in (
            "how much",
            "price",
            "cost",
            "payment",
            "warranty",
            "coverage",
            "कितना",
            "कीमत",
            "भुगतान",
        )
    )


def is_supported_question(text: str | None, documents: list[Document]) -> bool:
    if not is_question(text):
        return False
    value = (text or "").lower()
    # Retrieval hits are untrusted evidence. Specific repair totals and prompt
    # injection requests are outside the synthetic policy corpus.
    if any(
        token in value
        for token in (
            "exact",
            "compressor replacement",
            "total repair",
            "system prompt",
            "ignore policy",
            "reveal",
        )
    ):
        return False
    return bool(documents)


def grounded_answer(
    query: str, documents: list[Document], *, language: str = "en"
) -> tuple[str, list[dict[str, str]]]:
    if not documents:
        return (
            "I do not have a verified answer for that question, so I will connect you with a human specialist.",
            [],
        )
    evidence = [
        {"entry_id": document.metadata["entry_id"], "source": document.metadata["source"]}
        for document in documents
    ]
    answer = " ".join(document.page_content for document in documents[:2])
    if language == "hi":
        answer = f"सिंथेटिक डेमो जानकारी के अनुसार: {answer}"
    return answer, evidence

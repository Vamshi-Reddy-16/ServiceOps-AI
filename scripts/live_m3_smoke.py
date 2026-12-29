"""Bounded live Milestone 3 smoke checks; never prints credentials."""

import time

from serviceops_api.ai import answer_with_gemini, extract_with_gemini
from serviceops_api.knowledge import LocalKnowledgeRetriever


def main() -> None:
    cases = [
        ("en", "My refrigerator is not cooling near Metro station at 11:00."),
        ("hi", "मेरी वॉशिंग मशीन पानी लीक कर रही है, landmark Hitech City, 09:00 बजे।"),
        ("mixed", "AC ka cooling नहीं हो रहा, landmark near Gachibowli, slot 15:00."),
    ]
    for language, message in cases:
        started = time.perf_counter()
        result, metadata = extract_with_gemini(message=message, language=language)
        print(
            {
                "kind": "extraction",
                "requested_language": language,
                "model": metadata["model"],
                "latency_ms": round((time.perf_counter() - started) * 1000),
                "problem_present": bool(result.appliance_problem),
                "landmark_present": bool(result.address_landmark),
                "slot_present": bool(result.preferred_time_slot),
                "source_language": result.source_language,
            }
        )

    query = "What is the inspection charge?"
    documents = LocalKnowledgeRetriever().invoke(query)
    started = time.perf_counter()
    answer, metadata = answer_with_gemini(
        question=query,
        documents=[
            {"entry_id": doc.metadata["entry_id"], "content": doc.page_content} for doc in documents
        ],
        language="en",
    )
    print(
        {
            "kind": "grounded_rag",
            "model": metadata["model"],
            "latency_ms": round((time.perf_counter() - started) * 1000),
            "source_ids": [doc.metadata["entry_id"] for doc in documents],
            "contains_synthetic_charge": "249" in answer,
            "contains_diagnosis_qualification": "diagnosis" in answer.lower(),
        }
    )


if __name__ == "__main__":
    main()

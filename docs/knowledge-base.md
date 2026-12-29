# Synthetic knowledge base

The FAQ and price-list entries in `serviceops_api/knowledge.py` are version-controlled synthetic demonstration data. They are not Shramii prices, policies, or customer records. Each entry has a stable identifier, category, source label, and content. The local keyword retriever returns those identifiers as evidence so an answer can be audited without adding a paid vector database.

The INR 249 inspection charge is a demonstration value only. The repair total is intentionally not invented because it depends on diagnosis and replacement parts. Unsupported repair-cost questions are escalated to a human.

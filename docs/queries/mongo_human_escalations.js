db.human_escalations.find(
  { status: "open" },
  { _id: 0, customer_id: 1, visit_id: 1, run_id: 1, reason: 1, created_at: 1 }
).sort({ created_at: -1 })


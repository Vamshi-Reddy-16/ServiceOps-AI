db.call_transcripts.findOne(
  {},
  { _id: 0, schema_version: 1, customer_id: 1, visit_id: 1, run_id: 1, transcript: 1, created_at: 1 }
)


# Milestone 3 live verification

Live verification was performed with the ignored local `backend/.env`; no credential values were printed, returned, or committed.

- Gemini model catalog discovery returned `gemini-3.5-flash-lite` with `generateContent` support. `gemini-2.5-flash-lite` was rejected for this project as unavailable to new users, so the configured project default was updated.
- Three bounded live structured-extraction calls succeeded for English, Hindi, and mixed Hinglish inputs using `gemini-3.5-flash-lite`.
- A bounded grounded RAG call retrieved `faq-inspection-001` and returned the synthetic INR 249 inspection charge. A grounding guard preserves the source limitation that final repair cost depends on diagnosis and replacement parts.
- A full synthetic graph run completed with Gemini extraction and a confirmed existing PostgreSQL allocation.
- LangSmith project `serviceops-ai` contains a successful root graph trace and a controlled failed model trace. These are genuine remote traces, not local execution-history records.

Verified trace links:

- [Successful LangGraph trace](https://smith.langchain.com/o/b3d1067e-b449-4792-a27d-96fea6a27c9a/projects/p/be97c21d-ae1d-4e1b-a720-f747d37997f9/r/01a2c307-86a7-7252-9c68-962e40c108eb?poll=true) — success, 8.378 seconds, 271 prompt / 107 completion / 378 total tokens.
- [Controlled failed model trace](https://smith.langchain.com/o/b3d1067e-b449-4792-a27d-96fea6a27c9a/projects/p/be97c21d-ae1d-4e1b-a720-f747d37997f9/r/01a2c305-8249-7782-91ba-97579ad29962?poll=true) — expected `NotFound` for an intentionally invalid model, 2.369 seconds, no tokens billed.

The successful API calls demonstrate operational quota eligibility for this bounded project access. The Google API does not expose an account billing-tier field through the model-list or generation response used here, so this is not a claim about the account’s billing configuration. No bulk benchmarking or unbounded generation was performed.

## Milestone 6B post-upgrade smoke

After dependency modernization, a bounded live run again executed
`gemini-3.5-flash-lite` for English, Hindi and mixed Hinglish extraction. The
observed latencies were 5.720s, 6.477s and 6.070s; all three returned
validated appliance, landmark and time fields. A grounded inspection-charge
query retrieved `faq-inspection-001` and preserved the diagnosis/parts
qualification. A Hindi payment query retrieved `faq-payment-001` and returned
the supported payment methods.

A separate controlled call using the intentionally invalid model name
`gemini-model-does-not-exist` failed with `GoogleModelNotFoundError` and was
handled as `ModelProviderError`. No credentials or customer PII were printed.
The genuine LangSmith trace links above remain the hosted evidence; local
execution history is not represented as a hosted trace.

## Milestone 7 bounded rerun

On 2026-12-30, the configured local credentials were used for four bounded
synthetic calls after the retrieval implementation was added: English, Hindi
and mixed-language structured extraction plus one grounded inspection-charge
answer. All four calls succeeded with `gemini-3.5-flash-lite`; observed
latencies were 11281 ms, 949 ms, 1277 ms and 8942 ms respectively. The answer
included the synthetic INR 249 qualification and diagnosis/parts limitation.
No credential, prompt, or customer PII was printed. The existing hosted
success and controlled-failure LangSmith links above remain the authoritative
trace evidence; this local rerun is not relabelled as a new hosted trace.

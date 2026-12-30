export type Customer = { id: string; full_name: string; phone: string; preferred_language: 'en' | 'hi'; address: string; landmark: string }
export type Technician = { id: string; full_name: string; phone: string; service_area: string; is_active: boolean; skills?: string[] }
export type Visit = { id: string; customer_id: string; service_date: string; appliance_type: string; appliance_problem: string; service_duration_minutes?: number; priority?: number; location_label?: string; preferred_language: string; status: string }
export type Slot = { id: string; technician_id: string; service_date: string; starts_at: string; ends_at: string; status: string }
export type WaitingListEntry = { id: string; customer_id: string; service_date: string; appliance_type: string; appliance_problem: string; preferred_time_window: string; status: string; position: number }
export type ScheduleAllocation = { allocation_id: string; visit_id: string; slot_id: string; technician_id: string; starts_at: string; ends_at: string; status: string }
export type CallResponse = { id: string; visit_id: string; response_key: string; outcome: string; raw_input: string | null; notes: string | null; recorded_at: string }
export type WorkflowState = {
  run_id: string; customer_id?: string; visit_id?: string; service_date?: string; preferred_language?: string
  current_node: string; customer_message: string; action?: string | null; decision?: string | null; decision_reason?: string | null; human_escalation_status: string
  conversation_transcript: Array<{ speaker: string; text: string; language?: string }>; extracted_details: Record<string, unknown>; validation_issues: string[]; requested_time_slot?: string | null; urgency?: string | null; do_not_call: boolean; customer_questions: string[]; retrieved_sources: Array<Record<string, unknown>>; rag_answer?: string | null; model_execution: Record<string, unknown>; awaiting_customer: boolean; terminal: boolean; alternatives: string[]; execution_history: Array<Record<string, unknown>>; persistence_outcomes: Array<Record<string, unknown>>
}
export type KnowledgeDocument = { id: string; filename: string; media_type: string; sha256: string; version: number; index_status: string; source: string; metadata: Record<string, unknown>; created_at: string }
export type RetrievalHit = { chunk_id: string; document_id: string; text: string; source_id: string; lexical_score: number; semantic_score: number; rrf_score: number; rank: number; metadata: Record<string, unknown> }
export type RetrievalResponse = { query: string; model: string; latency_ms: number; abstained: boolean; evidence_threshold: number; hits: RetrievalHit[] }
export type BenchmarkReport = { dataset: { records: number; sha256: string; splits?: Record<string, number>; dev?: number; test?: number; audit?: Record<string, unknown> }; models?: Record<string, Record<string, unknown>>; configuration?: Record<string, unknown>; methods: Record<string, Record<string, unknown>>; limitations: string[] }
export type AuthUser = { id: string; email: string; full_name: string; role: string; is_active: boolean }
export type AuditEvent = { id: string; actor_user_id: string | null; action: string; resource_type: string; resource_id: string | null; request_id: string | null; created_at: string }
export type UserSession = { id: string; created_at: string; last_seen_at: string; expires_at: string; revoked_at: string | null; current: boolean }
export type DecisionLog = { run_id: string; customer_id: string; visit_id: string; decision: string; reason: string; created_at: string }
export type Escalation = { run_id: string; customer_id: string; visit_id: string; reason: string; status: string; created_at: string }
export type VoiceCapabilities = { stt_mode: string; whisper_available: boolean; configured_model: string; supported_languages: string[]; tts: string; raw_audio_retained_by_default: boolean; max_audio_bytes: number; max_duration_seconds: number }
export type TranscriptionResult = { transcript: string; language: string; mode: string; model: string; latency_ms: number; warning?: string }
export type VoiceBenchmark = { results: Record<string, { mean_wer: number; mean_cer: number; mean_latency_ms: number; real_time_factor: number }>; dataset: { name: string; samples_per_language: number; license: string } }
export type TwilioStatus = { provider: string; enabled: boolean; mode: 'twilio' | 'deterministic'; webhook_validation: boolean; message: string }
export type TelephonyCall = { run_id: string; customer_id: string; visit_id: string; provider: string; status: string; reason: string; created_at: string }
export type OptimizationRun = { id: string; service_date: string; status: string; engine: string; objective_weights: Record<string, number>; proposal: { assignments: Array<{ visit_id: string; slot_id: string; reason: string }>; unassigned_visit_ids: string[] }; metrics: Record<string, number>; created_at: string }
export type BackgroundJob = { id: string; job_type: string; status: string; priority: number; progress: number; result?: Record<string, unknown> | null; error?: string | null; correlation_id: string; attempts: number; worker_id?: string | null; created_at: string; finished_at?: string | null }
export type EvaluationReport = { evaluation_version: string; run_id: string; mode: string; dataset: { label_status: string; sha256: string }; metrics: Record<string, { cases: number; passed: number; accuracy: number; status: string }>; provider_evaluations: Record<string, { status: string; reason?: string }>; reliability: { status: string; reason?: string }; limitations: string[] }

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1'
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const csrf = document.cookie.split('; ').find((item) => item.startsWith('serviceops_csrf='))?.split('=')[1]
  const response = await fetch(`${API_BASE}${path}`, { credentials: 'include', headers: { 'Content-Type': 'application/json', ...(csrf && init?.method && init.method !== 'GET' ? { 'X-CSRF-Token': csrf } : {}), ...(init?.headers ?? {}) }, ...init })
  if (!response.ok) { const body = await response.json().catch(() => null) as { detail?: string } | null; throw new Error(body?.detail ?? `Request failed (${response.status})`) }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}
export const api = {
  me: () => request<AuthUser>('/auth/me'),
  login: (email: string, password: string) => request<AuthUser>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  register: (email: string, full_name: string, password: string) => request<AuthUser>('/auth/register', { method: 'POST', body: JSON.stringify({ email, full_name, password }) }),
  logout: (csrf: string) => request<void>('/auth/logout', { method: 'POST', headers: { 'X-CSRF-Token': csrf } }),
  users: () => request<AuthUser[]>('/auth/users'),
  audit: () => request<AuditEvent[]>('/auth/audit'),
  sessions: () => request<UserSession[]>('/auth/sessions'),
  revokeSession: (id: string, csrf: string) => request<void>(`/auth/sessions/${id}`, { method: 'DELETE', headers: { 'X-CSRF-Token': csrf } }),
  customers: () => request<Customer[]>('/customers'), technicians: () => request<Technician[]>('/technicians'),
  visits: (date?: string) => request<Visit[]>(`/visits${date ? `?service_date=${date}` : ''}`), slots: (date: string) => request<Slot[]>(`/slots?service_date=${date}`), schedule: (date: string) => request<ScheduleAllocation[]>(`/schedule?service_date=${date}`), waitingList: (date: string) => request<WaitingListEntry[]>(`/waiting-list?service_date=${date}`), callResponses: (visitId: string) => request<CallResponse[]>(`/visits/${visitId}/call-responses`), decisions: () => request<DecisionLog[]>('/decision-logs'), escalations: () => request<Escalation[]>('/human-escalations'),
  startInteraction: (payload: { customer_id: string; visit_id: string; service_date: string; preferred_language: string }) => request<WorkflowState>('/interactions', { method: 'POST', body: JSON.stringify(payload) }),
  submitResponse: (runId: string, response: string | null) => request<WorkflowState>(`/interactions/${runId}/responses`, { method: 'POST', body: JSON.stringify({ response }) }),
  fullDay: (date: string) => request<WorkflowState[]>(`/simulations/full-day?service_date=${date}`, { method: 'POST' }),
  knowledgeDocuments: () => request<KnowledgeDocument[]>('/knowledge/documents'),
  knowledgeSearch: (query: string, k = 5) => request<RetrievalResponse>('/knowledge/search', { method: 'POST', body: JSON.stringify({ query, k }) }),
  knowledgeBenchmark: () => request<BenchmarkReport>('/knowledge/benchmark'),
  optimizationRuns: (date?: string) => request<OptimizationRun[]>(`/optimization/runs${date ? `?service_date=${date}` : ''}`),
  createOptimization: (date: string, weights: Record<string, number>) => request<OptimizationRun>(`/optimization/proposals?service_date=${date}`, { method: 'POST', body: JSON.stringify(weights) }),
  approveOptimization: (id: string) => request<OptimizationRun>(`/optimization/runs/${id}/approve`, { method: 'POST' }),
  jobs: (status?: string) => request<BackgroundJob[]>(`/jobs${status ? `?status=${status}` : ''}`),
  createJob: (job_type: string, payload: Record<string, unknown>, idempotency_key: string, priority = 50) => request<BackgroundJob>('/jobs', { method: 'POST', body: JSON.stringify({ job_type, payload, idempotency_key, priority }) }),
  cancelJob: (id: string) => request<BackgroundJob>(`/jobs/${id}/cancel`, { method: 'POST' }),
  retryJob: (id: string) => request<BackgroundJob>(`/jobs/${id}/retry`, { method: 'POST' }),
  jobMetrics: () => request<{ counts: Record<string, number>; redis_available?: boolean; worker_transport: string; delivery_semantics: string }>('/jobs/metrics'),
  jobEvents: (id: string) => new EventSource(`${API_BASE}/jobs/${id}/events`, { withCredentials: true }),
  evaluationLatest: () => request<EvaluationReport>('/evaluations/latest'),
  evaluationReliability: () => request<Record<string, unknown>>('/evaluations/reliability'),
  runEvaluation: (idempotency_key: string) => request<{ job_id: string; status: string; mode: string }>('/evaluations/run', { method: 'POST', body: JSON.stringify({ suite: 'deterministic', idempotency_key: idempotency_key }) }),
  evaluationDownload: (format: 'json' | 'csv') => `${API_BASE}/evaluations/download?format=${format}`,
  operationsReport: (start?: string, end?: string) => request<Record<string, unknown>>(`/reports/operations${start ? `?start=${start}&end=${end ?? start}` : ''}`),
  operationsReportDownload: (format: 'pdf' | 'csv' | 'json') => `${API_BASE}/reports/export?format=${format}`,
  voiceCapabilities: () => request<VoiceCapabilities>('/voice/capabilities'),
  voiceBenchmark: () => request<VoiceBenchmark>('/voice/benchmark'),
  transcribe: async (file: File, language: string, fallbackText: string) => {
    const form = new FormData(); form.append('audio', file); form.append('language', language); if (fallbackText) form.append('fallback_text', fallbackText)
    const response = await fetch(`${API_BASE}/voice/transcribe`, { method: 'POST', credentials: 'include', body: form })
    if (!response.ok) { const body = await response.json().catch(() => null) as { detail?: string } | null; throw new Error(body?.detail ?? `Request failed (${response.status})`) }
    return response.json() as Promise<TranscriptionResult>
  },
  voiceTurn: (runId: string, text: string, language: string) => request<WorkflowState>('/voice/turn', { method: 'POST', body: JSON.stringify({ run_id: runId, text, language }) }),
  ttsAudio: async (text: string, language: string) => {
    const form = new FormData(); form.append('text', text); form.append('language', language)
    const response = await fetch(`${API_BASE}/voice/tts/audio`, { method: 'POST', credentials: 'include', body: form })
    if (!response.ok) throw new Error('Local TTS unavailable; use browser speech synthesis.')
    return response.blob()
  },
  twilioStatus: () => request<TwilioStatus>('/twilio/status'),
  twilioCalls: () => request<TelephonyCall[]>('/twilio/calls'),
  startTwilioCall: (payload: { customer_id: string; visit_id: string; service_date: string; preferred_language: string; test_number?: string; consent: boolean; run_id?: string }) => request<{ run_id: string; status: string; provider: string; placed: boolean }>('/twilio/calls', { method: 'POST', body: JSON.stringify(payload) }),
  uploadKnowledgeDocument: async (file: File) => {
    const form = new FormData(); form.append('file', file)
    const response = await fetch(`${API_BASE}/knowledge/documents`, { method: 'POST', credentials: 'include', body: form, headers: { 'X-CSRF-Token': document.cookie.split('; ').find((item) => item.startsWith('serviceops_csrf='))?.split('=')[1] ?? '' } })
    if (!response.ok) { const body = await response.json().catch(() => null) as { detail?: string } | null; throw new Error(body?.detail ?? `Request failed (${response.status})`) }
    return response.json() as Promise<KnowledgeDocument>
  },
}
export function formatTime(value: string) { return new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit', hour12: false }).format(new Date(value)) }
export function formatDate(value: string) { return new Intl.DateTimeFormat('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }).format(new Date(`${value}T00:00:00`)) }

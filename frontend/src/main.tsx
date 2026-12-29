import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './styles.css'

function App() {
  return (
    <main className="min-h-screen bg-slate-950 px-6 py-12 text-slate-100">
      <section className="mx-auto max-w-5xl">
        <div className="mb-12 flex items-center justify-between">
          <div>
            <p className="mb-3 text-sm font-semibold uppercase tracking-[0.25em] text-cyan-400">Shramii AI</p>
            <h1 className="text-4xl font-bold tracking-tight">ServiceOps-AI</h1>
          </div>
          <span className="rounded-full border border-cyan-400/30 bg-cyan-400/10 px-4 py-2 text-sm text-cyan-300">Milestone 0</span>
        </div>
        <div className="grid gap-6 md:grid-cols-[1.4fr_1fr]">
          <article className="rounded-2xl border border-slate-800 bg-slate-900 p-8 shadow-2xl shadow-cyan-950/20">
            <p className="mb-3 text-sm text-slate-400">Appointment operations console</p>
            <h2 className="mb-4 text-2xl font-semibold">A calm, reliable start for every service visit.</h2>
            <p className="leading-7 text-slate-300">The scheduling workspace is being prepared for customer confirmations, technician allocation and human escalation.</p>
          </article>
          <aside className="rounded-2xl border border-slate-800 bg-slate-900/70 p-8">
            <p className="mb-5 text-sm font-semibold text-slate-300">Foundation status</p>
            <div className="space-y-4 text-sm">
              <Status label="Frontend shell" />
              <Status label="API foundation" />
              <Status label="Persistence containers" />
            </div>
          </aside>
        </div>
      </section>
    </main>
  )
}

function Status({ label }: { label: string }) {
  return <div className="flex items-center justify-between border-b border-slate-800 pb-3"><span className="text-slate-400">{label}</span><span className="text-emerald-400">Ready</span></div>
}

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)


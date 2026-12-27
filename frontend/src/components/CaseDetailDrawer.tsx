import { useState } from 'react'
import {
  AlertTriangle,
  Bot,
  CheckCircle,
  PauseCircle,
  PlayCircle,
  Send,
  UserCheck,
  X,
} from 'lucide-react'
import type { NdrDetail } from '../types'
import { api } from '../api/client'

interface Props {
  detail: NdrDetail | null
  onClose: () => void
  onRefresh: (awb: string) => void
}

export function CaseDetailDrawer({ detail, onClose, onRefresh }: Props) {
  const [manualText, setManualText] = useState('')
  const [busy, setBusy] = useState(false)

  if (!detail) return null
  const { shipment, conversation, timeline, write_operations } = detail

  const runAction = async (fn: () => Promise<unknown>) => {
    setBusy(true)
    try {
      await fn()
      onRefresh(shipment.awb)
    } finally {
      setBusy(false)
    }
  }

  const handleSendManual = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!conversation || !manualText.trim()) return
    const text = manualText.trim()
    setManualText('')
    await runAction(() => api.sendHumanMessage(conversation.id, text))
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-xs">
      <div className="flex h-full w-full max-w-4xl flex-col bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <div className="flex items-center gap-3">
              <h2 className="font-mono text-lg font-semibold text-slate-900">{shipment.awb}</h2>
              <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                {shipment.brand}
              </span>
              <span className="rounded-md bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700">
                TMS: {shipment.tms_status}
              </span>
            </div>
            <p className="mt-0.5 text-xs text-slate-500">
              {shipment.reason_code} • {shipment.payment_mode} (₹{shipment.cod_amount}) • {shipment.address_masked}
            </p>
          </div>
          <button onClick={onClose} className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700">
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="grid flex-1 grid-cols-1 overflow-y-auto lg:grid-cols-5">
          {/* Left: Conversation + Human Takeover */}
          <div className="flex flex-col border-b border-slate-200 lg:col-span-3 lg:border-b-0 lg:border-r">
            {conversation ? (
              <>
                {/* Takeover Controls */}
                <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 bg-slate-50 px-4 py-3">
                  {!conversation.human_takeover ? (
                    <button
                      disabled={busy}
                      onClick={() => runAction(() => api.takeover(conversation.id))}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-amber-700"
                    >
                      <UserCheck className="h-3.5 w-3.5" /> Take Over & Pause AI
                    </button>
                  ) : (
                    <button
                      disabled={busy}
                      onClick={() => runAction(() => api.resumeAi(conversation.id))}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
                    >
                      <PlayCircle className="h-3.5 w-3.5" /> Resume AI Control
                    </button>
                  )}

                  <button
                    disabled={busy}
                    onClick={() => runAction(() => api.resolveCase(conversation.id))}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-600 bg-white px-3 py-1.5 text-xs font-medium text-emerald-700 hover:bg-emerald-50"
                  >
                    <CheckCircle className="h-3.5 w-3.5" /> Mark Resolved
                  </button>

                  <button
                    disabled={busy}
                    onClick={() => runAction(() => api.escalateCase(conversation.id))}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-rose-600 bg-white px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50"
                  >
                    <AlertTriangle className="h-3.5 w-3.5" /> Escalate
                  </button>

                  <span className="ml-auto flex items-center gap-1 text-xs font-medium text-slate-600">
                    {conversation.ai_paused ? (
                      <>
                        <PauseCircle className="h-3.5 w-3.5 text-amber-600" /> AI Paused
                      </>
                    ) : (
                      <>
                        <Bot className="h-3.5 w-3.5 text-emerald-600" /> AI Active
                      </>
                    )}
                  </span>
                </div>

                {/* Messages */}
                <div className="flex-1 space-y-3 overflow-y-auto p-4">
                  {conversation.messages.map((m) => (
                    <div
                      key={m.id}
                      className={`flex flex-col ${m.sender === 'customer' ? 'items-start' : 'items-end'}`}
                    >
                      <span className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                        {m.sender === 'customer' ? 'Customer' : m.sender === 'human_agent' ? 'Human Agent' : 'AI Agent'}
                      </span>
                      <div
                        className={`max-w-[85%] rounded-xl px-3.5 py-2 text-sm ${
                          m.sender === 'customer'
                            ? 'bg-slate-100 text-slate-900'
                            : m.sender === 'human_agent'
                            ? 'bg-amber-600 text-white'
                            : 'bg-slate-900 text-white'
                        }`}
                      >
                        {m.text}
                      </div>
                      <span className="mt-1 text-[10px] text-slate-400">
                        {new Date(m.created_at).toLocaleTimeString()}
                      </span>
                    </div>
                  ))}
                </div>

                {/* Manual Agent Reply */}
                <form onSubmit={handleSendManual} className="flex gap-2 border-t border-slate-200 p-3">
                  <input
                    type="text"
                    placeholder="Send manual message as NDR Desk Agent (auto-pauses AI)..."
                    value={manualText}
                    onChange={(e) => setManualText(e.target.value)}
                    disabled={conversation.status === 'opted_out' || busy}
                    className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none disabled:bg-slate-100"
                  />
                  <button
                    type="submit"
                    disabled={conversation.status === 'opted_out' || busy || !manualText.trim()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                  >
                    <Send className="h-4 w-4" /> Send
                  </button>
                </form>
              </>
            ) : (
              <div className="flex flex-1 flex-col items-center justify-center p-8 text-center">
                <p className="text-sm text-slate-500">Conversation has not been initiated yet.</p>
                <button
                  onClick={() => runAction(() => api.startConversation(shipment.awb))}
                  className="mt-3 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
                >
                  Start AI Conversation
                </button>
              </div>
            )}
          </div>

          {/* Right: Structured Outcome, Write-backs, Timeline */}
          <div className="space-y-5 overflow-y-auto bg-slate-50/50 p-4 lg:col-span-2">
            {conversation && (
              <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  AI Extraction & Validation
                </h3>
                <dl className="mt-2 space-y-1.5 text-xs">
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Detected Language</dt>
                    <dd className="font-medium uppercase text-slate-900">{conversation.language}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Extracted Intent</dt>
                    <dd className="font-mono font-medium text-slate-900">{conversation.extracted_intent || '—'}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Validation</dt>
                    <dd className="font-medium text-slate-900">{conversation.validation_status}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">TMS Write-back</dt>
                    <dd className="font-medium text-slate-900">{conversation.tms_write_status}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">AI Cost</dt>
                    <dd className="font-medium text-slate-900">₹{conversation.estimated_cost_inr.toFixed(4)}</dd>
                  </div>
                </dl>
              </div>
            )}

            <div className="rounded-xl border border-slate-200 bg-white p-3.5">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                TMS Write Operations ({write_operations.length})
              </h3>
              {write_operations.length === 0 ? (
                <p className="mt-2 text-xs text-slate-400">No TMS writes executed yet.</p>
              ) : (
                <div className="mt-2 space-y-2">
                  {write_operations.map((w) => (
                    <div key={w.id} className="rounded-lg border border-slate-100 bg-slate-50 p-2 text-xs">
                      <div className="flex items-center justify-between font-medium">
                        <span className="font-mono">{w.operation_type}</span>
                        <span className={w.status === 'succeeded' ? 'text-emerald-700' : 'text-amber-700'}>
                          {w.status} (tries: {w.attempts})
                        </span>
                      </div>
                      <div className="mt-1 truncate font-mono text-[10px] text-slate-400">
                        Key: {w.idempotency_key}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-3.5">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Shipment Timeline
              </h3>
              <div className="mt-3 space-y-3 border-l-2 border-slate-200 pl-3">
                {timeline.map((t) => (
                  <div key={t.id} className="relative text-xs">
                    <span className="absolute -left-[17px] top-1 h-2 w-2 rounded-full bg-slate-400" />
                    <div className="font-semibold text-slate-800">{t.event_type}</div>
                    {t.detail && <div className="text-slate-600">{t.detail}</div>}
                    <div className="text-[10px] text-slate-400">{new Date(t.created_at).toLocaleString()}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

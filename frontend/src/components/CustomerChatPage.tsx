import { useEffect, useRef, useState } from 'react'
import { CheckCheck, CreditCard, Globe, Package, Send, Truck } from 'lucide-react'
import { api } from '../api/client'
import type { ChatMessage } from '../types'

interface Props {
  initialAwb: string
  availableAwbs: string[]
}

export function CustomerChatPage({ initialAwb, availableAwbs }: Props) {
  const [awb, setAwb] = useState(initialAwb || availableAwbs[0] || '')
  const [chatState, setChatState] = useState<any>(null)
  const [input, setInput] = useState('')
  const [typing, setTyping] = useState(false)
  const [error, setError] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  const loadChat = async (targetAwb: string) => {
    if (!targetAwb) return
    setError('')
    try {
      const data = await api.getCustomerChat(targetAwb)
      setChatState(data)
    } catch (e: any) {
      setError(e.message || 'Failed to load chat')
      setChatState(null)
    }
  }

  useEffect(() => {
    if (initialAwb) setAwb(initialAwb)
  }, [initialAwb])

  useEffect(() => {
    if (awb) loadChat(awb)
  }, [awb])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [chatState?.messages?.length, typing])

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || !awb) return
    const text = input.trim()
    setInput('')
    setTyping(true)
    setChatState((prev: any) =>
      prev
        ? {
            ...prev,
            messages: [
              ...prev.messages,
              { id: Date.now(), sender: 'customer', text, created_at: new Date().toISOString() },
            ],
          }
        : prev
    )
    try {
      await api.sendCustomerMessage(awb, text)
      await loadChat(awb)
    } catch (err: any) {
      setError(err.message || 'Failed to send message')
    } finally {
      setTyping(false)
    }
  }

  const shipment = chatState?.shipment

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
      {/* Left: Shipment Context Card */}
      <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div>
          <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500">
            Select Shipment AWB
          </label>
          <div className="mt-2 flex gap-2">
            {availableAwbs.length > 0 ? (
              <select
                value={awb}
                onChange={(e) => setAwb(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm focus:border-slate-500 focus:outline-none"
              >
                <option value="">Choose an AWB...</option>
                {availableAwbs.map((a) => (
                  <option key={a} value={a}>{a}</option>
                ))}
              </select>
            ) : (
              <input
                type="text"
                value={awb}
                onChange={(e) => setAwb(e.target.value.trim())}
                placeholder="Enter AWB (e.g. DLVE...)"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm focus:border-slate-500 focus:outline-none"
              />
            )}
          </div>
        </div>

        {shipment && (
          <div className="space-y-3 border-t border-slate-100 pt-4 text-sm">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-slate-500">
                <Package className="h-4 w-4" /> Brand
              </span>
              <span className="font-semibold text-slate-900">{shipment.brand}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-slate-500">
                <Truck className="h-4 w-4" /> Delivery Status
              </span>
              <span className="rounded-md bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-700">
                {shipment.tms_status}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-slate-500">
                <CreditCard className="h-4 w-4" /> Payment Mode
              </span>
              <span className="font-medium text-slate-900">
                {shipment.payment_mode} (₹{shipment.cod_amount})
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-slate-500">
                <Globe className="h-4 w-4" /> Language
              </span>
              <span className="uppercase font-medium text-slate-900">{chatState.language}</span>
            </div>
            {shipment.payment_link && (
              <div className="rounded-lg bg-emerald-50 p-3 text-xs text-emerald-800">
                <div className="font-semibold">Prepaid Payment Link</div>
                <div className="mt-1 break-all font-mono">{shipment.payment_link}</div>
              </div>
            )}
            {shipment.next_attempt && (
              <div className="rounded-lg bg-indigo-50 p-3 text-xs text-indigo-800">
                <div className="font-semibold">Scheduled Re-attempt</div>
                <div className="mt-1">{shipment.next_attempt.date} • {shipment.next_attempt.slot}</div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Right: WhatsApp-style Chat */}
      <div className="flex h-[620px] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-[#efeae2] shadow-sm lg:col-span-2">
        {/* WhatsApp Header */}
        <div className="flex items-center justify-between bg-[#075e54] px-5 py-3.5 text-white">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-emerald-400/20 font-semibold">
              D
            </div>
            <div>
              <div className="text-sm font-semibold">Dellivery Support</div>
              <div className="text-xs text-emerald-100">
                {typing ? 'typing...' : chatState ? `Status: ${chatState.status}` : 'Select an AWB'}
              </div>
            </div>
          </div>
          {chatState && (
            <span className="rounded-full bg-white/15 px-2.5 py-0.5 text-xs font-medium uppercase">
              {chatState.language}
            </span>
          )}
        </div>

        {/* Messages */}
        <div className="flex-1 space-y-3 overflow-y-auto p-4">
          {error && (
            <div className="rounded-lg bg-rose-100 px-3 py-2 text-xs text-rose-800">{error}</div>
          )}
          {chatState?.messages?.map((m: ChatMessage) => {
            const isCust = m.sender === 'customer'
            return (
              <div key={m.id} className={`flex ${isCust ? 'justify-end' : 'justify-start'}`}>
                <div
                  className={`max-w-[78%] rounded-xl px-3.5 py-2 text-sm shadow-xs ${
                    isCust ? 'bg-[#d9fdd3] text-slate-900' : 'bg-white text-slate-900'
                  }`}
                >
                  {m.sender === 'human_agent' && (
                    <div className="mb-0.5 text-[10px] font-semibold text-amber-700">NDR Desk Agent</div>
                  )}
                  <div className="whitespace-pre-wrap">{m.text}</div>
                  <div className="mt-1 flex items-center justify-end gap-1 text-[10px] text-slate-400">
                    {new Date(m.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    {isCust && <CheckCheck className="h-3 w-3 text-sky-500" />}
                  </div>
                </div>
              </div>
            )
          })}
          {typing && (
            <div className="flex justify-start">
              <div className="rounded-xl bg-white px-4 py-2 text-xs text-slate-500 shadow-xs">
                Dellivery AI is typing...
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Composer */}
        <form onSubmit={handleSend} className="flex items-center gap-2 bg-[#f0f2f5] px-4 py-3">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              chatState?.status === 'opted_out'
                ? 'Customer opted out'
                : 'Type a customer message (English, Hindi, Hinglish, or Tamil)...'
            }
            disabled={!awb || chatState?.status === 'opted_out' || typing}
            className="flex-1 rounded-full border border-slate-300 bg-white px-4 py-2 text-sm focus:outline-none disabled:bg-slate-100"
          />
          <button
            type="submit"
            disabled={!awb || !input.trim() || chatState?.status === 'opted_out' || typing}
            className="flex h-10 w-10 items-center justify-center rounded-full bg-[#00a884] text-white hover:bg-[#008f70] disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </div>
    </div>
  )
}

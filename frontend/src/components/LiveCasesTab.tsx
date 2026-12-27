import { ExternalLink, Filter, MessageSquarePlus, Search } from 'lucide-react'
import type { NdrListItem } from '../types'

interface Props {
  items: NdrListItem[]
  brands: string[]
  total: number
  filters: Record<string, string>
  onFilterChange: (key: string, val: string) => void
  onSelectAwb: (awb: string) => void
  onOpenChat: (awb: string) => void
  onStartConv: (awb: string) => void
}

const STATUS_BADGE: Record<string, string> = {
  not_contacted: 'bg-slate-100 text-slate-700',
  awaiting_customer: 'bg-amber-50 text-amber-700 border border-amber-200',
  active: 'bg-blue-50 text-blue-700 border border-blue-200',
  resolved: 'bg-emerald-50 text-emerald-700 border border-emerald-200',
  rto_confirmed: 'bg-rose-50 text-rose-700 border border-rose-200',
  opted_out: 'bg-zinc-100 text-zinc-700 border border-zinc-300',
  closed_politely: 'bg-purple-50 text-purple-700 border border-purple-200',
  escalated: 'bg-red-50 text-red-700 border border-red-200 font-semibold',
}

export function LiveCasesTab({
  items,
  brands,
  total,
  filters,
  onFilterChange,
  onSelectAwb,
  onOpenChat,
  onStartConv,
}: Props) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Live NDR Cases</h1>
          <p className="text-sm text-slate-500">{total.toLocaleString()} total shipments matching filters</p>
        </div>
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            placeholder="Search AWB or Brand..."
            value={filters.search || ''}
            onChange={(e) => onFilterChange('search', e.target.value)}
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-slate-500 focus:outline-none"
          />
        </div>

        <select
          value={filters.reason_code || ''}
          onChange={(e) => onFilterChange('reason_code', e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none"
        >
          <option value="">All NDR Reasons</option>
          <option value="CUSTOMER_NOT_REACHABLE">CUSTOMER_NOT_REACHABLE</option>
          <option value="ADDRESS_ISSUE">ADDRESS_ISSUE</option>
          <option value="FUTURE_DELIVERY_REQUESTED">FUTURE_DELIVERY_REQUESTED</option>
          <option value="CUSTOMER_REFUSED">CUSTOMER_REFUSED</option>
          <option value="COD_NOT_READY">COD_NOT_READY</option>
        </select>

        <select
          value={filters.brand || ''}
          onChange={(e) => onFilterChange('brand', e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none"
        >
          <option value="">All Brands</option>
          {brands.map((b) => (
            <option key={b} value={b}>{b}</option>
          ))}
        </select>

        <select
          value={filters.language || ''}
          onChange={(e) => onFilterChange('language', e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none"
        >
          <option value="">All Languages</option>
          <option value="en">English (en)</option>
          <option value="hi">Hindi (hi)</option>
          <option value="hinglish">Hinglish</option>
          <option value="ta">Tamil (ta)</option>
        </select>

        <select
          value={filters.status || ''}
          onChange={(e) => onFilterChange('status', e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none"
        >
          <option value="">All Statuses</option>
          <option value="not_contacted">Not Contacted</option>
          <option value="awaiting_customer">Awaiting Customer</option>
          <option value="resolved">Resolved</option>
          <option value="rto_confirmed">RTO Confirmed</option>
          <option value="escalated">Escalated</option>
          <option value="opted_out">Opted Out</option>
          <option value="closed_politely">Closed Politely</option>
        </select>

        <input
          type="date"
          value={filters.date || ''}
          onChange={(e) => onFilterChange('date', e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none"
        />
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3">AWB</th>
                <th className="px-4 py-3">Brand</th>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">NDR Reason</th>
                <th className="px-4 py-3">Language</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Last Activity</th>
                <th className="px-4 py-3">Assigned Agent</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-12 text-center text-slate-500">
                    <Filter className="mx-auto mb-2 h-6 w-6 text-slate-300" />
                    No NDR cases found. Try syncing from TMS or adjusting filters.
                  </td>
                </tr>
              ) : (
                items.map((item) => (
                  <tr
                    key={item.awb}
                    onClick={() => onSelectAwb(item.awb)}
                    className="cursor-pointer transition-colors hover:bg-slate-50"
                  >
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs font-semibold text-slate-900">
                      {item.awb}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-700">{item.brand}</td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <div className="font-medium text-slate-800">{item.customer_name}</div>
                      <div className="text-xs text-slate-400">{item.customer_phone_masked}</div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <span className="rounded-md bg-slate-100 px-2 py-1 font-mono text-xs text-slate-700">
                        {item.reason_code}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 uppercase text-xs font-medium text-slate-600">
                      {item.language}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS_BADGE[item.status] || 'bg-slate-100 text-slate-700'}`}>
                        {item.status.replace('_', ' ')}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500">
                      {item.last_activity ? new Date(item.last_activity).toLocaleString() : '—'}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-700">
                      {item.human_takeover ? (
                        <span className="font-semibold text-amber-700">{item.assigned_agent}</span>
                      ) : (
                        item.assigned_agent
                      )}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                      <div className="inline-flex items-center gap-2">
                        {!item.conversation_id && (
                          <button
                            onClick={() => onStartConv(item.awb)}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                          >
                            <MessageSquarePlus className="h-3.5 w-3.5" /> Start
                          </button>
                        )}
                        <button
                          onClick={() => onOpenChat(item.awb)}
                          className="inline-flex items-center gap-1 rounded-md bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700"
                        >
                          <ExternalLink className="h-3.5 w-3.5" /> Chat
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

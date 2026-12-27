import {
  Activity,
  CheckCircle2,
  Clock,
  IndianRupee,
  MessageSquare,
  PackageCheck,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react'
import type { OverviewMetrics } from '../types'

interface Props {
  data: OverviewMetrics | null
  loading: boolean
  syncing: boolean
  onSync: () => void
  onNavigateCases: () => void
}

export function OverviewTab({ data, loading, syncing, onSync, onNavigateCases }: Props) {
  const cards = data
    ? [
        { label: 'Total NDR Events', value: data.total_ndr_events.toLocaleString(), icon: Activity, tone: 'text-slate-700 bg-slate-100' },
        { label: 'Customers Contacted', value: data.customers_contacted.toLocaleString(), icon: MessageSquare, tone: 'text-blue-700 bg-blue-50' },
        { label: 'In Progress', value: data.conversations_in_progress.toLocaleString(), icon: Clock, tone: 'text-amber-700 bg-amber-50' },
        { label: 'Successfully Resolved', value: data.successfully_resolved.toLocaleString(), icon: CheckCircle2, tone: 'text-emerald-700 bg-emerald-50' },
        { label: 'Rescued Shipments', value: data.rescued_shipments.toLocaleString(), icon: PackageCheck, tone: 'text-emerald-700 bg-emerald-50' },
        { label: 'RTO Confirmed', value: data.rto_confirmed.toLocaleString(), icon: RotateCcw, tone: 'text-rose-700 bg-rose-50' },
        { label: 'Rescue Percentage', value: `${data.rescue_percentage}%`, icon: TrendingUp, tone: 'text-indigo-700 bg-indigo-50' },
        { label: 'Median Time to Resolve', value: `${data.median_time_to_resolve_minutes} min`, icon: Clock, tone: 'text-slate-700 bg-slate-100' },
        { label: 'Est. RTO Cost Avoided', value: `₹${data.estimated_rto_cost_avoided_inr.toLocaleString()}`, icon: IndianRupee, tone: 'text-emerald-700 bg-emerald-50' },
        { label: 'AI Cost / Rescued', value: `₹${data.ai_cost_per_rescued_shipment_inr.toFixed(2)}`, icon: ShieldAlert, tone: 'text-violet-700 bg-violet-50' },
      ]
    : []

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Operations Overview</h1>
          <p className="text-sm text-slate-500">Real-time NDR rescue performance backed by live TMS & database state</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={onSync}
            disabled={syncing}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${syncing ? 'animate-spin' : ''}`} />
            {syncing ? 'Syncing TMS...' : 'Sync NDRs from TMS'}
          </button>
          <button
            onClick={onNavigateCases}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-slate-800"
          >
            View Live Cases
          </button>
        </div>
      </div>

      {loading && !data ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {Array.from({ length: 10 }).map((_, i) => (
            <div key={i} className="h-28 animate-pulse rounded-xl border border-slate-200 bg-white p-4" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {cards.map((c) => {
            const Icon = c.icon
            return (
              <div key={c.label} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium uppercase tracking-wide text-slate-500">{c.label}</span>
                  <span className={`rounded-lg p-1.5 ${c.tone}`}>
                    <Icon className="h-4 w-4" />
                  </span>
                </div>
                <div className="mt-3 text-2xl font-semibold text-slate-900">{c.value}</div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

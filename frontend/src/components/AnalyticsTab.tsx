import type { AnalyticsData } from '../types'

interface Props {
  data: AnalyticsData | null
}

export function AnalyticsTab({ data }: Props) {
  if (!data) {
    return <div className="h-64 animate-pulse rounded-xl border border-slate-200 bg-white" />
  }

  const summaryStats = [
    { label: 'Contact Rate', value: `${data.contact_rate}%` },
    { label: 'Resolution Rate', value: `${data.resolution_rate}%` },
    { label: 'Rescue Percentage', value: `${data.rescue_percentage}%` },
    { label: 'RTO Rate', value: `${data.rto_rate}%` },
    { label: 'Avg Resolution Time', value: `${data.avg_time_to_resolve_minutes} min` },
    { label: 'Median Resolution Time', value: `${data.median_time_to_resolve_minutes} min` },
    { label: 'AI Cost / Rescued', value: `₹${data.ai_cost_per_rescued_shipment_inr.toFixed(2)}` },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Analytics & Performance</h1>
        <p className="text-sm text-slate-500">Aggregated from real conversation, validation, and TMS write-back records</p>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-7">
        {summaryStats.map((s) => (
          <div key={s.label} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="text-xs font-medium text-slate-500">{s.label}</div>
            <div className="mt-2 text-xl font-semibold text-slate-900">{s.value}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Performance by Language */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">Performance by Language</h2>
          <div className="mt-4 space-y-3">
            {data.performance_by_language.length === 0 ? (
              <p className="text-sm text-slate-400">No conversation data yet.</p>
            ) : (
              data.performance_by_language.map((row) => (
                <div key={row.language} className="space-y-1">
                  <div className="flex justify-between text-xs font-medium">
                    <span className="uppercase text-slate-700">{row.language}</span>
                    <span className="text-slate-600">
                      {row.rescued}/{row.total} rescued ({row.rescue_rate}%) • {row.rto} RTO
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-emerald-600 transition-all"
                      style={{ width: `${Math.min(100, row.rescue_rate)}%` }}
                    />
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Performance by NDR Reason */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">Performance by NDR Reason</h2>
          <div className="mt-4 space-y-3">
            {data.performance_by_reason.length === 0 ? (
              <p className="text-sm text-slate-400">No conversation data yet.</p>
            ) : (
              data.performance_by_reason.map((row) => (
                <div key={row.reason_code} className="space-y-1">
                  <div className="flex justify-between text-xs font-medium">
                    <span className="font-mono text-slate-700">{row.reason_code}</span>
                    <span className="text-slate-600">
                      {row.rescued}/{row.total} rescued ({row.rescue_rate}%) • {row.rto} RTO
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-indigo-600 transition-all"
                      style={{ width: `${Math.min(100, row.rescue_rate)}%` }}
                    />
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

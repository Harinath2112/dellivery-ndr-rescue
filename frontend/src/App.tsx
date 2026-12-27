import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, BarChart3, CheckCircle2, LayoutDashboard, ListFilter, LogOut, MessageCircle, Truck, X } from 'lucide-react'
import { api, clearAuthSession, getAuthToken, getAuthUser, UnauthorizedError } from './api/client'
import { AnalyticsTab } from './components/AnalyticsTab'
import { CaseDetailDrawer } from './components/CaseDetailDrawer'
import { CustomerChatPage } from './components/CustomerChatPage'
import { LiveCasesTab } from './components/LiveCasesTab'
import { LoginPage } from './components/LoginPage'
import { OverviewTab } from './components/OverviewTab'
import type { AnalyticsData, NdrDetail, NdrListItem, OverviewMetrics } from './types'

type Tab = 'overview' | 'cases' | 'analytics' | 'chat'

export default function App() {
  const [authedUser, setAuthedUser] = useState<string | null>(() => (getAuthToken() ? getAuthUser() || 'Operator' : null))
  const [publicChatMode, setPublicChatMode] = useState(false)
  const [tab, setTab] = useState<Tab>('overview')
  const [overview, setOverview] = useState<OverviewMetrics | null>(null)
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null)
  const [cases, setCases] = useState<NdrListItem[]>([])
  const [brands, setBrands] = useState<string[]>([])
  const [totalCases, setTotalCases] = useState(0)
  const [filters, setFilters] = useState<Record<string, string>>({})
  const [selectedDetail, setSelectedDetail] = useState<NdrDetail | null>(null)
  const [chatAwb, setChatAwb] = useState('')
  const [loading, setLoading] = useState(true)
  const [syncing, setSyncing] = useState(false)
  const [banner, setBanner] = useState<{ type: 'error' | 'success'; text: string } | null>(null)

  const refreshAll = useCallback(async () => {
    if (!authedUser) return
    setLoading(true)
    try {
      const [ov, an, ndrRes] = await Promise.all([
        api.getOverview(),
        api.getAnalytics(),
        api.listNdrs(filters),
      ])
      setOverview(ov)
      setAnalytics(an)
      setCases(ndrRes.items)
      setBrands(ndrRes.brands)
      setTotalCases(ndrRes.total)
    } catch (e: any) {
      if (e instanceof UnauthorizedError) {
        setAuthedUser(null)
      } else {
        setBanner({ type: 'error', text: e.message || 'Failed to load dashboard data' })
      }
    } finally {
      setLoading(false)
    }
  }, [filters, authedUser])

  useEffect(() => {
    refreshAll()
  }, [refreshAll])

  const handleSync = async () => {
    setSyncing(true)
    setBanner(null)
    try {
      const res = await api.syncNdrs(1)
      setBanner({ type: 'success', text: `Synced ${res.fetched} NDRs from TMS (${res.created} new).` })
      await refreshAll()
    } catch (e: any) {
      setBanner({ type: 'error', text: e.message || 'TMS sync failed' })
    } finally {
      setSyncing(false)
    }
  }

  const handleSelectAwb = async (awb: string) => {
    try {
      const detail = await api.getNdrDetail(awb)
      setSelectedDetail(detail)
    } catch (e: any) {
      setBanner({ type: 'error', text: e.message || 'Failed to load shipment details' })
    }
  }

  const handleStartConv = async (awb: string) => {
    try {
      await api.startConversation(awb)
      setBanner({ type: 'success', text: `Conversation started for ${awb}.` })
      await refreshAll()
      await handleSelectAwb(awb)
    } catch (e: any) {
      setBanner({ type: 'error', text: e.message || 'Could not start conversation' })
    }
  }

  const handleLogout = () => {
    clearAuthSession()
    setAuthedUser(null)
    setSelectedDetail(null)
  }

  if (!authedUser && publicChatMode) {
    return (
      <div className="min-h-screen bg-slate-50">
        <header className="border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
          <div className="mx-auto flex max-w-7xl items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 text-white">
                <MessageCircle className="h-4 w-4" />
              </div>
              <span className="text-sm font-bold text-slate-900">Dellivery Customer Chat</span>
            </div>
            <button
              onClick={() => setPublicChatMode(false)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Operator Sign In
            </button>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
          <CustomerChatPage initialAwb={chatAwb} availableAwbs={[]} />
        </main>
      </div>
    )
  }

  if (!authedUser) {
    return (
      <LoginPage
        onSuccess={(username) => {
          setAuthedUser(username)
          setPublicChatMode(false)
        }}
        onOpenPublicChat={() => setPublicChatMode(true)}
      />
    )
  }

  const navItems: { id: Tab; label: string; icon: typeof LayoutDashboard }[] = [
    { id: 'overview', label: 'Overview', icon: LayoutDashboard },
    { id: 'cases', label: 'Live NDR Cases', icon: ListFilter },
    { id: 'analytics', label: 'Analytics', icon: BarChart3 },
    { id: 'chat', label: 'Customer Chat', icon: MessageCircle },
  ]

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white">
              <Truck className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-slate-900">Dellivery NDR Rescue</div>
              <div className="text-[11px] text-slate-500">AI Operations & Multilingual Desk</div>
            </div>
          </div>

          <nav className="flex items-center gap-1">
            {navItems.map((n) => {
              const Icon = n.icon
              const active = tab === n.id
              return (
                <button
                  key={n.id}
                  onClick={() => setTab(n.id)}
                  aria-label={n.label}
                  title={n.label}
                  className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                    active ? 'bg-slate-900 text-white' : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  <span className="hidden sm:inline">{n.label}</span>
                </button>
              )
            })}
            <button
              onClick={handleLogout}
              title={`Sign out (${authedUser})`}
              className="ml-2 inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-100"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden md:inline">Sign Out</span>
            </button>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {banner && (
          <div
            className={`mb-4 flex items-center justify-between rounded-xl border px-4 py-3 text-sm ${
              banner.type === 'error'
                ? 'border-rose-200 bg-rose-50 text-rose-800'
                : 'border-emerald-200 bg-emerald-50 text-emerald-800'
            }`}
          >
            <div className="flex items-center gap-2">
              {banner.type === 'error' ? <AlertCircle className="h-4 w-4" /> : <CheckCircle2 className="h-4 w-4" />}
              <span>{banner.text}</span>
            </div>
            <button onClick={() => setBanner(null)} className="rounded p-1 hover:bg-black/5">
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {tab === 'overview' && (
          <OverviewTab
            data={overview}
            loading={loading}
            syncing={syncing}
            onSync={handleSync}
            onNavigateCases={() => setTab('cases')}
          />
        )}

        {tab === 'cases' && (
          <LiveCasesTab
            items={cases}
            brands={brands}
            total={totalCases}
            filters={filters}
            onFilterChange={(k, v) => setFilters((prev) => ({ ...prev, [k]: v }))}
            onSelectAwb={handleSelectAwb}
            onOpenChat={(awb) => {
              setChatAwb(awb)
              setTab('chat')
            }}
            onStartConv={handleStartConv}
          />
        )}

        {tab === 'analytics' && <AnalyticsTab data={analytics} />}

        {tab === 'chat' && (
          <CustomerChatPage
            initialAwb={chatAwb}
            availableAwbs={cases.map((c) => c.awb)}
          />
        )}
      </main>

      <CaseDetailDrawer
        detail={selectedDetail}
        onClose={() => setSelectedDetail(null)}
        onRefresh={async (awb) => {
          await handleSelectAwb(awb)
          await refreshAll()
        }}
      />
    </div>
  )
}

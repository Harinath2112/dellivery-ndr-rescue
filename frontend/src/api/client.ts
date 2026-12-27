import type { AnalyticsData, NdrDetail, NdrListItem, OverviewMetrics } from '../types'

const TOKEN_KEY = 'dellivery_ops_token'
const USER_KEY = 'dellivery_ops_user'

export function getAuthToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function getAuthUser(): string | null {
  return localStorage.getItem(USER_KEY)
}

export function setAuthSession(token: string, username: string) {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(USER_KEY, username)
}

export function clearAuthSession() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

export class UnauthorizedError extends Error {
  constructor(message = 'Session expired. Please sign in again.') {
    super(message)
    this.name = 'UnauthorizedError'
  }
}

async function req<T>(url: string, options?: RequestInit): Promise<T> {
  const token = getAuthToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options?.headers as Record<string, string>) || {}),
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  const res = await fetch(url, { ...options, headers })
  if (res.status === 401) {
    clearAuthSession()
    throw new UnauthorizedError()
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || `HTTP ${res.status}`)
  }
  return res.json()
}

export const api = {
  login: async (username: string, password: string) => {
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Invalid credentials' }))
      throw new Error(err.detail || 'Invalid credentials')
    }
    const data = (await res.json()) as { access_token: string; username: string }
    setAuthSession(data.access_token, data.username)
    return data
  },
  getOverview: () => req<OverviewMetrics>('/api/dashboard/overview'),
  getAnalytics: () => req<AnalyticsData>('/api/dashboard/analytics'),
  listNdrs: (params: Record<string, string>) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v))
    return req<{ total: number; items: NdrListItem[]; brands: string[] }>(`/api/ndr?${qs}`)
  },
  syncNdrs: (maxPages = 1) =>
    req<{ fetched: number; created: number; pages_polled: number }>(`/api/ndr/sync?max_pages=${maxPages}`, {
      method: 'POST',
    }),
  getNdrDetail: (awb: string) => req<NdrDetail>(`/api/ndr/${awb}`),
  startConversation: (awb: string) =>
    req<{ conversation_id: string; opening_message: string; language: string }>(`/api/conversations/start/${awb}`, {
      method: 'POST',
    }),
  takeover: (convId: string, agentName = 'NDR Desk Agent') =>
    req(`/api/conversations/${convId}/takeover`, {
      method: 'POST',
      body: JSON.stringify({ agent_name: agentName, pause_ai: true }),
    }),
  resumeAi: (convId: string) => req(`/api/conversations/${convId}/resume-ai`, { method: 'POST' }),
  sendHumanMessage: (convId: string, text: string, agentName = 'NDR Desk Agent') =>
    req(`/api/conversations/${convId}/human-message`, {
      method: 'POST',
      body: JSON.stringify({ text, agent_name: agentName }),
    }),
  resolveCase: (convId: string, note?: string) =>
    req(`/api/conversations/${convId}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ status: 'resolved', note }),
    }),
  escalateCase: (convId: string, note?: string) =>
    req(`/api/conversations/${convId}/escalate`, {
      method: 'POST',
      body: JSON.stringify({ status: 'escalated', note }),
    }),
  getCustomerChat: (awb: string) => req<any>(`/api/chat/${awb}`),
  sendCustomerMessage: (awb: string, text: string) =>
    req<any>(`/api/chat/${awb}/messages`, {
      method: 'POST',
      body: JSON.stringify({ text }),
    }),
}

import { useState } from 'react'
import { Lock, Truck } from 'lucide-react'
import { api } from '../api/client'

interface Props {
  onSuccess: (username: string) => void
  onOpenPublicChat: () => void
}

export function LoginPage({ onSuccess, onOpenPublicChat }: Props) {
  const [username, setUsername] = useState('ops@dellivery.in')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const res = await api.login(username, password)
      onSuccess(res.username)
    } catch (err: any) {
      setError(err.message || 'Sign in failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-md space-y-6 rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-900 text-white">
            <Truck className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-slate-900">Dellivery NDR Rescue</h1>
            <p className="text-xs text-slate-500">Operations Desk Sign In</p>
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600">
              Operator Email
            </label>
            <input
              type="email"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:border-slate-500 focus:outline-none"
              placeholder="ops@dellivery.in"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600">
              Password
            </label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:border-slate-500 focus:outline-none"
              placeholder="Enter operator password"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            <Lock className="h-4 w-4" />
            {loading ? 'Signing in...' : 'Sign In to Operations Desk'}
          </button>
        </form>

        <div className="border-t border-slate-100 pt-4 text-center">
          <button
            type="button"
            onClick={onOpenPublicChat}
            className="text-xs font-medium text-emerald-700 hover:underline"
          >
            Open Customer WhatsApp Chat Preview →
          </button>
        </div>
      </div>
    </div>
  )
}

'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'
import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { API_BASE, apiGet } from '@/lib/api'
import { useActiveLocation } from '@/lib/active-location'
import { subscribeDashboardRefresh } from '@/lib/dashboard-events'
import { formatISTDate, addDaysToISTDate, formatISTDateTime } from '@/lib/timezone'

export function ForecastingPanel() {
  const [view, setView] = useState<'historical' | 'future'>('historical')
  const searchParams = useSearchParams()

  const { activeLocation } = useActiveLocation()
  const [forecastRows, setForecastRows] = useState<any[]>([])
  const [salesRows, setSalesRows] = useState<any[]>([])
  const [perfRows, setPerfRows] = useState<any[]>([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    const saved = localStorage.getItem('forecastPanelView')
    if (saved === 'historical' || saved === 'future') {
      setView(saved)
      return
    }

    const tab = (searchParams.get('tab') || 'overview').toLowerCase()
    if (tab === 'forecasts') {
      setView('future')
    }
  }, [searchParams])

  useEffect(() => {
    localStorage.setItem('forecastPanelView', view)
  }, [view])

  useEffect(() => {
    const dateOnly = (value: unknown): string => {
      const raw = String(value ?? '').trim()
      return raw ? raw.slice(0, 10) : ''
    }

    const load = async () => {
      if (!activeLocation.backendLocationId) return
      setLoading(true)
      try {
        const today = formatISTDate()
        const start = addDaysToISTDate(today, -3650)
        const end = addDaysToISTDate(today, 5)
        let [f, s, p] = await Promise.all([
          apiGet<any[]>(
            `/api/forecasts/location/${activeLocation.backendLocationId}?start_date=${start}&end_date=${end}`
          ),
          apiGet<any[]>(
            `/api/sales/location/${activeLocation.backendLocationId}?start_date=${start}&end_date=${today}`
          ),
          apiGet<any[]>(`/api/forecasts/models/performance/${activeLocation.backendLocationId}`)
        ])

        const forecastRows = Array.isArray(f) ? f : []
        const futureDates = new Set(
          forecastRows
            .map((row) => dateOnly(row?.forecast_date))
            .filter((d) => d && d >= today)
        )

        const expectedDates = Array.from({ length: 5 }, (_, i) => addDaysToISTDate(today, i))
        const missingDates = expectedDates.filter((d) => !futureDates.has(d))

        if (missingDates.length > 0) {
          await Promise.all(
            missingDates.map(async (d) => {
              const res = await fetch(
                `${API_BASE}/api/predictions/generate-daily-forecasts/${activeLocation.backendLocationId}?forecast_date=${encodeURIComponent(d)}`,
                { method: 'POST' }
              )
              if (!res.ok) {
                const text = await res.text().catch(() => '')
                throw new Error(text || `Failed to generate forecasts for ${d}`)
              }
            })
          )

          f = await apiGet<any[]>(
            `/api/forecasts/location/${activeLocation.backendLocationId}?start_date=${start}&end_date=${end}`
          )
        }

        setForecastRows(Array.isArray(f) ? f : [])
        setSalesRows(Array.isArray(s) ? s : [])
        setPerfRows(Array.isArray(p) ? p : [])
      } finally {
        setLoading(false)
      }
    }

    load().catch(() => {})
    const unsubscribe = subscribeDashboardRefresh(() => {
      load().catch(() => {})
    })
    return unsubscribe
  }, [activeLocation.backendLocationId])

  const bestModel = useMemo(() => {
    if (!perfRows.length) return null
    const sorted = [...perfRows].sort((a, b) => Number(b.validation_score ?? 0) - Number(a.validation_score ?? 0))
    return String(sorted[0]?.model_name ?? '').toUpperCase() || null
  }, [perfRows])

  const approxErrorRate = useMemo(() => {
    if (!perfRows.length) return null
    const sorted = [...perfRows].sort((a, b) => Number(b.validation_score ?? 0) - Number(a.validation_score ?? 0))
    const mape = Number(sorted[0]?.mape ?? NaN)
    if (!Number.isFinite(mape)) return null
    return `${mape.toFixed(1)}%`
  }, [perfRows])

  const chartData = useMemo(() => {
    const dateOnly = (value: unknown): string => {
      const raw = String(value ?? '').trim()
      return raw ? raw.slice(0, 10) : ''
    }

    const todayStr = formatISTDate()

    if (view === 'historical') {
      const salesByDate = new Map<string, number>()
      for (const row of salesRows) {
        const key = dateOnly(row?.date)
        if (!key) continue
        salesByDate.set(key, (salesByDate.get(key) ?? 0) + Number(row?.quantity_sold ?? 0))
      }

      const forecastByDate = new Map<string, number>()
      for (const row of forecastRows) {
        const key = dateOnly(row?.forecast_date)
        if (!key) continue
        forecastByDate.set(key, (forecastByDate.get(key) ?? 0) + Number(row?.predicted_quantity ?? 0))
      }

      const dates = Array.from(salesByDate.keys())
        .filter((d) => d <= todayStr)
        .sort((a, b) => a.localeCompare(b))
        .slice(-30)

      return dates.map((d) => ({
        date: d.slice(5),
        actual: Number(salesByDate.get(d) ?? 0),
        predicted: forecastByDate.has(d) ? Number(forecastByDate.get(d)) : null
      }))
    }

    const forecastByDate = new Map<string, number>()
    for (const row of forecastRows) {
      const key = dateOnly(row?.forecast_date)
      if (!key || key < todayStr) continue
      forecastByDate.set(key, (forecastByDate.get(key) ?? 0) + Number(row?.predicted_quantity ?? 0))
    }

    return Array.from(forecastByDate.entries())
      .sort((a, b) => a[0].localeCompare(b[0]))
      .slice(0, 5)
      .map(([d, predicted]) => ({
        date: d.slice(5),
        predicted: Number(predicted)
      }))
  }, [forecastRows, salesRows, view])

  const lastRun = useMemo(() => {
    if (!perfRows.length) return null
    const sorted = [...perfRows].sort((a, b) => String(b.training_timestamp ?? '').localeCompare(String(a.training_timestamp ?? '')))
    const ts = sorted[0]?.training_timestamp
    if (!ts) return null
    return formatISTDateTime(ts)
  }, [perfRows])

  return (
    <Card className="bg-slate-800/50 border-slate-700">
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle className="text-white">Demand Forecasts</CardTitle>
          <div className="inline-flex rounded-lg border border-slate-600 bg-slate-800 p-1">
            <Button 
              size="sm" 
              variant="ghost"
              onClick={() => setView('historical')}
              aria-pressed={view === 'historical'}
              className={`h-8 px-3 rounded-md transition-colors ${
                view === 'historical'
                  ? 'bg-emerald-500 text-white hover:bg-emerald-500'
                  : 'text-slate-300 hover:bg-slate-700 hover:text-white'
              }`}
            >
              Historical
            </Button>
            <Button 
              size="sm"
              variant="ghost"
              onClick={() => setView('future')}
              aria-pressed={view === 'future'}
              className={`h-8 px-3 rounded-md transition-colors ${
                view === 'future'
                  ? 'bg-emerald-500 text-white hover:bg-emerald-500'
                  : 'text-slate-300 hover:bg-slate-700 hover:text-white'
              }`}
            >
              Future
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-6">
        <div>
          <h4 className="text-sm font-semibold text-slate-200 mb-4">
            {view === 'historical' ? 'Past 30 Days Trend' : '5-Day Forecast'}
          </h4>
          {loading && <div className="text-xs text-slate-400">Loading...</div>}
          {!loading && chartData.length === 0 && (
            <div className="text-xs text-slate-400">No forecast data yet. Upload CSV and generate forecasts.</div>
          )}
          <ResponsiveContainer width="100%" height={250}>
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis dataKey="date" stroke="#9CA3AF" />
              <YAxis stroke="#9CA3AF" />
              <Tooltip 
                contentStyle={{ backgroundColor: '#1e293b', border: '1px solid #475569', borderRadius: '8px' }}
                labelStyle={{ color: '#e2e8f0' }}
              />
              {view === 'historical' && (
                <>
                  <Line type="monotone" dataKey="predicted" stroke="#10b981" strokeWidth={2} name="Forecast" connectNulls />
                  <Line type="monotone" dataKey="actual" stroke="#3b82f6" strokeWidth={2} name="Actual" connectNulls />
                </>
              )}
              {view === 'future' && (
                <Line type="monotone" dataKey="predicted" stroke="#10b981" strokeWidth={2} name="Forecast" dot={{ fill: '#10b981' }} />
              )}
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="grid grid-cols-3 gap-3 p-4 rounded-lg bg-slate-700/30">
          <div>
            <p className="text-xs text-slate-400">Error Rate</p>
            <p className="text-lg font-semibold text-white">{approxErrorRate ?? '--'}</p>
          </div>
          <div>
            <p className="text-xs text-slate-400">Best Model</p>
            <p className="text-lg font-semibold text-emerald-400">{bestModel ?? '--'}</p>
          </div>
          <div>
            <p className="text-xs text-slate-400">Last Run</p>
            <p className="text-lg font-semibold text-white">{lastRun ?? '--'}</p>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

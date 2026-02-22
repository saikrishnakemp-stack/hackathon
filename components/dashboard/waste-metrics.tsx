'use client'

import { Card, CardContent } from '@/components/ui/card'
import { TrendingDown, DollarSign, Leaf, Target } from 'lucide-react'
import { useState, useEffect } from 'react'
import { apiGet } from '@/lib/api'
import { useActiveLocation } from '@/lib/active-location'
import { subscribeDashboardRefresh } from '@/lib/dashboard-events'

export function WasteMetrics() {
  const [metrics, setMetrics] = useState([
    { label: 'Waste Reduced', value: '--', icon: TrendingDown, color: 'text-emerald-400' },
    { label: 'Cost Saved', value: '--', icon: DollarSign, color: 'text-blue-400' },
    { label: 'CO2 Prevented', value: '--', icon: Leaf, color: 'text-green-400' },
    { label: 'Accuracy', value: '--', icon: Target, color: 'text-purple-400' }
  ])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const { activeLocation } = useActiveLocation()

  const toNullableNumber = (value: unknown): number | null => {
    if (value === null || value === undefined || value === '') return null
    const n = Number(value)
    return Number.isFinite(n) ? n : null
  }

  useEffect(() => {
    const load = async () => {
      const locationId = activeLocation.backendLocationId
      if (!locationId) return

      setLoading(true)
      setError(null)

      const [report, perf] = await Promise.all([
        apiGet<any>(`/api/predictions/waste-reduction-report/${locationId}`),
        apiGet<any[]>(`/api/forecasts/models/performance/${locationId}`)
      ])
      const totalWaste = toNullableNumber(
        report?.total_waste_reduction_potential
        ?? report?.report?.summary?.waste_reduced_kg
        ?? report?.report?.total_waste_reduced_kg
      ) ?? 0
      const costSaved = toNullableNumber(
        report?.total_cost_savings_potential
        ?? report?.report?.summary?.cost_saved
        ?? report?.report?.total_cost_saved
      )
      const co2 = toNullableNumber(
        report?.co2_prevented_kg
        ?? report?.report?.summary?.co2_prevented_kg
        ?? report?.report?.total_co2_prevented_kg
      )
      const reportAccuracy = Number(
        report?.accuracy
        ?? report?.report?.summary?.accuracy_pct
        ?? report?.report?.accuracy
        ?? 0
      )
      const bestByValidation = Array.isArray(perf) && perf.length > 0
        ? [...perf].sort((a, b) => Number(b?.validation_score ?? 0) - Number(a?.validation_score ?? 0))[0]
        : null
      const mape = Number(bestByValidation?.mape ?? NaN)
      const mapeAccuracy = Number.isFinite(mape) ? Math.max(0, Math.min(100, 100 - mape)) : 0
      const acc = reportAccuracy > 0 ? reportAccuracy : mapeAccuracy

      setMetrics([
        { label: 'Waste Reduced', value: `${totalWaste.toFixed(1)} units`, icon: TrendingDown, color: 'text-emerald-400' },
        { label: 'Cost Saved', value: costSaved === null ? '--' : `$${costSaved.toFixed(2)}`, icon: DollarSign, color: 'text-blue-400' },
        { label: 'CO2 Prevented', value: Number.isFinite(co2) ? `${co2.toFixed(1)} est` : '--', icon: Leaf, color: 'text-green-400' },
        { label: 'Accuracy', value: Number.isFinite(acc) && acc > 0 ? `${acc.toFixed(1)}%` : '--', icon: Target, color: 'text-purple-400' }
      ])
    }

    load()
      .catch(() => setError('Unable to load metrics'))
      .finally(() => setLoading(false))

    const unsubscribe = subscribeDashboardRefresh(() => {
      load()
        .catch(() => setError('Unable to load metrics'))
        .finally(() => setLoading(false))
    })

    return unsubscribe
  }, [activeLocation.backendLocationId])

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {metrics.map((metric, i) => {
        const Icon = metric.icon
        return (
          <Card key={i} className="bg-slate-800/50 border-slate-700">
            <CardContent className="pt-6">
              <div className="space-y-3">
                <div className="p-2 rounded-lg bg-slate-700/50 w-fit">
                  <Icon className={`w-5 h-5 ${metric.color}`} />
                </div>
                <div>
                  <p className="text-sm text-slate-400">{metric.label}</p>
                  <p className="text-2xl font-bold text-white mt-1">{loading ? '...' : metric.value}</p>
                </div>
              </div>
            </CardContent>
          </Card>
        )
      })}
      {error && <div className="text-xs text-red-400 lg:col-span-4">{error}</div>}
    </div>
  )
}

'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { TrendingDown } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { apiGet } from '@/lib/api'
import { useActiveLocation } from '@/lib/active-location'
import { subscribeDashboardRefresh } from '@/lib/dashboard-events'
import { formatISTDate } from '@/lib/timezone'

export function RecentForecasts() {
  const { activeLocation } = useActiveLocation()
  const [rows, setRows] = useState<any[]>([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    const load = async () => {
      if (!activeLocation.backendLocationId) return
      setLoading(true)
      try {
        const today = formatISTDate()
        const data = await apiGet<any[]>(
          `/api/forecasts/location/${activeLocation.backendLocationId}?start_date=${today}&end_date=${today}`
        )
        setRows(Array.isArray(data) ? data : [])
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

  const forecasts = useMemo(() => {
    return rows.slice(0, 20).map((r) => {
      const waste = Number(r.waste_kg ?? r.estimated_waste_if_overprepared ?? 0)
      const predicted = Number(r.predicted_quantity ?? r.predicted_demand ?? 0)
      const stockRaw = r.recommended_stock ?? r.recommended_inventory
      const stock = stockRaw == null ? null : Number(stockRaw)
      const costRaw = r.cost_savings ?? r.estimated_cost_savings ?? r.cost_savings_potential
      const costSavings = costRaw == null ? null : Number(costRaw)
      const lower = Number(r.confidence_interval_lower ?? predicted)
      const upper = Number(r.confidence_interval_upper ?? predicted)
      const spreadPct = predicted > 0 ? ((upper - lower) / predicted) * 100 : 100
      const confidence = spreadPct <= 20 ? 'High' : spreadPct <= 40 ? 'Medium' : 'Low'
      return {
        item: String(r.menu_item_name ?? `Item ${r.menu_item_id}`),
        predicted,
        waste,
        stock,
        costSavings,
        confidence
      }
    })
  }, [rows])

  const totalWaste = forecasts.reduce((sum, f) => sum + (Number.isFinite(f.waste) ? f.waste : 0), 0)
  const totalCostSavings = forecasts.reduce((sum, f) => sum + (Number.isFinite(f.costSavings as number) ? Number(f.costSavings) : 0), 0)
  const hasLiveCostSavings = forecasts.some((f) => Number.isFinite(f.costSavings as number))

  return (
    <Card className="bg-slate-800/50 border-slate-700">
      <CardHeader>
        <CardTitle className="text-white">Today's Forecasts</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-700">
                <th className="text-left py-2 px-3 text-slate-300 font-medium">Item</th>
                <th className="text-center py-2 px-3 text-slate-300 font-medium">Qty</th>
                <th className="text-center py-2 px-3 text-slate-300 font-medium">Stock</th>
                <th className="text-center py-2 px-3 text-slate-300 font-medium">Save (units)</th>
                <th className="text-center py-2 px-3 text-slate-300 font-medium">Confidence</th>
              </tr>
            </thead>
            <tbody>
              {loading && (
                <tr>
                  <td className="py-3 px-3 text-slate-400" colSpan={5}>
                    Loading...
                  </td>
                </tr>
              )}
              {!loading && forecasts.length === 0 && (
                <tr>
                  <td className="py-3 px-3 text-slate-400" colSpan={5}>
                    No forecasts yet. Upload CSV and generate daily forecasts.
                  </td>
                </tr>
              )}
              {forecasts.map((f, i) => (
                <tr key={i} className="border-b border-slate-700/50 hover:bg-slate-700/20">
                  <td className="py-2 px-3 text-white font-medium">{f.item}</td>
                  <td className="py-2 px-3 text-center text-slate-300">{Number(f.predicted).toFixed(0)}</td>
                  <td className="py-2 px-3 text-center text-emerald-400 font-medium">{f.stock == null ? '--' : Number(f.stock).toFixed(0)}</td>
                  <td className="py-2 px-3 text-center text-emerald-400">{Number(f.waste).toFixed(1)}</td>
                  <td className="py-2 px-3 text-center">
                    <span className={`text-xs px-2 py-1 rounded ${
                      f.confidence === 'High' ? 'bg-emerald-500/20 text-emerald-300' :
                      f.confidence === 'Medium' ? 'bg-yellow-500/20 text-yellow-300' :
                      'bg-red-500/20 text-red-300'
                    }`}>
                      {f.confidence}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="p-4 rounded-lg bg-emerald-500/5 border border-emerald-500/20">
          <div className="flex items-center gap-3">
            <TrendingDown className="w-5 h-5 text-emerald-400" />
            <div>
              <p className="text-sm font-semibold text-white">Waste Reduction Potential</p>
              <p className="text-2xl font-bold text-emerald-400">{totalWaste.toFixed(1)} units</p>
              <p className="text-xs text-slate-400 mt-1">
                {hasLiveCostSavings ? `$${totalCostSavings.toFixed(2)} in cost savings` : 'Cost savings unavailable'}
              </p>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

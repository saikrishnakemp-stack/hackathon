'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { CheckCircle } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { apiGet } from '@/lib/api'
import { useActiveLocation } from '@/lib/active-location'
import { subscribeDashboardRefresh } from '@/lib/dashboard-events'

export function ModelComparison() {
  const { activeLocation } = useActiveLocation()
  const [rows, setRows] = useState<any[]>([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    const load = async () => {
      if (!activeLocation.backendLocationId) return
      setLoading(true)
      try {
        const data = await apiGet<any[]>(`/api/forecasts/models/performance/${activeLocation.backendLocationId}`)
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

  const models = useMemo(() => {
    if (!rows.length) return [] as { name: string; score: number; mae: number; mape: number; status: 'best' | 'good' | 'fair' }[]

    const byModel = new Map<string, any>()
    for (const r of rows) {
      const key = String(r.model_name || r.model || '').toLowerCase()
      if (!key) continue
      const existing = byModel.get(key)
      if (!existing || Number(r.validation_score ?? 0) > Number(existing.validation_score ?? 0)) {
        byModel.set(key, r)
      }
    }
    const list = Array.from(byModel.values())
    list.sort((a, b) => Number(b.validation_score ?? 0) - Number(a.validation_score ?? 0))
    return list.slice(0, 5).map((r, idx) => {
      const mape = Number(r.mape ?? 0)
      const score = Math.max(0, Math.min(100, Number(r.validation_score ?? 0) * 100))
      return {
        name: String(r.model_name || 'model').toUpperCase(),
        score: Number(score.toFixed(1)),
        mae: Number(Number(r.mae ?? 0).toFixed(2)),
        mape: Number(mape.toFixed(1)),
        status: idx === 0 ? 'best' : score >= 50 ? 'good' : 'fair'
      }
    })
  }, [rows])

  return (
    <Card className="bg-slate-800/50 border-slate-700">
      <CardHeader>
        <CardTitle className="text-white text-base">Model Performance</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {loading && <div className="text-xs text-slate-400">Loading...</div>}
        {!loading && models.length === 0 && (
          <div className="text-xs text-slate-400">No model performance yet. Upload CSV and train.</div>
        )}
        {models.map((model, i) => (
          <div key={i} className="p-3 rounded-lg bg-slate-700/30 space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                {model.status === 'best' && <CheckCircle className="w-4 h-4 text-emerald-400" />}
                <span className="font-medium text-white text-sm">{model.name}</span>
              </div>
              <span className={`text-sm font-bold ${
                model.score >= 50 ? 'text-emerald-400' :
                model.score >= 25 ? 'text-yellow-400' : 'text-red-400'
              }`}>
                {model.score}%
              </span>
            </div>
            <div className="h-1.5 bg-slate-600 rounded-full overflow-hidden">
              <div 
                className={`h-full ${
                  model.score >= 50 ? 'bg-emerald-500' :
                  model.score >= 25 ? 'bg-yellow-500' : 'bg-red-500'
                }`}
                style={{ width: `${model.score}%` }}
              />
            </div>
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>MAE {model.mae}</span>
              <span>MAPE {model.mape}%</span>
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  )
}

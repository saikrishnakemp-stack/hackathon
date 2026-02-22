'use client'

import { useMemo } from 'react'
import { useSearchParams } from 'next/navigation'
import { LocationMapPicker } from '@/components/dashboard/location-map-picker'
import { CSVUploader } from '@/components/dashboard/csv-uploader'
import { WeatherWidget } from '@/components/dashboard/weather-widget'
import { WasteMetrics } from '@/components/dashboard/waste-metrics'
import { ForecastingPanel } from '@/components/dashboard/forecasting-panel'
import { RecentForecasts } from '@/components/dashboard/recent-forecasts'
import { ModelComparison } from '@/components/dashboard/model-comparison'

export function DashboardContent() {
  const searchParams = useSearchParams()
  const tab = (searchParams.get('tab') || 'overview').toLowerCase()

  const activeTab = useMemo(() => {
    if (tab === 'forecasts' || tab === 'analytics' || tab === 'models') return tab
    return 'overview'
  }, [tab])

  if (activeTab === 'forecasts') {
    return (
      <div className="container mx-auto px-4 py-8 space-y-6">
        <div>
          <h2 className="text-2xl font-bold text-white">Forecasts</h2>
          <p className="text-sm text-slate-400">Demand projections and near-term forecast details.</p>
        </div>
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          <div className="xl:col-span-2">
            <ForecastingPanel />
          </div>
          <RecentForecasts />
        </div>
      </div>
    )
  }

  if (activeTab === 'analytics') {
    return (
      <div className="container mx-auto px-4 py-8 space-y-6">
        <div>
          <h2 className="text-2xl font-bold text-white">Analytics</h2>
          <p className="text-sm text-slate-400">Waste reduction, savings, and daily operational insights.</p>
        </div>
        <WasteMetrics />
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <RecentForecasts />
          <WeatherWidget />
        </div>
      </div>
    )
  }

  if (activeTab === 'models') {
    return (
      <div className="container mx-auto px-4 py-8 space-y-6">
        <div>
          <h2 className="text-2xl font-bold text-white">Models</h2>
          <p className="text-sm text-slate-400">Model quality and selection performance.</p>
        </div>
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          <div className="xl:col-span-2">
            <ModelComparison />
          </div>
          <ForecastingPanel />
        </div>
      </div>
    )
  }

  return (
    <div className="container mx-auto px-4 py-8 space-y-8">
      <LocationMapPicker />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <CSVUploader />
        <WeatherWidget />
      </div>

      <WasteMetrics />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <ForecastingPanel />
        </div>
        <ModelComparison />
      </div>

      <RecentForecasts />
    </div>
  )
}

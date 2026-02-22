'use client'

import { Suspense } from 'react'
import { Settings, Menu, Bell } from 'lucide-react'
import { Button } from '@/components/ui/button'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'

function DashboardHeaderContent() {
  const searchParams = useSearchParams()
  const tab = (searchParams.get('tab') || 'overview').toLowerCase()

  const tabClass = (key: string) =>
    tab === key
      ? 'py-3 text-emerald-400 border-b-2 border-emerald-400'
      : 'py-3 text-slate-400 hover:text-slate-300'

  return (
    <header className="sticky top-0 z-50 bg-slate-900/80 backdrop-blur border-b border-slate-800">
      <div className="container mx-auto px-4 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-gradient-to-br from-emerald-400 to-emerald-600 rounded-lg flex items-center justify-center">
            <span className="text-white font-bold text-lg">FW</span>
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Food Waste Forecasting</h1>
            <p className="text-xs text-slate-400">AI-Powered Waste Reduction System</p>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <Button variant="ghost" size="icon" className="text-slate-400 hover:text-white">
            <Bell className="w-5 h-5" />
          </Button>
          <Button variant="ghost" size="icon" className="text-slate-400 hover:text-white">
            <Settings className="w-5 h-5" />
          </Button>
          <Button variant="ghost" size="icon" className="text-slate-400 hover:text-white md:hidden">
            <Menu className="w-5 h-5" />
          </Button>
        </div>
      </div>

      {/* Tab Navigation */}
      <nav className="border-t border-slate-800 bg-slate-900/50">
        <div className="container mx-auto px-4 flex gap-8 text-sm">
          <Link className={tabClass('overview')} href={{ pathname: '/', query: { tab: 'overview' } }}>
            Overview
          </Link>
          <Link className={tabClass('forecasts')} href={{ pathname: '/', query: { tab: 'forecasts' } }}>
            Forecasts
          </Link>
          <Link className={tabClass('analytics')} href={{ pathname: '/', query: { tab: 'analytics' } }}>
            Analytics
          </Link>
          <Link className={tabClass('models')} href={{ pathname: '/', query: { tab: 'models' } }}>
            Models
          </Link>
        </div>
      </nav>
    </header>
  )
}

export function DashboardHeader() {
  return (
    <Suspense fallback={<div className="h-20 bg-slate-900 border-b border-slate-800"></div>}>
      <DashboardHeaderContent />
    </Suspense>
  )
}

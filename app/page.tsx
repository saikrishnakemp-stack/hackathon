import { DashboardHeader } from '@/components/dashboard/header'
import { DashboardContent } from '@/components/dashboard/dashboard-content'

export const metadata = {
  title: 'Food Waste Forecasting',
  description: 'AI-powered food waste reduction system for restaurants and cafeterias'
}

export default function Home() {
  return (
    <main className="min-h-screen bg-slate-950">
      <DashboardHeader />
      <DashboardContent />
    </main>
  )
}

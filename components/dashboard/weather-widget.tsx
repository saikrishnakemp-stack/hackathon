'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Cloud, CloudRain, Sun, CloudSnow, Loader2 } from 'lucide-react'
import { useState, useEffect } from 'react'
import { apiGet } from '@/lib/api'
import { useActiveLocation } from '@/lib/active-location'

interface WeatherData {
  temp: number
  condition: string
  humidity: number
  windSpeed: number
}

export function WeatherWidget() {
  const [weather, setWeather] = useState<WeatherData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [locationName, setLocationName] = useState<string | null>(null)
  const { activeLocation } = useActiveLocation()

  useEffect(() => {
    const fetchWeather = async () => {
      try {
        setLoading(true)
        const locationId = activeLocation.backendLocationId
        setLocationName(activeLocation.name)
        if (!locationId) {
          setWeather(null)
          setError('Pick a location on the map')
          return
        }

        let data: any
        try {
          data = await apiGet<any>(`/api/predictions/weather/${locationId}`, 25000)
        } catch {
          data = await apiGet<any>(`/api/weather?location_id=${locationId}`, 25000)
        }
        const w = data?.current_weather
        if (!w) {
          throw new Error('No weather returned')
        }
        setWeather({
          temp: Math.round(w.temperature ?? w.temp_c ?? 0),
          condition: w.condition ?? w.text ?? 'Unknown',
          humidity: Math.round(w.humidity ?? 0),
          windSpeed: Math.round(w.wind_speed ?? w.wind_kph ?? 0)
        })
        setError(null)
      } catch (err) {
        setError('Unable to fetch weather')
        setLoading(false)
      } finally {
        setLoading(false)
      }
    }

    fetchWeather()
    const interval = setInterval(fetchWeather, 600000) // Refresh every 10 minutes

    return () => clearInterval(interval)
  }, [activeLocation.backendLocationId, activeLocation.name])

  const getWeatherIcon = () => {
    if (!weather) return <Cloud className="w-10 h-10 text-yellow-400" />

    const condition = weather.condition.toLowerCase()
    if (condition.includes('rain')) return <CloudRain className="w-10 h-10 text-blue-400" />
    if (condition.includes('cloud')) return <Cloud className="w-10 h-10 text-yellow-400" />
    if (condition.includes('snow')) return <CloudSnow className="w-10 h-10 text-blue-200" />
    return <Sun className="w-10 h-10 text-yellow-300" />
  }

  return (
    <Card className="bg-slate-800/50 border-slate-700">
      <CardHeader className="pb-3">
        <CardTitle className="text-lg flex items-center gap-2 text-white">
          <Cloud className="w-5 h-5 text-emerald-400" />
          Live Weather{locationName ? ` · ${locationName}` : ''}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {loading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="w-6 h-6 text-emerald-400 animate-spin" />
          </div>
        ) : error ? (
          <div className="text-xs text-red-400 text-center py-4">{error}</div>
        ) : weather ? (
          <>
            <div className="flex items-center justify-between p-3 rounded-lg bg-slate-700/30">
              <div>
                <p className="text-2xl font-bold text-white">{weather.temp}°C</p>
                <p className="text-xs text-slate-400">{weather.condition}</p>
              </div>
              {getWeatherIcon()}
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div className="p-2 rounded-lg bg-slate-700/30">
                <p className="text-xs text-slate-400">Humidity</p>
                <p className="text-sm font-medium text-white">{weather.humidity}%</p>
              </div>
              <div className="p-2 rounded-lg bg-slate-700/30">
                <p className="text-xs text-slate-400">Wind</p>
                <p className="text-sm font-medium text-white">{weather.windSpeed} km/h</p>
              </div>
            </div>
          </>
        ) : null}
      </CardContent>
    </Card>
  )
}

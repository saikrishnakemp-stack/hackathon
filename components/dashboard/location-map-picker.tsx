'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { MapPin, Loader2, X, Search } from 'lucide-react'
import { useState, useCallback } from 'react'
import { apiGet, apiPostJson } from '@/lib/api'
import { useActiveLocation } from '@/lib/active-location'
import dynamic from 'next/dynamic'

interface SelectedLocation {
  id: string
  name: string
  lat: number
  lng: number
  address: string
}

interface MapComponentProps {
  center: [number, number]
  zoom: number
  locations: SelectedLocation[]
  onClick: (lat: number, lng: number) => void
}

const MapComponent = dynamic(() => import('./map-component').then(mod => mod.MapComponent), { ssr: false }) as React.ComponentType<MapComponentProps>

export function LocationMapPicker() {
  const [locations, setLocations] = useState<SelectedLocation[]>([])
  const [selectedLocation, setSelectedLocation] = useState<SelectedLocation | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [center, setCenter] = useState<[number, number]>([51.5074, -0.1278]) // London
  const [zoom, setZoom] = useState(13)
  const { setActiveLocation } = useActiveLocation()

  const parseCoordinateInput = (input: string): { lat: number; lng: number } | null => {
    const match = input.match(/^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$/)
    if (!match) return null
    const lat = parseFloat(match[1])
    const lng = parseFloat(match[2])
    if (!Number.isFinite(lat) || !Number.isFinite(lng)) return null
    if (lat < -90 || lat > 90 || lng < -180 || lng > 180) return null
    return { lat, lng }
  }

  const ensureBackendLocation = useCallback(async (loc: SelectedLocation) => {
    const storageKey = `backendLocationId:${loc.id}`
    const existing = localStorage.getItem(storageKey)
    if (existing) {
      localStorage.setItem('activeBackendLocationId', existing)
      localStorage.setItem('activeBackendLocationName', loc.name)
      setActiveLocation({ backendLocationId: existing, name: loc.name })
      return
    }

    try {
      const created = await apiPostJson<{ id: number }>(`/api/locations/`, {
        name: loc.name,
        city: loc.name,
        country: 'Unknown',
        latitude: loc.lat,
        longitude: loc.lng
      })

      const idStr = String(created.id)
      localStorage.setItem(storageKey, idStr)
      localStorage.setItem('activeBackendLocationId', idStr)
      localStorage.setItem('activeBackendLocationName', loc.name)
      setActiveLocation({ backendLocationId: idStr, name: loc.name })
    } catch (error) {
      console.error('Failed to create backend location:', error)
    }
  }, [setActiveLocation])

  const handleMapClick = useCallback(async (lat: number, lng: number) => {
    setIsLoading(true)
    const fallbackLocation: SelectedLocation = {
      id: Date.now().toString(),
      name: 'Selected Location',
      lat,
      lng,
      address: `Lat: ${lat.toFixed(4)}, Lng: ${lng.toFixed(4)}`,
    }

    const updated = [...locations, fallbackLocation]
    setLocations(updated)
    setSelectedLocation(fallbackLocation)
    setCenter([lat, lng])

    try {
      await ensureBackendLocation(fallbackLocation)

      let response: any
      try {
        response = await apiGet<any>(`/api/weather/reverse-geocode?lat=${lat}&lon=${lng}`, 12000)
      } catch {
        response = await apiGet<any>(`/api/weather/reverse-geocode?lat=${lat}&lon=${lng}`, 18000)
      }

      const city = response?.address?.city || response?.address?.town || response?.address?.village || fallbackLocation.name
      const address = response?.display_name || fallbackLocation.address

      setLocations((prev) => prev.map((loc) => (
        loc.id === fallbackLocation.id ? { ...loc, name: city, address } : loc
      )))
      setSelectedLocation((prev) => (prev?.id === fallbackLocation.id ? { ...fallbackLocation, name: city, address } : prev))
      localStorage.setItem('activeBackendLocationName', city)
      const activeId = localStorage.getItem('activeBackendLocationId')
      if (activeId) setActiveLocation({ backendLocationId: activeId, name: city })
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error)
      if (!message.toLowerCase().includes('timed out')) {
        console.warn('Geocoding failed, using coordinates:', error)
      }
    } finally {
      setIsLoading(false)
    }
  }, [locations, ensureBackendLocation])

  const handleSearch = useCallback(async () => {
    if (!searchQuery.trim()) return

    setIsLoading(true)
    try {
      const data = await apiGet<any[]>(`/api/geocode?q=${encodeURIComponent(searchQuery)}`, 25000)

      if (data.length > 0) {
        const result = data[0]
        const lat = parseFloat(result.lat)
        const lng = parseFloat(result.lon)
        const cityName = result.name || result.display_name || searchQuery

        setCenter([lat, lng])
        setZoom(13)
        setSearchQuery('')

        // Create location directly from search results without additional API call
        const newLocation: SelectedLocation = {
          id: Date.now().toString(),
          name: cityName,
          lat,
          lng,
          address: result.display_name || `Lat: ${lat.toFixed(4)}, Lng: ${lng.toFixed(4)}`,
        }

        const updated = [...locations, newLocation]
        setLocations(updated)
        setSelectedLocation(newLocation)
        await ensureBackendLocation(newLocation)
      } else {
        alert('Location not found. Try a different search term or click on the map.')
      }
    } catch (error) {
      const coord = parseCoordinateInput(searchQuery)
      if (coord) {
        const newLocation: SelectedLocation = {
          id: Date.now().toString(),
          name: 'Selected Location',
          lat: coord.lat,
          lng: coord.lng,
          address: `Lat: ${coord.lat.toFixed(4)}, Lng: ${coord.lng.toFixed(4)}`,
        }
        setCenter([coord.lat, coord.lng])
        setZoom(13)
        setSearchQuery('')
        const updated = [...locations, newLocation]
        setLocations(updated)
        setSelectedLocation(newLocation)
        await ensureBackendLocation(newLocation)
      } else {
        console.warn('Search failed:', error)
        alert('Search failed. You can enter coordinates like 16.4411,80.6240 or click on the map.')
      }
    } finally {
      setIsLoading(false)
    }
  }, [searchQuery, locations, ensureBackendLocation])

  const selectLocation = useCallback((location: SelectedLocation) => {
    setSelectedLocation(location)
    setCenter([location.lat, location.lng])
    setZoom(13)
    ensureBackendLocation(location).catch(() => {})
  }, [ensureBackendLocation])

  const deleteLocation = useCallback((id: string) => {
    const updated = locations.filter((l) => l.id !== id)
    setLocations(updated)
    localStorage.setItem('savedLocations', JSON.stringify(updated))

    if (selectedLocation?.id === id) {
      setSelectedLocation(updated[0] || null)
    }
  }, [locations, selectedLocation])

  return (
    <Card className="bg-slate-800/50 border-slate-700">
      <CardHeader className="pb-3">
        <CardTitle className="text-lg flex items-center gap-2 text-white">
          <MapPin className="w-5 h-5 text-emerald-400" />
          Pick Location
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* Search Bar */}
        <div className="flex gap-2">
          <Input
            placeholder="Search city or address..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                handleSearch()
              }
            }}
            disabled={isLoading}
            className="bg-slate-800 border-slate-600 text-white placeholder:text-slate-500 focus:border-emerald-400"
          />
          <Button
            onClick={handleSearch}
            disabled={!searchQuery.trim() || isLoading}
            className="bg-emerald-500 hover:bg-emerald-600 text-white px-3"
            size="sm"
          >
            {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
          </Button>
        </div>

        {/* Map Container */}
        <div className="rounded-lg overflow-hidden border border-slate-600 h-64 bg-slate-700/30">
          <MapComponent center={center} zoom={zoom} locations={locations} onClick={handleMapClick} />
        </div>

        {/* Saved Locations List */}
        {locations.length > 0 && (
          <div className="space-y-2">
            <p className="text-xs font-semibold text-slate-300 uppercase">Saved Locations ({locations.length})</p>
            <div className="space-y-2 max-h-48 overflow-y-auto">
              {locations.map((loc) => (
                <div
                  key={loc.id}
                  onClick={() => selectLocation(loc)}
                  className={`flex items-start justify-between p-3 rounded-lg border cursor-pointer transition-all ${
                    selectedLocation?.id === loc.id
                      ? 'bg-emerald-500/10 border-emerald-500 text-white'
                      : 'bg-slate-700/30 border-slate-600 text-slate-300 hover:border-slate-500'
                  }`}
                >
                  <div className="min-w-0 flex-1">
                    <div className="font-medium text-sm">{loc.name}</div>
                    <div className="text-xs text-slate-400 truncate">{loc.address}</div>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation()
                      deleteLocation(loc.id)
                    }}
                    className="p-1 hover:bg-red-500/20 rounded transition-colors flex-shrink-0"
                  >
                    <X className="w-4 h-4 text-red-400" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {locations.length === 0 && (
          <div className="p-4 text-center text-slate-400 text-sm">Click on the map or search to add a location</div>
        )}
      </CardContent>
    </Card>
  )
}

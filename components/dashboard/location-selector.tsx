'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { MapPin, Plus, Trash2 } from 'lucide-react'
import { useState, useEffect } from 'react'

interface Location {
  id: string
  name: string
  city: string
}

export function LocationSelector() {
  const [locations, setLocations] = useState<Location[]>([])
  const [selected, setSelected] = useState<Location | null>(null)
  const [newLocation, setNewLocation] = useState('')
  const [newCity, setNewCity] = useState('')
  const [showForm, setShowForm] = useState(false)

  useEffect(() => {
    // Load locations from localStorage
    const saved = localStorage.getItem('locations')
    if (saved) {
      const parsed = JSON.parse(saved)
      setLocations(parsed)
      if (parsed.length > 0) setSelected(parsed[0])
    }
  }, [])

  const addLocation = () => {
    if (!newLocation.trim() || !newCity.trim()) return

    const location: Location = {
      id: Date.now().toString(),
      name: newLocation,
      city: newCity
    }

    const updated = [...locations, location]
    setLocations(updated)
    localStorage.setItem('locations', JSON.stringify(updated))
    setSelected(location)
    setNewLocation('')
    setNewCity('')
    setShowForm(false)
  }

  const deleteLocation = (id: string) => {
    const updated = locations.filter(l => l.id !== id)
    setLocations(updated)
    localStorage.setItem('locations', JSON.stringify(updated))
    if (selected?.id === id) {
      setSelected(updated[0] || null)
    }
  }

  return (
    <Card className="bg-slate-800/50 border-slate-700">
      <CardHeader className="pb-3">
        <CardTitle className="text-lg flex items-center gap-2 text-white">
          <MapPin className="w-5 h-5 text-emerald-400" />
          Location
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {locations.length > 0 ? (
          <div className="space-y-2">
            {locations.map(loc => (
              <div
                key={loc.id}
                className="flex items-center gap-2"
              >
                <button
                  onClick={() => setSelected(loc)}
                  className={`flex-1 text-left p-3 rounded-lg border transition-all ${
                    selected?.id === loc.id
                      ? 'bg-emerald-500/10 border-emerald-500 text-white'
                      : 'bg-slate-700/30 border-slate-600 text-slate-300 hover:border-slate-500'
                  }`}
                >
                  <div className="font-medium">{loc.name}</div>
                  <div className="text-xs text-slate-400">{loc.city}</div>
                </button>
                <button
                  onClick={() => deleteLocation(loc.id)}
                  className="p-2 hover:bg-red-500/20 rounded-lg transition-colors"
                >
                  <Trash2 className="w-4 h-4 text-red-400" />
                </button>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-slate-400 text-center py-4">No locations added</p>
        )}

        {showForm && (
          <div className="space-y-2 p-3 bg-slate-700/30 rounded-lg border border-slate-600">
            <Input
              placeholder="Location name"
              value={newLocation}
              onChange={(e) => setNewLocation(e.target.value)}
              className="bg-slate-800 border-slate-600 text-white placeholder:text-slate-500"
            />
            <Input
              placeholder="City"
              value={newCity}
              onChange={(e) => setNewCity(e.target.value)}
              className="bg-slate-800 border-slate-600 text-white placeholder:text-slate-500"
            />
            <div className="flex gap-2">
              <Button
                onClick={addLocation}
                className="flex-1 bg-emerald-500 hover:bg-emerald-600 text-white"
                size="sm"
              >
                Add
              </Button>
              <Button
                onClick={() => setShowForm(false)}
                variant="outline"
                className="flex-1"
                size="sm"
              >
                Cancel
              </Button>
            </div>
          </div>
        )}

        {!showForm && (
          <Button
            onClick={() => setShowForm(true)}
            className="w-full bg-emerald-500 hover:bg-emerald-600 text-white"
            size="sm"
          >
            <Plus className="w-4 h-4 mr-2" />
            Add Location
          </Button>
        )}
      </CardContent>
    </Card>
  )
}

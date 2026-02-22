'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Upload, CheckCircle, AlertCircle, FileText } from 'lucide-react'
import { useState, useRef } from 'react'
import { apiPostForm, apiPostJson } from '@/lib/api'
import { useActiveLocation } from '@/lib/active-location'
import { emitDashboardRefresh } from '@/lib/dashboard-events'
import { formatISTDateTime } from '@/lib/timezone'

interface UploadedFile {
  name: string
  size: number
  records: number
  uploadedAt: string
}

export function CSVUploader() {
  const [uploading, setUploading] = useState(false)
  const [status, setStatus] = useState<'idle' | 'success' | 'error'>('idle')
  const [message, setMessage] = useState('')
  const [files, setFiles] = useState<UploadedFile[]>([])
  const fileInputRef = useRef<HTMLInputElement>(null)
  const { refreshFromStorage } = useActiveLocation()

  const parseCSV = (text: string): number => {
    const lines = text.split('\n').filter(line => line.trim())
    return Math.max(0, lines.length - 1) // Subtract header
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    const droppedFiles = e.dataTransfer.files
    if (droppedFiles.length > 0) {
      handleUpload(droppedFiles[0])
    }
  }

  const handleUpload = async (file: File) => {
    if (!file.name.endsWith('.csv')) {
      setStatus('error')
      setMessage('Please upload a CSV file (.csv)')
      return
    }

    if (file.size > 50 * 1024 * 1024) { // 50MB limit
      setStatus('error')
      setMessage('File too large. Maximum 50MB allowed.')
      return
    }

    setUploading(true)
    setStatus('idle')

    try {
      refreshFromStorage()
      const locationId = localStorage.getItem('activeBackendLocationId')
      if (!locationId) {
        setStatus('error')
        setMessage('Pick a location on the map first')
        return
      }

      const text = await file.text()
      const recordCount = parseCSV(text)

      const form = new FormData()
      form.append('file', file)
      form.append('location_id', locationId)

      const uploadResp = await apiPostForm<{ status: string; message: string; records_processed: number; errors?: string[] }>(
        `/api/upload/csv`,
        form
      )

      const uploaded: UploadedFile = {
        name: file.name,
        size: file.size,
        records: uploadResp.records_processed ?? recordCount,
        uploadedAt: formatISTDateTime(new Date())
      }

      setFiles([uploaded, ...files.slice(0, 4)])

      // Train all menu items for this location
      await apiPostJson(`/api/training/train-location/${locationId}`, {})

      // Generate forecasts for today
      await apiPostJson(`/api/predictions/generate-daily-forecasts/${locationId}`, {})

      refreshFromStorage()
      emitDashboardRefresh()

      setStatus('success')
      setMessage(uploadResp.message || `${file.name}: uploaded + trained + forecasted`)
    } catch (error) {
      setStatus('error')
      setMessage('Upload/train failed. Check backend is running and CSV format is valid.')
    } finally {
      setUploading(false)
    }
  }

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      handleUpload(e.target.files[0])
    }
  }

  return (
    <Card className="bg-slate-800/50 border-slate-700">
      <CardHeader className="pb-3">
        <CardTitle className="text-lg flex items-center gap-2 text-white">
          <Upload className="w-5 h-5 text-emerald-400" />
          Upload CSV Data
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div
          onDrop={handleDrop}
          onDragOver={(e) => e.preventDefault()}
          onClick={() => fileInputRef.current?.click()}
          className="border-2 border-dashed border-slate-600 rounded-lg p-6 text-center hover:border-emerald-400 transition-colors cursor-pointer bg-slate-700/20"
        >
          <Upload className="w-8 h-8 mx-auto mb-2 text-emerald-400" />
          <p className="text-sm text-slate-300 font-medium">Drop CSV or click</p>
          <p className="text-xs text-slate-400">Format: either date,menu_item_name,quantity_sold or date,Daily_Demand</p>
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv"
            onChange={handleFileInput}
            disabled={uploading}
            className="hidden"
          />
        </div>

        {status === 'success' && (
          <div className="flex items-start gap-2 p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30">
            <CheckCircle className="w-5 h-5 text-emerald-400 mt-0.5 flex-shrink-0" />
            <div>
              <p className="text-sm text-emerald-300 font-medium">Ready</p>
              <p className="text-xs text-emerald-200/70">{message}</p>
            </div>
          </div>
        )}

        {status === 'error' && (
          <div className="flex items-start gap-2 p-3 rounded-lg bg-red-500/10 border border-red-500/30">
            <AlertCircle className="w-5 h-5 text-red-400 mt-0.5 flex-shrink-0" />
            <div>
              <p className="text-sm text-red-300 font-medium">Error</p>
              <p className="text-xs text-red-200/70">{message}</p>
            </div>
          </div>
        )}

        {files.length > 0 && (
          <div className="space-y-2">
            <p className="text-xs font-semibold text-slate-300 uppercase">Recent Files</p>
            {files.map((f, i) => (
              <div key={i} className="flex items-center gap-2 p-2 rounded bg-slate-700/20 border border-slate-600">
                <FileText className="w-4 h-4 text-blue-400 flex-shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-xs text-white truncate">{f.name}</p>
                  <p className="text-xs text-slate-400">{f.records} records</p>
                </div>
              </div>
            ))}
          </div>
        )}

        <Button
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading}
          className="w-full bg-emerald-500 hover:bg-emerald-600 text-white"
          size="sm"
        >
          {uploading ? 'Processing...' : 'Select CSV File'}
        </Button>
      </CardContent>
    </Card>
  )
}

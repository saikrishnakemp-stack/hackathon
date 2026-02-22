const ENV_API_BASE = process.env.NEXT_PUBLIC_API_URL
const DEFAULT_API_BASE = 'http://localhost:8000'
const FALLBACK_API_BASE = 'http://localhost:8001'

export const API_BASE = ENV_API_BASE ?? DEFAULT_API_BASE

function getCandidateBases(): string[] {
  if (ENV_API_BASE) return [ENV_API_BASE]
  return [DEFAULT_API_BASE, FALLBACK_API_BASE]
}

async function fetchWithBaseFallback(path: string, init: RequestInit): Promise<Response> {
  const bases = getCandidateBases()
  let lastError: unknown = null

  for (let index = 0; index < bases.length; index++) {
    const base = bases[index]
    try {
      return await fetch(`${base}${path}`, init)
    } catch (error) {
      lastError = error
      const isLastAttempt = index === bases.length - 1
      if (isLastAttempt) throw error
    }
  }

  throw lastError ?? new Error('Failed to fetch API')
}

export async function apiGet<T>(path: string, timeout = 10000): Promise<T> {
  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), timeout)

  try {
    const res = await fetchWithBaseFallback(path, {
      signal: controller.signal,
      cache: 'no-store'
    })
    clearTimeout(timeoutId)

    if (!res.ok) {
      const text = await res.text().catch(() => '')
      throw new Error(text || `Request failed: ${res.status}`)
    }
    return res.json() as Promise<T>
  } catch (error) {
    clearTimeout(timeoutId)
    if ((error as any).name === 'AbortError') {
      throw new Error('Request timed out')
    }
    throw error
  }
}

export async function apiPostJson<T>(path: string, body: unknown): Promise<T> {
  const res = await fetchWithBaseFallback(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  })
  if (!res.ok) {
    const text = await res.text().catch(() => '')
    throw new Error(text || `Request failed: ${res.status}`)
  }
  return res.json() as Promise<T>
}

export async function apiPostForm<T>(path: string, formData: FormData): Promise<T> {
  const res = await fetchWithBaseFallback(path, {
    method: 'POST',
    body: formData
  })
  if (!res.ok) {
    const text = await res.text().catch(() => '')
    throw new Error(text || `Request failed: ${res.status}`)
  }
  return res.json() as Promise<T>
}

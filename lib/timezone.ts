export const IST_TIME_ZONE = 'Asia/Kolkata'

function getParts(date: Date) {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: IST_TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  }).formatToParts(date)

  const year = Number(parts.find((p) => p.type === 'year')?.value)
  const month = Number(parts.find((p) => p.type === 'month')?.value)
  const day = Number(parts.find((p) => p.type === 'day')?.value)
  return { year, month, day }
}

export function formatISTDate(date: Date = new Date()): string {
  const { year, month, day } = getParts(date)
  return `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`
}

export function addDaysToISTDate(baseDate: string, days: number): string {
  const [year, month, day] = baseDate.split('-').map(Number)
  const utc = new Date(Date.UTC(year, month - 1, day + days, 12, 0, 0))
  return formatISTDate(utc)
}

export function formatISTDateTime(dateInput: string | number | Date): string {
  const d = dateInput instanceof Date ? dateInput : new Date(dateInput)
  if (Number.isNaN(d.getTime())) return ''
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: IST_TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true
  }).format(d)
}

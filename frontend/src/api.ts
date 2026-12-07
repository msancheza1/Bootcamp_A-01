import { useEffect, useState } from 'react'

export type Product = {
  sku: string; producto: string; categoria: string; marca: string; referencia_fabricante: string
  compatibilidad: string | null; especificacion: string | null; garantia_meses: number | null
  stock: number; price_cop: number
}
export type QuoteLine = {
  sku: string; quantity: number; unit_price_cop: number | null; subtotal_cop: number | null
}
export type Quote = {
  id: string; sku: string; quantity: number; status: string; automatic: boolean
  created_at: string; answered_at: string | null; expires_at: string | null; closed_at: string | null
  total_cop: number | null; cross_sell_sku: string | null; follow_up: boolean; response: string | null
  access_token?: string; name?: string; email?: string; phone?: string; observation?: string
  draft?: string; urgency?: string; ai_status?: string; close_reason?: string
  communication_status?: string | null; channel?: string; segment?: string
  items?: QuoteLine[]
  deliveries?: { event_id: string; kind: string; status: string; variant: string | null; at: string }[]
  history?: { action: string; actor: string; at: string }[]
}

export function quoteLines(quote: Quote): QuoteLine[] {
  return quote.items?.length ? quote.items : [{
    sku: quote.sku, quantity: quote.quantity, subtotal_cop: quote.total_cop,
    unit_price_cop: quote.total_cop === null ? null : quote.total_cop / quote.quantity,
  }]
}
export type User = { username: string; role: 'asesor' | 'gerencia' }
export type Row = Record<string, unknown>
type Options = { method?: string; data?: unknown; quoteToken?: string; signal?: AbortSignal }

export const sessionToken = () => sessionStorage.getItem('carsystem-session')
export const errorText = (error: unknown) => error instanceof Error ? error.message : 'Ocurrió un error.'
export const money = (value: number) => new Intl.NumberFormat('es-CO', {
  style: 'currency', currency: 'COP', maximumFractionDigits: 0,
}).format(value)
export const date = (value: string) => new Intl.DateTimeFormat('es-CO', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Bogota',
}).format(new Date(/[zZ]$|[+-]\d{2}:\d{2}$/.test(value) ? value : `${value}Z`))
export const label = (value: string) => value.replaceAll('_', ' ')

export class ApiError extends Error {
  constructor(message: string, readonly fields: string[] = []) { super(message) }
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const headers = new Headers({ Accept: 'application/json' })
  const token = sessionToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (options.quoteToken) headers.set('X-Quote-Token', options.quoteToken)
  if (options.data !== undefined) headers.set('Content-Type', 'application/json')
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method: options.method, signal: options.signal, headers,
      body: options.data === undefined ? undefined : JSON.stringify(options.data),
    })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new Error('No se pudo conectar con Carsystem.')
  }
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    if (response.status === 401 && token && path !== '/auth/login') {
      sessionStorage.removeItem('carsystem-session')
      window.dispatchEvent(new Event('carsystem-auth'))
    }
    const fields = body?.errores?.map((entry: { campo: string }) => entry.campo.replace(/^body\./, ''))
    throw new ApiError(body?.detail ?? `Error ${response.status}`, fields)
  }
  return body as T
}

export function useApi<T>(path: string, quoteToken?: string) {
  const [result, setResult] = useState<{ path: string; token?: string; data?: T; error?: string; loading: boolean }>()
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setResult(previous => ({
      path, token: quoteToken, loading: true,
      data: previous?.path === path && previous.token === quoteToken ? previous.data : undefined,
    }))
    api<T>(path, { quoteToken, signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setResult({ path, token: quoteToken, data, loading: false }) })
      .catch(error => {
        if (!controller.signal.aborted) setResult(previous => ({
          ...previous, path, token: quoteToken, error: errorText(error), loading: false,
        }))
      })
    return () => controller.abort()
  }, [path, quoteToken, revision])
  const current: { data?: T; error?: string; loading: boolean } =
    result?.path === path && result.token === quoteToken ? result : { loading: true }
  return { ...current, reload: () => setRevision(value => value + 1) }
}

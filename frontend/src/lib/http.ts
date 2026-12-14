// Low-level fetch wrapper: cookies, CSRF header, typed errors, 401 handling.
export const API_BASE = '/api'
export const CSRF_COOKIE = 'textql_csrf'
const UNSAFE = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])

export class ApiError extends Error {
  status: number
  detail: unknown
  constructor(status: number, detail: unknown, message?: string) {
    super(message ?? (typeof detail === 'string' ? detail : `HTTP ${status}`))
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

let unauthorizedHandler: (() => void) | null = null
/** The session store registers itself here to avoid an import cycle. */
export function setUnauthorizedHandler(fn: () => void) {
  unauthorizedHandler = fn
}

export function getCsrfToken(): string | null {
  const m = document.cookie.match(new RegExp(`(?:^|; )${CSRF_COOKIE}=([^;]*)`))
  return m ? decodeURIComponent(m[1]) : null
}

export function csrfHeaders(method: string): Record<string, string> {
  const token = UNSAFE.has(method.toUpperCase()) ? getCsrfToken() : null
  return token ? { 'X-CSRF-Token': token } : {}
}

export function detailOf(body: unknown): unknown {
  if (body && typeof body === 'object' && 'detail' in body) return (body as { detail: unknown }).detail
  return body
}

export function handleUnauthorized(status: number, quiet?: boolean) {
  if (status === 401 && !quiet) unauthorizedHandler?.()
}

export interface RequestOptions {
  method?: string
  body?: unknown
  form?: FormData
  query?: Record<string, string | number | boolean | undefined | null>
  signal?: AbortSignal
  /** Do not logout/redirect on 401 (login, me). */
  quiet401?: boolean
}

export function buildUrl(path: string, query?: RequestOptions['query']): string {
  const url = `${API_BASE}${path}`
  if (!query) return url
  const qs = new URLSearchParams()
  for (const [k, v] of Object.entries(query)) if (v !== undefined && v !== null) qs.set(k, String(v))
  const s = qs.toString()
  return s ? `${url}?${s}` : url
}

async function parse(res: Response): Promise<unknown> {
  if (res.status === 204) return undefined
  const ct = res.headers.get('content-type') ?? ''
  if (ct.includes('application/json')) return res.json().catch(() => undefined)
  const text = await res.text()
  return ct.startsWith('text/') ? text : undefined
}

export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const method = (opts.method ?? (opts.body || opts.form ? 'POST' : 'GET')).toUpperCase()
  const headers: Record<string, string> = { Accept: 'application/json', ...csrfHeaders(method) }
  let body: BodyInit | undefined
  if (opts.form) body = opts.form
  else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(opts.body)
  }
  const res = await fetch(buildUrl(path, opts.query), {
    method, headers, body, credentials: 'include', signal: opts.signal,
  })
  const data = await parse(res)
  if (!res.ok) {
    handleUnauthorized(res.status, opts.quiet401)
    throw new ApiError(res.status, detailOf(data))
  }
  return data as T
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    const d = e.detail
    if (typeof d === 'string') return d
    if (Array.isArray(d)) return d.map((x) => (x as { msg?: string }).msg ?? String(x)).join('; ')
    return e.message
  }
  return e instanceof Error ? e.message : 'Something went wrong'
}

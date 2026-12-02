// Minimal JSON client for the backend. Every failure becomes an ApiError with a list of
// {field, message} errors, whatever shape the backend used.
import type { FastApiValidationError, FieldError, QueryParams, RequestOptions } from './types'

export class ApiError extends Error {
  readonly status: number // 0 = the server could not be reached
  readonly errors: FieldError[]

  constructor(status: number, errors: FieldError[]) {
    super(errors.map((e) => (e.field ? `${e.field}: ${e.message}` : e.message)).join('; '))
    this.name = 'ApiError'
    this.status = status
    this.errors = errors
  }
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const hasBody = options.body !== undefined
  let response: Response
  try {
    response = await fetch(withQuery(path, options.query), {
      method: options.method ?? 'GET',
      headers: hasBody ? { 'Content-Type': 'application/json' } : undefined,
      body: hasBody ? JSON.stringify(options.body) : undefined,
    })
  } catch {
    throw new ApiError(0, [{ field: '', message: 'Cannot reach the server' }])
  }

  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(response.status, toFieldErrors(payload, response.status))
  }
  return payload as T
}

/** Path plus query string, leaving out empty values so the backend applies its defaults. */
export function withQuery(path: string, query: QueryParams = {}): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== '') {
      params.set(key, String(value))
    }
  }
  const search = params.toString()
  return search ? `${path}?${search}` : path
}

function toFieldErrors(payload: unknown, status: number): FieldError[] {
  const detail = (payload as { detail?: unknown } | null)?.detail

  if (typeof detail === 'string') {
    return [{ field: '', message: detail }]
  }
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((item: FieldError | FastApiValidationError) =>
      'loc' in item
        ? { field: fieldFromLoc(item.loc), message: item.msg }
        : { field: item.field === 'plan' ? '' : item.field, message: item.message },
    )
  }
  return [{ field: '', message: `Request failed (${status})` }]
}

function fieldFromLoc(loc: (string | number)[]): string {
  const [first, ...rest] = loc
  const path = ['body', 'query', 'path'].includes(String(first)) ? rest : loc
  return path.join('.')
}

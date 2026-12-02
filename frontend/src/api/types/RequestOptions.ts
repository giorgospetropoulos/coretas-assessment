import type { QueryParams } from './QueryParams'

// Options of the API client's request().
export interface RequestOptions {
  method?: 'GET' | 'POST'
  query?: QueryParams
  body?: unknown
}

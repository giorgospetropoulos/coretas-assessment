// One problem reported by the API.
export interface FieldError {
  field: string // dotted path, e.g. "creative.headlines.0"; "" when not about one field
  message: string
}

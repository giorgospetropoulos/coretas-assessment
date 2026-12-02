// Turn API errors ({field: "creative.headlines.0", message}) into antd form errors.
import type { FieldError } from '../api/types'
import type { FieldPath, FormErrors } from '../components/types'

/** "creative.headlines.0" -> ['creative', 'headlines', 0] */
export function toPath(field: string): FieldPath {
  return field.split('.').map((part) => (/^\d+$/.test(part) ? Number(part) : part))
}

/**
 * `fieldFor` maps an API field path to the form's field, or null when the form has no
 * such field. Those errors, and errors not about a field, are returned as `general`.
 */
export function toFormErrors(
  errors: FieldError[],
  fieldFor: (path: FieldPath) => FieldPath | null,
): FormErrors {
  const byField = new Map<string, { name: FieldPath; errors: string[] }>()
  const general: string[] = []

  for (const error of errors) {
    const name = error.field ? fieldFor(toPath(error.field)) : null
    if (!name) {
      general.push(error.field ? `${error.field}: ${error.message}` : error.message)
      continue
    }
    const key = name.join('.')
    const entry = byField.get(key) ?? { name, errors: [] }
    entry.errors.push(error.message)
    byField.set(key, entry)
  }
  return { fields: [...byField.values()], general }
}

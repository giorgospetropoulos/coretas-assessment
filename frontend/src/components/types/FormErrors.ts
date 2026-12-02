// API errors split for an antd form: errors on fields, and errors about the whole form.
export interface FormErrors {
  fields: { name: (string | number)[]; errors: string[] }[]
  general: string[]
}

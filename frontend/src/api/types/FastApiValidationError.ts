// FastAPI's own request validation error item, e.g. {loc: ["body", "daily_budget"], msg: "..."}.
export interface FastApiValidationError {
  loc: (string | number)[]
  msg: string
}

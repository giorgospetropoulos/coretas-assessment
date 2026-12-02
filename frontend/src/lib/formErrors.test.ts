import { describe, expect, it } from 'vitest'

import type { FieldPath } from '../components/types'
import { toFormErrors, toPath } from './formErrors'

describe('toPath', () => {
  it('turns a dotted API field into a form path with numeric indexes', () => {
    expect(toPath('creative.headlines.0')).toEqual(['creative', 'headlines', 0])
    expect(toPath('country')).toEqual(['country'])
  })
})

describe('toFormErrors', () => {
  const fieldFor = (path: FieldPath) => (path[0] === 'unknown' ? null : path)

  it('puts errors on their fields, grouping messages per field', () => {
    const result = toFormErrors(
      [
        { field: 'creative.headlines.0', message: 'too long' },
        { field: 'creative.headlines.0', message: 'second problem' },
        { field: 'country', message: 'unsupported' },
      ],
      fieldFor,
    )

    expect(result.fields).toEqual([
      { name: ['creative', 'headlines', 0], errors: ['too long', 'second problem'] },
      { name: ['country'], errors: ['unsupported'] },
    ])
    expect(result.general).toEqual([])
  })

  it('returns errors without a matching field as general errors', () => {
    const result = toFormErrors(
      [
        { field: '', message: 'budget_split must add up' },
        { field: 'unknown.x', message: 'odd' },
      ],
      fieldFor,
    )

    expect(result.fields).toEqual([])
    expect(result.general).toEqual(['budget_split must add up', 'unknown.x: odd'])
  })
})

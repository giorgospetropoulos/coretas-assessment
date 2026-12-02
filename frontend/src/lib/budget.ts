// Daily budget split between Google and Meta, computed exactly like the backend
// (backend/app/domain/services/planning_service.py: split_budget): in integer cents,
// Google's share rounded half up, Meta gets the rest, so the two always add up.
// Used for the live preview in the modal; the backend validates the plan again on create.
import type { BudgetSplit, Objective } from '../api/types'

// Same defaults as the backend's DEFAULT_GOOGLE_SHARE.
export const DEFAULT_GOOGLE_SHARE: Record<Objective, number> = { sales: 60, leads: 50 }

/** Decimal amount with at most 2 decimals -> cents. Rounding removes float noise (99.99 * 100). */
export function toCents(amount: number): number {
  return Math.round(amount * 100)
}

export function splitBudget(dailyBudget: number, googleShare: number): BudgetSplit {
  const cents = toCents(dailyBudget)
  // cents * share is a whole number; adding 50 before dividing by 100 rounds half up.
  const googleCents = Math.floor((cents * googleShare + 50) / 100)
  return { google: googleCents / 100, meta: (cents - googleCents) / 100 }
}

/** Google's share in whole percent for given amounts (to show an edited plan's split). */
export function googleShareOf(split: BudgetSplit): number {
  const total = toCents(split.google) + toCents(split.meta)
  return total === 0 ? 0 : Math.round((toCents(split.google) * 100) / total)
}

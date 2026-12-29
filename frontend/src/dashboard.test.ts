import { describe, expect, it } from 'vitest'
import { formatDate, formatTime } from './api'

describe('dashboard data helpers', () => {
  it('formats service dates for the operations header', () => {
    expect(formatDate('2027-01-03')).toContain('Jan')
    expect(formatDate('2027-01-03')).toContain('2027')
  })

  it('formats persisted slot timestamps as local time', () => {
    expect(formatTime('2027-01-03T09:00:00+05:30')).toMatch(/09:00/)
  })
})

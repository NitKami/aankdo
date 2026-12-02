const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })
const num = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 })

export const rupees = (v) => (v === null || v === undefined || Number.isNaN(v) ? '-' : inr.format(v))
export const number = (v) => (v === null || v === undefined ? '-' : num.format(v))

// ₹12.4L / ₹1.2Cr style, the way Indian shop owners talk about money
export function rupeesShort(v) {
  if (v === null || v === undefined) return '-'
  const a = Math.abs(v)
  if (a >= 1e7) return `₹${(v / 1e7).toFixed(1)}Cr`
  if (a >= 1e5) return `₹${(v / 1e5).toFixed(1)}L`
  if (a >= 1e3) return `₹${(v / 1e3).toFixed(1)}K`
  return inr.format(v)
}

export function shortDate(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
}

const MONEY_HINTS = ['amount', 'sales', 'revenue', 'total', 'value', 'rate', 'price', 'udhaar', 'due', 'fees', 'profit']
export const looksLikeMoney = (col) => MONEY_HINTS.some((h) => String(col).toLowerCase().includes(h))

export function cell(col, v) {
  if (typeof v === 'number') return looksLikeMoney(col) ? rupees(v) : number(v)
  return v ?? ''
}

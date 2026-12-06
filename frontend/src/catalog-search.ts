import { useEffect, useState } from 'react'
import type { Product } from './api'

export const normalize = (value: string) => value.normalize('NFD').replace(/\p{M}/gu, '')
  .toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()

function oneEditAway(a: string, b: string) {
  if (Math.abs(a.length - b.length) > 1) return false
  if (a.length > b.length) return oneEditAway(b, a)
  let position = 0
  while (position < a.length && a[position] === b[position]) position++
  if (a.length !== b.length) return a.slice(position) === b.slice(position + 1)
  return a.slice(position + 1) === b.slice(position + 1) ||
    (a[position] === b[position + 1] && a[position + 1] === b[position] && a.slice(position + 2) === b.slice(position + 2))
}

export function matchesProduct(product: Product, query: string) {
  const phrase = normalize(query)
  if (!phrase) return true
  const sku = normalize(product.sku).replaceAll(' ', '')
  const reference = normalize(product.referencia_fabricante ?? '').replaceAll(' ', '')
  if (sku.includes(phrase.replaceAll(' ', '')) || reference.includes(phrase.replaceAll(' ', ''))) return true
  const words = normalize([product.producto, product.marca, product.categoria, product.compatibilidad,
    product.sku, product.referencia_fabricante].filter(Boolean).join(' ')).split(' ')
  return phrase.split(' ').every(term => words.some(word => word.includes(term) ||
    (term.length >= 4 && /^[a-z]+$/.test(term) && oneEditAway(term, word))))
}

export function documentedYears(compatibility: string | null) {
  const years = new Set<string>()
  const ranges = (compatibility ?? '').matchAll(/\b((?:19|20)\d{2})(?:\s*[–—-]\s*((?:19|20)\d{2}))?\b/g)
  for (const [, start, end] of ranges) {
    for (let year = Number(start); year <= Number(end ?? start); year++) years.add(String(year))
  }
  return [...years]
}

export function useDebounced<T>(value: T, delay = 180) {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const timeout = window.setTimeout(() => setSettled(value), delay)
    return () => window.clearTimeout(timeout)
  }, [value, delay])
  return settled
}

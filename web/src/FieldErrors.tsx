'use client'
import i18n from 'i18next'
import { useEffect } from 'react'
import { date } from './dates'
import './i18n'

type Field = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement

/** What is wrong with a field, in our own words. The rules stay on the field itself (required, min, pattern + title...). */
function words(el: Field): string {
  const v = el.validity, t = i18n.t.bind(i18n)
  const { type, min, max, minLength, title } = el as HTMLInputElement
  if (v.customError) return el.validationMessage
  if (v.badInput) return t(type === 'date' ? 'field.date' : 'field.number')
  if (v.valueMissing || !el.value.trim()) return t(el instanceof HTMLSelectElement ? 'field.select' : type === 'date' ? 'field.date' : 'field.missing')
  if (v.typeMismatch && type === 'email') return t('field.email')
  if (v.tooShort) return t('field.short', { n: minLength })
  if (v.rangeUnderflow || v.rangeOverflow) {
    const say = (x: string) => (type === 'date' ? date(x) : x)
    return min && max ? t('field.range', { min: say(min), max: say(max) }) : t(min ? 'field.min' : 'field.max', { n: say(min || max) })
  }
  if (v.stepMismatch) return t('field.whole')
  return title || t('field.wrong')
}

/** Every form of the website: a red message below each wrong field, never the pop-up of the browser. The focus goes to the first
 *  wrong field, and a screen reader hears its message. One place for all forms: a new form gets it by itself. */
export default function FieldErrors() {
  useEffect(() => {
    const shown = new Map<Field, HTMLElement>()
    let first = true, count = 0, spoken: HTMLElement | undefined

    const clear = (el: Field) => {
      const box = shown.get(el)
      if (!box) return
      box.remove()
      shown.delete(el)
      el.removeAttribute('aria-invalid')
      const others = (el.getAttribute('aria-describedby') ?? '').split(' ').filter((id) => id && id !== box.id).join(' ')
      if (others) el.setAttribute('aria-describedby', others); else el.removeAttribute('aria-describedby')
    }
    const show = (el: Field) => {
      let box = shown.get(el)
      if (!box?.isConnected) {
        clear(el)
        box = document.createElement('span')
        box.id = `field-error-${++count}`
        box.className = 'field-error'
        box.setAttribute('aria-hidden', 'true') // not a part of the label's name; read as the field's description
        const label = el.closest('label')
        if (label && label.offsetWidth >= 160) label.append(box)
        else (label ?? el).parentElement!.after(box) // a narrow field, or one that shares its line with a sign or a button
        shown.set(el, box)
        el.setAttribute('aria-describedby', `${el.getAttribute('aria-describedby') ?? ''} ${box.id}`.trim())
      }
      el.setAttribute('aria-invalid', 'true')
      box.textContent = `⚠ ${words(el)}`
    }

    const invalid = (e: Event) => {
      const el = e.target as Field
      e.preventDefault() // no pop-up
      show(el)
      if (!first) return // one "invalid" per wrong field, in the order of the page, all in this moment
      first = false
      setTimeout(() => { first = true })
      el.focus()
      spoken?.remove()
      spoken = document.createElement('p')
      spoken.setAttribute('role', 'alert') // also said when the focus was on this field already
      spoken.className = 'sr-only'
      const where = el.closest('dialog') ?? document.body // outside an open popup nothing is read
      where.append(spoken)
      spoken.textContent = words(el)
    }
    // A moment later: some fields set their own rule only after React has drawn them (ZonePick).
    const again = (e: Event) => { if (shown.has(e.target as Field)) setTimeout(() => { const el = e.target as Field; if (el.validity.valid) clear(el); else if (shown.has(el)) show(el) }) }
    const sent = (e: Event) => { for (const el of [...shown.keys()]) if (el.form === e.target || !el.isConnected) clear(el) }

    const on = { invalid, input: again, change: again, focusout: again, submit: sent }
    for (const [name, fn] of Object.entries(on)) document.addEventListener(name, fn, true)
    return () => { for (const [name, fn] of Object.entries(on)) document.removeEventListener(name, fn, true) }
  }, [])
  return null
}

import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'

/** "New version — Reload / Later". The app never reloads by itself: a cleaner may be mid-task. */
export default function UpdateBar() {
  const { t } = useTranslation()
  const [waiting, setWaiting] = useState<ServiceWorker | null>(null) // a new version, installed and waiting

  useEffect(() => {
    // Only the built app has sw.js (D-029); `next dev` runs without it, as the Vite dev server did.
    if (process.env.NODE_ENV !== 'production' || !('serviceWorker' in navigator)) return
    navigator.serviceWorker.register('/sw.js').then((reg) => {
      // A controller means an older version runs this page, so the waiting one is an update (not the first install).
      const check = () => { if (reg.waiting && navigator.serviceWorker.controller) setWaiting(reg.waiting) }
      check()
      reg.installing?.addEventListener('statechange', check) // an update that started before register() finished
      reg.addEventListener('updatefound', () => reg.installing?.addEventListener('statechange', check))
    }, () => {}) // no offline helper (e.g. private mode): the app still works online
  }, [])

  function reload() {
    navigator.serviceWorker.addEventListener('controllerchange', () => location.reload(), { once: true })
    waiting?.postMessage('SKIP_WAITING')
  }

  // The status box is always on the page (empty when there is no update), so screen readers announce the text when it appears.
  return (
    <div role="status">
      {waiting && (
        <div className="flex animate-rise flex-wrap items-center gap-3 bg-gradient-to-r from-indigo-700 to-violet-700 p-3 text-white shadow-lg">
          <span className="flex-1">{t('update.text')}</span>
          <button className="btn bg-white text-indigo-900" onClick={reload}>
            {t('update.reload')}
          </button>
          <button className="btn border border-white" onClick={() => { setWaiting(null); document.querySelector<HTMLElement>('main h1')?.focus() }}>
            {t('update.later')}
          </button>
        </div>
      )}
    </div>
  )
}

import { useRegisterSW } from 'virtual:pwa-register/react'
import { useTranslation } from 'react-i18next'

/** "New version — Reload / Later". The app never reloads by itself: a cleaner may be mid-task. */
export default function UpdateBar() {
  const { t } = useTranslation()
  const { needRefresh: [needRefresh, setNeedRefresh], updateServiceWorker } = useRegisterSW()
  // The status box is always on the page (empty when there is no update), so screen readers announce the text when it appears.
  return (
    <div role="status">
      {needRefresh && (
        <div className="flex items-center gap-3 bg-blue-800 p-3 text-white">
          <span className="flex-1">{t('update.text')}</span>
          <button className="min-h-12 rounded-lg bg-white px-4 font-semibold text-blue-900" onClick={() => updateServiceWorker(true)}>
            {t('update.reload')}
          </button>
          <button className="min-h-12 rounded-lg border border-white px-4" onClick={() => setNeedRefresh(false)}>
            {t('update.later')}
          </button>
        </div>
      )}
    </div>
  )
}

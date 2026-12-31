import { useSearchParams } from 'next/navigation'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import { dateTime } from './dates'
import { Alert, Popup, Skeleton, Toast, useAction, useLoad } from './ui'

type User = { id: string; display_name: string; role: string | null; email: string | null; is_active: boolean; has_pin: boolean; locked: boolean; waiting: boolean; you: boolean; has_work: boolean
  declined: boolean; declined_at: string | null; declined_by: string | null } // role: null until an admin approves

const PHONE = ['staff', 'maintenance'] // log in with a PIN
const NEW_WEB = ['manager', 'supervisor', 'front_desk'] // one admin per hotel, never added here; the server checks it again (api/admin.py)
const ROLES = ['admin', ...NEW_WEB, ...PHONE]
const PER_PAGE = 25
const pill = 'inline-block rounded-full px-2.5 py-0.5 text-sm font-semibold'
const cell = 'block py-0.5 wrap-anywhere lg:table-cell lg:px-3 lg:py-3'

/** A sign-up that waits for the admin: Approve works only after a role is selected (the server checks it too). */
function WaitingUser({ u, busy, approve, decline }: { u: User; busy: boolean; approve: (role: string) => void; decline: () => void }) {
  const { t } = useTranslation()
  const [role, setRole] = useState('')
  const name = u.display_name
  return (
    <li className="card">
      <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); if (role) approve(role) }}>
        <p className="min-w-0 flex-1 basis-60 self-center wrap-anywhere"><b className="block text-lg">{name}</b>{u.email}</p>
        <label className="flex-1 basis-48">{t('admin.users.role')}
          <select className="field" required aria-label={t('admin.users.roleOf', { name })} value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="" disabled>{t('admin.users.selectRole')}</option>
            {NEW_WEB.map((r) => <option key={r} value={r}>{t(`roles.${r}`)}</option>)}
          </select></label>
        <button className="btn btn-primary btn-sm" disabled={!role} aria-disabled={busy} aria-label={t('admin.users.approveUser', { name })}>{t('admin.users.approve')}</button>
        <button type="button" className="btn btn-ghost btn-sm" aria-disabled={busy} aria-label={t('admin.users.declineUser', { name })} onClick={decline}>{t('admin.users.decline')}</button>
      </form>
    </li>
  )
}

/** Admin > Users. The tab and the role are in the address, so a refresh keeps them; the search is not: it can be a name or an email. */
export default function Users({ toProfile }: { toProfile: () => void }) {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<User[]>('/admin/users')
  const params = useSearchParams()
  const unapproved = params.get('tab') === 'unapproved'
  const role = !unapproved && ROLES.includes(params.get('role') ?? '') ? params.get('role')! : '' // a waiting person has no role yet
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [popup, setPopup] = useState<{ kind: 'add' } | { kind: 'edit' | 'delete'; u: User } | null>(null)
  const [newRole, setNewRole] = useState('') // in the Add user form; empty = not selected yet
  // The new login secret: shown once, only in this box, never saved in the browser.
  const [secret, setSecret] = useState<{ who: string; login: string; secret: string } | null>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const a = useAction()

  const show = (key: 'tab' | 'role', value: string) => {
    const p = new URLSearchParams(location.search)
    if (value) p.set(key, value); else p.delete(key)
    history.pushState(null, '', p.size ? `?${p}` : location.pathname)
    setPage(1)
  }
  const search = (text: string) => { setQ(text); setPage(1) }
  const open = (p: typeof popup) => { a.clear(); setPopup(p) }

  /** gone: the row leaves this list, so the keyboard focus goes to the title and is not lost. */
  const change = async (u: User, body: object, text: string, path = '', gone = false) => {
    const ok = await a.run(async () => { await api(`/admin/users/${u.id}${path}`, body); load(); return text })
    if (!ok) return
    setPopup(null)
    if (gone) setTimeout(() => title.current?.focus()) // after the popup gave the focus back
  }
  const add = (form: FormData) => a.run(async () => {
    const name = String(form.get('name'))
    const r = await api<{ login: string; secret: string }>('/admin/users', { display_name: name, role: newRole, email: form.get('email') })
    setPopup(null)
    setSecret({ who: name, login: r.login, secret: r.secret })
    load()
    return t('admin.users.added', { name })
  })
  const newLogin = (u: User) => a.run(async () => {
    if (PHONE.includes(u.role!)) {
      const pin = String(crypto.getRandomValues(new Uint32Array(1))[0] % 1_000_000).padStart(6, '0')
      await api('/auth/pin-reset', { user_id: u.id, new_pin: pin })
      setSecret({ who: u.display_name, login: 'pin', secret: pin })
      load()
      return t('admin.users.pinReset', { name: u.display_name })
    }
    setSecret({ who: u.display_name, ...await api<{ login: string; secret: string }>(`/admin/users/${u.id}/password`, {}) })
    return t('admin.users.passwordReset', { name: u.display_name })
  })

  const isNew = (u: User) => u.waiting || u.declined // never approved
  const tab = (data ?? []).filter((u) => isNew(u) === unapproved).sort((a, b) => +a.declined - +b.declined) // who waits comes first
  const word = q.trim().toLowerCase()
  const found = tab.filter((u) => (!role || u.role === role) && `${u.display_name}\n${u.email ?? ''}`.toLowerCase().includes(word))
  const pages = Math.max(1, Math.ceil(found.length / PER_PAGE))
  const at = Math.min(page, pages)
  const shown = found.slice((at - 1) * PER_PAGE, at * PER_PAGE)

  const actions = (u: User) => {
    const name = u.display_name
    const button = (key: string, onClick: () => void, cls = 'btn-ghost') => (
      <button className={`btn btn-sm ${cls}`} aria-disabled={a.busy} aria-label={t(`admin.users.${key}User`, { name })} onClick={onClick}>{t(`admin.users.${key}`)}</button>
    )
    return (
      <>
        <div className="flex flex-wrap gap-2">
          {button('edit', () => open({ kind: 'edit', u }))}
          {!u.you && button(u.is_active ? 'turnOff' : 'turnOn', () => change(u, { is_active: !u.is_active }, t(u.is_active ? 'admin.users.turnedOff' : 'admin.users.turnedOn', { name })))}
          {u.you ? button('newPassword', toProfile) // your own: Profile asks for the current one
            : PHONE.includes(u.role!) ? button('newPin', () => newLogin(u)) : u.is_active && button('newPassword', () => newLogin(u))}
          {!u.you && (u.has_work
            ? <button className="btn btn-sm btn-stop" aria-disabled aria-describedby={`why-${u.id}`} aria-label={t('admin.users.deleteUser', { name })}>{t('admin.users.delete')}</button>
            : button('delete', () => open({ kind: 'delete', u }), 'btn-stop'))}
        </div>
        {!u.you && u.has_work && <p id={`why-${u.id}`} className="mt-1 text-sm text-stone-700">{t('admin.users.hasWork')}</p>}
      </>
    )
  }

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 ref={title} tabIndex={-1} className="heading text-2xl font-extrabold">{t('admin.users.title')}</h2>
        <button className="btn btn-primary" onClick={() => { setNewRole(''); open({ kind: 'add' }) }}>{t('admin.users.addButton')}</button>
      </div>
      <p className="text-stone-700">{t('admin.users.oneAdmin')}</p>
      <div role="group" aria-label={t('admin.users.tabs')} className="flex flex-wrap gap-2">
        {([['approved', false], ['unapproved', true]] as const).map(([key, on]) => (
          <button key={key} className="chip" aria-pressed={unapproved === on} onClick={() => show('tab', on ? key : '')}>
            {t(`admin.users.${key}`)} {data && <span className="tabular-nums">{data.filter((u) => isNew(u) === on).length}</span>}
          </button>
        ))}
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-sm font-semibold text-slate-700">{t('admin.users.search')}
          <input type="search" className="field" placeholder={t('ph.searchUsers')} autoComplete="off" value={q} onChange={(e) => search(e.target.value)} /></label>
        {!unapproved && (
          <label className="text-sm font-semibold text-slate-700">{t('admin.users.role')}
            <select className="field" value={role} onChange={(e) => show('role', e.target.value)}>
              <option value="">{t('admin.users.allRoles')}</option>
              {ROLES.map((r) => <option key={r} value={r}>{t(`roles.${r}`)}</option>)}
            </select></label>
        )}
      </div>
      <Alert text={error} />
      {!data && !error && <Skeleton n={6} />}
      {data && <p aria-live="polite" className="text-sm text-stone-700">{t('admin.users.count', { count: found.length })}</p>}
      {data && !found.length && (word || role
        ? <div className="card space-y-3"><p>{t('admin.users.none')}</p><button className="btn btn-ghost btn-sm" onClick={() => { search(''); if (role) show('role', '') }}>{t('admin.users.clear')}</button></div>
        : <p className="card">{t('admin.users.nobody')}</p>)}

      {unapproved && shown.length > 0 && (
        <>
          {shown.some((u) => u.waiting) && <p>{t('admin.users.waitingNote')}</p>}
          <ul className="space-y-3">
            {shown.map((u) => u.declined ? (
              <li key={u.id} className="card flex flex-wrap items-center gap-3">
                <p className="min-w-0 flex-1 basis-60 wrap-anywhere"><b className="block text-lg">{u.display_name}</b>{u.email}</p>
                <p className="flex-1 basis-60 wrap-anywhere"><span className={`${pill} bg-red-100 text-red-900`}>{t('admin.users.isDeclined')}</span>{' '}
                  {t('admin.users.declinedOn', { when: dateTime(u.declined_at!), name: u.declined_by ?? t('websiteRequests.notRecorded') })}</p>
                <button className="btn btn-sm btn-stop" aria-disabled={a.busy} aria-label={t('admin.users.deleteUser', { name: u.display_name })} onClick={() => open({ kind: 'delete', u })}>{t('admin.users.delete')}</button>
              </li>
            ) : (
              <WaitingUser key={u.id} u={u} busy={a.busy}
                           approve={(r) => change(u, { role: r, is_active: true }, t('admin.users.approvedDone', { name: u.display_name }), '', true)}
                           decline={() => change(u, { is_active: false }, t('admin.users.declined', { name: u.display_name }), '', true)} />
            ))}
          </ul>
        </>
      )}
      {!unapproved && shown.length > 0 && (
        // One table: on a small screen each row is a card. The roles keep it a table for screen readers there too.
        <table role="table" aria-label={t('admin.users.title')} className="block w-full text-left lg:table lg:rounded-2xl lg:bg-white lg:shadow-sm">
          <thead role="rowgroup" className="max-lg:sr-only">
            <tr role="row">{['name', 'loginBy', 'role', 'status', 'actions'].map((k) => <th key={k} role="columnheader" className="px-3 py-3 text-sm text-stone-700">{t(`admin.users.${k}`)}</th>)}</tr>
          </thead>
          <tbody role="rowgroup" className="block space-y-3 lg:table-row-group">
            {shown.map((u) => (
              <tr key={u.id} role="row" className="block rounded-2xl border border-stone-200 bg-white p-4 lg:table-row lg:border-0 lg:bg-transparent [&>td]:lg:border-t [&>td]:lg:border-stone-200">
                <td role="cell" className={`${cell} font-bold`}><span>{u.display_name}</span>{u.you && <> <span className={`${pill} bg-brand-100 text-brand-900`}>{t('admin.users.you')}</span></>}</td>
                <td role="cell" className={cell}>{u.email ?? t('admin.users.phoneLogin')}</td>
                <td role="cell" className={cell}>{t(`roles.${u.role}`)}</td>
                <td role="cell" className={cell}>
                  <span className={`${pill} ${u.is_active ? 'bg-emerald-100 text-emerald-900' : 'bg-stone-200 text-stone-800'}`}>{t(u.is_active ? 'admin.users.on' : 'admin.users.off')}</span>
                  {u.locked && <span className="block text-sm">{t('admin.users.locked')}</span>}
                </td>
                <td role="cell" className={`${cell} max-lg:pt-2`}>{actions(u)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {pages > 1 && (
        <nav aria-label={t('admin.users.pages')} className="flex flex-wrap items-center gap-3">
          <button className="btn btn-ghost btn-sm" aria-disabled={at === 1} onClick={() => { if (at > 1) { setPage(at - 1); title.current?.focus() } }}>{t('admin.users.previous')}</button>
          <span>{t('admin.users.page', { page: at, pages })}</span>
          <button className="btn btn-ghost btn-sm" aria-disabled={at === pages} onClick={() => { if (at < pages) { setPage(at + 1); title.current?.focus() } }}>{t('admin.users.next')}</button>
        </nav>
      )}

      {popup?.kind === 'add' && (
        <Popup title={t('admin.users.add')} onClose={() => setPopup(null)}>
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); add(new FormData(e.currentTarget)) }}>
            <label className="block">{t('admin.users.name')}
              <input className="field" name="name" required maxLength={80} placeholder={t('ph.name')} /></label>
            <label className="block">{t('admin.users.role')}
              <select className="field" required value={newRole} onChange={(e) => setNewRole(e.target.value)}>
                <option value="" disabled>{t('admin.users.selectRole')}</option>
                {[...PHONE, ...NEW_WEB].map((r) => <option key={r} value={r}>{t(`roles.${r}`)}</option>)}
              </select></label>
            {newRole && (PHONE.includes(newRole)
              ? <p className="text-stone-700">{t('admin.users.phoneNote')}</p>
              : <label className="block">{t('login.email')}
                  <input className="field" name="email" type="email" required placeholder={t('ph.email')} /></label>)}
            <Alert text={a.err} />
            <div className="flex flex-wrap gap-2">
              <button className="btn btn-primary" aria-disabled={a.busy}>{t('admin.users.addButton')}</button>
              <button type="button" className="btn btn-ghost" onClick={() => setPopup(null)}>{t('admin.cancel')}</button>
            </div>
          </form>
        </Popup>
      )}
      {popup?.kind === 'edit' && (
        <Popup title={t('admin.users.editUser', { name: popup.u.display_name })} onClose={() => setPopup(null)}>
          <form className="space-y-3" onSubmit={(e) => {
            e.preventDefault()
            const { u } = popup, form = new FormData(e.currentTarget), name = String(form.get('display_name')).trim(), to = form.get('role') // no role box for an admin
            change(u, { ...(name !== u.display_name && { display_name: name }), ...(to && to !== u.role && { role: to }) }, t('admin.users.updated', { name }))
          }}>
            <label className="block">{t('admin.users.name')}
              <input className="field" name="display_name" required maxLength={80} pattern=".*\S.*" placeholder={t('ph.name')} defaultValue={popup.u.display_name} /></label>
            {popup.u.role === 'admin' ? <p>{t('admin.users.role')}: <b>{t('roles.admin')}</b></p> : (
              <label className="block">{t('admin.users.role')}
                <select className="field" name="role" defaultValue={popup.u.role!}>
                  {(PHONE.includes(popup.u.role!) ? PHONE : NEW_WEB).map((r) => <option key={r} value={r}>{t(`roles.${r}`)}</option>)}
                </select></label>
            )}
            <Alert text={a.err} />
            <div className="flex flex-wrap gap-2">
              <button className="btn btn-primary" aria-disabled={a.busy}>{t('admin.save')}</button>
              <button type="button" className="btn btn-ghost" onClick={() => setPopup(null)}>{t('admin.cancel')}</button>
            </div>
          </form>
        </Popup>
      )}
      {popup?.kind === 'delete' && (
        <Popup alert title={t('admin.users.deleteSure', { name: popup.u.display_name })} text={t(popup.u.declined ? 'admin.users.deleteDeclined' : 'admin.users.noUndo')} onClose={() => setPopup(null)}>
          <Alert text={a.err} />
          <div className="flex flex-wrap gap-2">
            <button className="btn btn-ghost" onClick={() => setPopup(null)}>{t('admin.cancel')}</button>
            <button className="btn bg-red-700 text-white hover:bg-red-800" aria-disabled={a.busy}
                    onClick={() => change(popup.u, {}, t('admin.users.deleted', { name: popup.u.display_name }), '/delete', true)}>{t('admin.users.delete')}</button>
          </div>
        </Popup>
      )}
      {secret && (
        <Popup title={t('admin.users.once', { name: secret.who })} onClose={() => setSecret(null)}>
          <div className="space-y-2" data-testid="secret">
            <p className="wrap-anywhere">{secret.login === 'pin' ? t('admin.users.pin') : t('admin.users.password', { email: secret.login })}</p>
            <p className="font-mono text-2xl font-bold wrap-anywhere">{secret.secret}</p>
            <button className="btn btn-primary" onClick={() => setSecret(null)}>{t('admin.users.hide')}</button>
          </div>
        </Popup>
      )}
      <Toast msg={a.msg} err={popup ? '' : a.err} onClose={a.clear} />
    </section>
  )
}

'use client'
import { usePathname, useSearchParams } from 'next/navigation'
import { slug } from './pages'

/** The address in parts: /manager/rooms -> ['manager', 'rooms']. */
export const usePath = () => usePathname().split('/').filter(Boolean)

/** Which part of a list is shown (?show=... in the address, so a refresh and the browser's Back keep it), and a way to change it. '' = all. */
export function useShow(): [string, (show: string) => void] {
  return [useSearchParams().get('show') ?? '', (show) => history.pushState(null, '', show ? `?show=${show}` : location.pathname)]
}

/** The open page of a menu, read from the address, and `go` to open another one (the browser's Back works). */
export function usePage<K extends string>(keys: readonly K[]): [K, (key: string, show?: string) => void] {
  const [role, page] = usePath()
  return [keys.find((k) => slug(k) === page) ?? keys[0], (key, show) => {
    history.pushState(null, '', `/${role}/${slug(key)}${show ? `?show=${show}` : ''}`)
    window.scrollTo(0, 0)
  }]
}

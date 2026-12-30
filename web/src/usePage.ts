'use client'
import { usePathname } from 'next/navigation'
import { slug } from './pages'

/** The address in parts: /manager/rooms -> ['manager', 'rooms']. */
export const usePath = () => usePathname().split('/').filter(Boolean)

/** The open page of a menu, read from the address, and `go` to open another one (the browser's Back works). */
export function usePage<K extends string>(keys: readonly K[]): [K, (key: string) => void] {
  const [role, page] = usePath()
  return [keys.find((k) => slug(k) === page) ?? keys[0], (key) => {
    history.pushState(null, '', `/${role}/${slug(key)}`)
    window.scrollTo(0, 0)
  }]
}

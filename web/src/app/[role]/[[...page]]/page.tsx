import Home from '../../login/page'
import { PAGES, slug } from '../../../pages'

// The same app as /login, opened on one page. Only these addresses exist; any other is "not found".
export const dynamicParams = false
export const generateStaticParams = () =>
  Object.entries(PAGES).flatMap(([role, keys]) => [{ role, page: [] as string[] }, ...keys.map((k) => ({ role, page: [slug(k)] }))])

export default function Page() {
  return <Home />
}

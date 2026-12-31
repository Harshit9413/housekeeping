import type { Metadata } from 'next'
import Hotel from '../../Hotel'

export const metadata: Metadata = { title: 'Hotel' }

export default function Page() { return <Hotel /> }

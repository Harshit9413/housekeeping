# Plan: prices, cancellation policy, my booking, extras (hotel website)

Date: 2026-12-28. Nothing is paid on the website; that does not change.

| Step | What the guest or the hotel gets | How |
|---|---|---|
| 1. Settings | Admin sets prices, currency, extras and cancel days | New Admin part "Website prices", saved in `hotels.settings`, audited |
| 2. Prices | Price per night on every room; total in the search and in the form | `GET /website/prices`; `GET /website/free` also gives totals. The server works out the price of a booking |
| 3. Policy | "Free cancellation until <date>" before booking, in the email and in the FAQ | Arrival day minus the hotel's cancel days, saved with the booking |
| 4. My booking | A private link in the email: see the booking, cancel it | Page `/hotel/booking/#<code>`. Only a hash of the code is saved; the code never travels in a web address |
| 4b. Lost link | Menu page My Booking: type the email, get new links by email | Same answer for every address; one email per address in 15 minutes; the first link keeps working |
| 5. Extras | Airport pickup, early check-in | Tick boxes in the form. A request: the front desk confirms it |
| 6. Front desk | Total, extras and "Cancelled by the guest" on each card | A cancelled booking frees its rooms and opens again in the list |
| 7. Check | pytest, web build, browser tests on desktop and phone, live app | |

## Choices the owner can change

- **Prices are samples** until the admin saves real ones, and the website says so.
- Sample cancel rule: free until 2 days before arrival. Later than that the guest must contact the front desk. No fee is invented: the front desk cancels it under "Booked stays".
- A changed price or rule never changes a booking already made. If the price changes while the form is open, the guest sees the new one first.
- "Any room" books the cheapest free type.

## Not in this plan

Online payment, seasonal prices, changing the dates of a booking (cancel and book again), an email after cancelling.

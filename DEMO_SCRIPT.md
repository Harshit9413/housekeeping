# Demo script: one room, from guest leaving to ready (15 minutes)

What the demo shows: the moment a guest leaves, the system gives the room to a cleaner, the cleaner cleans
it on a phone, a supervisor checks it, and the room turns **Ready** for the front desk. No person can mark a
room Ready. Only the system can, and only after every rule is met.

Every step below is also checked by the browser tests (`make e2e`), so the screens and words match the app.

---

## 1. Before the demo (about 5 minutes, alone)

1. **Start from fresh data**, so every room starts the same way (a guest in it, room clean).
   This deletes all data in the app, so do it only on the demo computer:
   ```
   make down
   docker compose down -v
   make up
   make seed
   ```
2. **Copy what `make seed` prints.** It is shown only once:
   - the logins: Manager A, Supervisor A, Front Desk A, Admin A (email + password) and Cleaner A1–A8 (PIN)
   - the **phone link**: `http://localhost:5173/?hotel=...`
3. **Open the app**: `http://localhost:5173`. Managers, supervisors and the front desk log in with email and password.
   Cleaners use the phone link: they tap their name, then type their 6-digit PIN.
4. **Phone size for the cleaner**: in Chrome press F12, then the phone icon (device toolbar), and pick any phone.
   A real phone cannot reach the app: it only listens on this computer.
5. **One person per browser.** A browser holds one login at a time. Either press **Log out** between people,
   or give each person their own Chrome profile and put the windows side by side.
6. Screens update on their own every 10 seconds. After a button, wait up to 10 seconds before you say "see?".

---

## 2. The story (15 minutes)

### Minute 0–2: Manager — a guest checks out
Log in as **Manager A**.
- Show **All rooms**: 50 rooms on 3 floors, and the line *Ready for arriving guests: X of Y rooms*.
- Say: *"In a real hotel this news comes from the booking system (PMS). Here this button stands in for it."*
- Press **Guest checked out** on **room 101** (a VIP room) and on **room 105**.
- Within 10 seconds both cards change to **Vacant · Dirty** and **Given to a cleaner · Cleaner A…**.
  Say: *"Nobody assigned this. The system picked the room's priority and a cleaner with free time."*
- Write down which cleaner got room 101.

### Minute 2–4: Front desk — when will the room be ready?
Log out. Log in as **Front Desk A**.
- Room 101 shows **VIP**, **Given to a cleaner** and **Ready in about N minutes**.
- Point out: the front desk sees the room's state but **never the cleaner's name**.
- On room 105 pick a reason (**Early arrival**) and press **Rush this room**. It shows **Rushed**.
  Say: *"It moves to the top of that cleaner's list."*

### Minute 4–8: Cleaner (phone size) — clean the room
Log out. Open the **phone link**, tap the cleaner who got room 101, type their PIN.
- **My rooms** shows **Next room**, the cleaning type (*Departure clean*), the **VIP** flag and
  **Why first: VIP**, plus *X of Y rooms done today*.
- Open room 101. The checklist is locked until **Start**. Press **Start**.
- Tick only two items and press **Finish**. It is refused: *Tick every Must do item.*
  Say: *"The server checks this too, not just the screen."*
- Tick the rest and **Minibar and supplies restocked**, then **Finish**:
  *Room 101 sent for inspection.*

### Minute 8–11: Supervisor — a bad clean goes back
Log out. Log in as **Supervisor A**.
- **Rooms to inspect** lists room 101. Press **Fail**.
- Say: *"It goes back to the same cleaner, not to someone new."*
- (If time is short, skip the second clean: just say it happens. Otherwise log in as the cleaner again,
  **Start**, tick all, **Finish**.)
- Back as **Supervisor A**: press **Pass** on room 101.

### Minute 11–12: Manager — the room is Ready
Log in as **Manager A**. Room 101 shows **Vacant · Inspected** and **Ready · Cleaner A…**.
- Say: *"Nobody pressed 'Ready'. There is no such button. The system checked: guest gone, cleaning done,
  restock done, no open problem, inspection passed. Only then is it Ready."*
- The *Ready for arriving guests* count went up by one.

### Minute 12–14: Supervisor — a broken room
Log in as **Supervisor A**. Under **Change a room**, find **room 115** (it shows *Clean*).
- Open its choice box: *Needs cleaning, Out of order, Out of service*.
  Say: *"Clean, Inspected and Ready are never on this list."*
- Pick **Out of order**, press **Change**. Within 10 seconds the room shows **Out of order**.
- Its choice box now offers **Back in service (needs cleaning)**. Pick it and press **Change**.
  The room shows **Dirty** and gets a cleaning task:
  a room that was broken must be cleaned and checked again before a guest gets it.

### Minute 14–15: Close
- **Admin A** (optional, 30 seconds): **Setup parts** — users, rooms, readiness rules, the checklist.
  Do not change the readiness rules during the demo.
- What this demo version does **not** do yet: talk to a real booking system (PMS), photos of the cleaned room,
  AI checks, offline use on weak signal, a second language, more than one hotel on screen, stock and laundry,
  staff reports, lost and found.

---

## 3. If something goes wrong

| What you see | What to do |
|---|---|
| A screen did not change after a button | Wait 10 seconds: it updates on its own |
| *Already seeded. Nothing changed.* and no logins | The data is from an earlier run. Do step 1 again (all of it) |
| Login is refused | Check you copied the right line from `make seed`. After wrong PINs a cleaner is locked for 5 minutes: use another cleaner |
| Room 101 is not *Occupied · Clean* at the start | Data from an earlier demo. Do step 1 again |
| *This room cannot change that way now* | Someone or the system already changed it. Wait 10 seconds and look again |
| Nothing opens at `localhost:5173` | Run `make up` and wait a minute; check `http://127.0.0.1:8000/api/v1/health` |

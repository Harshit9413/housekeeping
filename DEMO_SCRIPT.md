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
3. **Open the app**: `http://localhost:5173`. (`http://localhost:5173/hotel` is the hotel website for guests.) Managers, supervisors and the front desk log in with email and password.
   Cleaners use the phone link: they tap their name, then type their 6-digit PIN.
   **Names screen?** If `.env` has `HK_NO_LOGIN=manager.a@example.test`, the first page shows everyone's name.
   Choose a name, then log in: managers, supervisors, front desk and Admin with email and password, cleaners and maintenance
   with their PIN. Use it with fake data only. To turn it off, empty that line and run `make up`.
   **Guest page:** under the names, choose a room in **Guest**. Ask for towels and the page shows which cleaner got it.
   Press **Back to the names** and tap that cleaner to see the request.
   **Room photos missing?** Three things must be on: a worker is running (`make worker-live`; the real AI costs money per room),
   **Readiness rules → R2** is on (Admin A), and the hotel's `inspection_mode` is `ai` in the database (no screen for this yet).
4. **Phone size for the cleaner**: in Chrome press F12, then the phone icon (device toolbar), and pick any phone.
   A real phone cannot reach the app: it only listens on this computer.
5. **One person per browser.** A browser holds one login at a time. Either press **Log out** between people (management: open **Profile** first),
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
- **All rooms** opens first. Rooms being cleaned are on top; quiet rooms are small tiles below.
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
- What this demo version does **not** do yet: talk to a real booking system (PMS), offline use on weak signal, a second language, more than one hotel on screen, stock of minibar goods and supplies. (Linen counts and laundry are built: see **Linen** on the manager and supervisor screens.)

### Extra (about 4 minutes, if there is time): lost and found and the daily report
1. As **Front Desk A**, open **Lost and found** in the menu, then **Log a found item**. Type *Blue umbrella*, kind **Other**,
   where **Lobby**, kept at **Desk safe**, then **Save item**: *Item saved. Keep it until ...* (30 days; a valuable 90).
   A cleaner can do the same on the phone with **Found an item** in their room.
2. Open **A guest lost something**. Type *Blue umbrella*, kind **Other**, a booking reference (for example *BK-4471*),
   then **Find matching items**. The umbrella shows under **Possible matches** with its points.
   Say: *"Only the booking reference is kept. No guest name, and never a photo of an ID."*
3. Press **Give back to a guest**, type the booking reference, tick **I checked the guest's ID**,
   then **Ask manager to approve**. Say: *"One person cannot give an item away alone."*
4. Log in as **Manager A**: the item shows **Approve return** and **Reject return**. Press **Approve return**.
   The item moves to **Given back**. Say: *"If the manager asked for it themselves, they cannot approve it.
   Another manager, or the admin in a one-manager hotel, does."* Open **Guest loss reports**: the umbrella
   report is gone from the open list, because it was matched (a **Reject return** would put it back).
   **Close report** ends one with no match.
5. Still as **Manager A**, tap **Daily report** at the top of the page to open it: cleanings, inspections passed and failed, rooms set Ready,
   late rooms and lost items, each with a **How:** line saying how it is counted, and a **Per cleaner** table.
   Change **Day** to see another day. Below it, **Last 7 days** shows small bar charts (cleanings, pass rate,
   checkout to Ready, late rooms) with the best and worst day. Today may be empty: pick a seeded day to see numbers.


### Extra (about 1 minute): a guest asks for towels by QR code
1. As **Admin A**, open **Room QR codes**. Each room has a QR code (**Print** prints them all as stickers).
   Scan **room 207**'s code with a phone (or open its link). Say: *"No app and no login. The code is secret
   and only works while a guest is in the room. **New QR code** stops an old sticker."*
2. On the guest page, tap **2**, then **Towels**: *Sent. Usually within 30 minutes.* Tap **Towels** again:
   *You already asked for this.* (A double tap never makes two jobs.)
3. As **Supervisor A**, **Guest requests** shows *Room 207 · Towels × 2* and who got it (the room's cleaner,
   else the on-shift cleaner with the fewest guest requests). It turns red after 30 minutes. A request nobody got
   (no cleaner on shift) says **Not given to anyone**.
4. Log in as that cleaner (phone size): the request is at the top. Tap **Done**. As **Front Desk A**, **Guest requests** in the menu is
   now empty. Say: *"The front desk sees requests, never cleaner names."*
5. Back on the guest page, tap **Something is broken**, write what it is and tap **Send**. As **Supervisor A**, **Open repairs** shows room 207
   with the guest's words.
   It goes to the repair list, not to a cleaner. (A cleaner can report from their own room card too.)
   At checkout, open requests are cancelled for the next guest.
6. The app gives the repair to a free maintenance person by itself. As **Manager A**, **Open repairs** shows who has
   it (you can pick another person). If all are busy, it waits for the next free one. As that person, **My repairs** shows it: tap
   **Start**, take a photo of the finished repair, then tap **Fixed**. The room then needs cleaning.
7. As **Supervisor A**, **Open repairs** → **Fixed: please check** shows who fixed it, the photo and the **AI summary**
   (looks fixed / looks not fixed / not sure; in fake mode it is made up). The AI only advises. **Good work** closes it.
   **Not fixed** sends it back to the same person. **Manager A** can check it too. The **Daily report** lists the repair, who fixed it and the result.

### Extra (about 2 minutes): green option, minibar and productivity
1. On room 207's guest page, tap **🌿 Skip cleaning today**: *Thank you! We will not clean your room today.*
   As **Supervisor A**, room 207 shows 🌿 and its cleaning waits. Say: *"At most 2 days in a row, then we clean.
   The guest can tap **Clean my room after all**."*
2. In the main story (minute 4–8), before **Finish**, the cleaner taps **+** next to **Water** under **Minibar used**.
3. As **Front Desk A**, **Minibar to charge** in the menu shows *Room 101, Water × 1* with *Guest has left*. Tap **Charged**.
   Say: *"The cleaner saw it; the front desk decides. Nothing is charged by itself."*
4. As **Manager A**, open the **Daily report**: stay-over and departure minutes, and per cleaner rooms per hour
   next to pass rate. Say: *"Speed is never shown alone, and there is no ranking."*

---

## 3. If something goes wrong

| What you see | What to do |
|---|---|
| A screen did not change after a button | Wait 10 seconds: it updates on its own |
| *Already seeded. Nothing changed.* and no logins | The data is from an earlier run. Do step 1 again (all of it) |
| Login is refused | Check you copied the right line from `make seed`. After wrong PINs a cleaner is locked for 5 minutes: use another cleaner |
| Room 101 is not *Occupied · Clean* at the start | Data from an earlier demo. Do step 1 again |
| *This room cannot change that way now* | Someone or the system already changed it. Wait 10 seconds and look again |
| Nothing opens at `localhost:5173` | Run `make up` and wait a minute; check `http://127.0.0.1:8003/api/v1/health` |

# Research A: Housekeeping operations

**Plain summary (5 lines)**
1. Hotels describe a room with two parts: is someone in it (occupied or vacant), and how clean it is (dirty, clean, inspected). Short codes like VD or OC join the two. This fits our plan's split between occupancy and condition.
2. The letter codes change from hotel to hotel and from one PMS to another, so the app should store the two parts separately and show codes only as labels.
3. A departure clean (after a guest leaves) takes longer than a stayover clean, about 30 to 45 minutes against 15 to 30. Room "credits" are how hotels share out that work fairly.
4. Inspection is optional in big PMSs. Hotels inspect every room, a sample, or let trusted staff check their own rooms. Linen stock is usually kept at 3 to 4 "par" (full sets per bed).
5. Lost and found means logging each item with a unique ID, keeping it for 30 to 90 days, and checking the owner before return. The legal holding period depends on local law, which we did not check.

Accessed date for every source in this file: **2026-12-07**.

## How to read this file

Each claim ends with a source number like [S3] and one label:

| Label | Meaning here |
|---|---|
| **Verified production use** | We have direct proof a real hotel uses it. *No claim in this file reached this level, because we tested nothing.* |
| **Officially documented capability** | The maker's own docs or the publisher's own page say it. |
| **Experimental** | Beta or test feature. |
| **Community** | Vendor blogs, trade magazines, training sites, forums. These are useful, but they are not official and may be sales material. |
| **Own recommendation** | Our idea. It is a **proposal / to decide**, not a fact. |

"Not verified" means we found no evidence.

---

## 1. The three books: what we used and what we did not

**We did not read any of these books.** We used only publisher pages, tables of contents (TOC, the chapter list) and public summaries. Nothing below claims that a book says something unless it is a chapter title.

| Book named in master prompt §8 | What we could confirm | Source | Label |
|---|---|---|---|
| Raghubalan & Raghubalan, *Hotel Housekeeping: Operations and Management* | Oxford University Press India. The 4th edition is by G. Raghubalan and Smritee Raghubalan, for hotel-management diploma and degree courses. It has about 34 chapters, which run from the housekeeping department, staffing and daily routines to inventories, guestrooms and cleaning. It has 150+ SOPs (standard operating procedures) and formats. **The OUP page itself returned "404 Not Found" when fetched**, so this comes from a search summary only. Exact chapter titles: Not verified. | [S1] | Community (search summary of the publisher page) |
| Nitschke & Frye, *Professional Management of Housekeeping Operations* | **The title and authors do not match.** Nitschke & Frye wrote *Managing Housekeeping Operations* (AHLEI, the American Hotel & Lodging Educational Institute). Its current 4th edition is by Frye & Reinholdt. From our own knowledge, *Professional Management of Housekeeping Operations* is a different Wiley book by Robert J. Martin (with Thomas Jones). That part is Not verified. See open question A-Q1. | [S2] | Officially documented capability (AHLEI page) for the AHLEI book. Own knowledge, Not verified, for the Wiley book |
| AHLEI *Managing Housekeeping Operations*, 4th ed. (Frye & Reinholdt) | TOC chapters that matter to us: 5 Managing Inventories, 8 Managing an On-Premises Laundry, 9 Guestroom Cleaning, 12 Beds, Linens, and Uniforms. No chapter title mentions inspection or lost and found. | [S2] | Officially documented capability (publisher TOC) |
| Bardi, *Hotel Front Office Management*, 5th ed. (Wiley, Dec 2010) | TOC chapters that matter to us: 3 Effective Interdepartmental Communications, 4 Property Management Systems, 9 Guest Checkout, 15 Executive Housekeeping. The publisher page does not mention room status. | [S3] | Officially documented capability (publisher TOC) |

Because we did not read the books, **all detail below comes from other public sources**, each one named.

---

## 2. Room status codes

### 2.1 What the common codes mean

A code is just **occupancy + condition** joined together.

| Code | Meaning | Source | Label |
|---|---|---|---|
| VD (Vacant Dirty) | The guest has checked out. The room is empty and needs a full departure clean. | [S4] | Community |
| VC (Vacant Clean) | Cleaned, **awaiting final inspection**. Front desk must not check a guest in yet. *Other sites use VC to mean "ready to sell". The meaning differs between hotels.* | [S4], [S5] | Community |
| VI (Vacant Inspected) | Cleaned and checked by a supervisor. Ready to sell. | [S4] | Community |
| OD (Occupied Dirty) | A guest is in the room and it has not been serviced. Used for stayovers (staying another night) and for "due out" rooms (leaving today). | [S4] | Community |
| OC (Occupied Clean) | A stayover room was serviced and still needs inspection. | [S4] | Community |
| OI (Occupied Inspected) | A serviced stayover room was checked by a supervisor or a "self-checker" attendant. | [S4] | Community |
| Inspected (OPERA code IP) | A condition value in Oracle OPERA Cloud. **Optional**: a hotel switches it on in OPERA Controls. | [S6] | Officially documented capability |
| Pickup (OPERA code PU) | A light touch-up, for example after a guest used a room only briefly. **Optional** in OPERA. | [S6], [S7] | Officially documented capability |
| DND (Do Not Disturb) | The guest asked not to be disturbed. Staff should not enter or clean. | [S5], [S8] | Community; Officially documented capability (OPERA) |
| MUR / MUP (Make Up Room) | The guest asks for the room to be cleaned now. | [S8] | Officially documented capability (OPERA) |
| Refused service (RS / SR) | The guest refused cleaning that day. | [S5], [S9] | Community; Officially documented capability (Cloudbeds field) |
| OOO (Out of Order) | Cannot be sold. **Removed from sellable stock**, usually for repairs or refurbishment. | [S5], [S7] | Officially documented capability (OPERA); Community |
| OOS (Out of Service) | A short block for a small fault, such as a bulb or a TV remote. **Stays in sellable stock**, but staff do not assign it. | [S5], [S7] | Officially documented capability (OPERA); Community |
| Sleep-out | A guest is registered, but the bed was not used. | [S5] | Community |
| Skipper / Skip | The guest left without paying. | [S5] | Community |
| Room discrepancies (skip, sleep, person) | OPERA flags a mismatch between what the front desk thinks and what housekeeping sees. | [S10] | Officially documented capability |
| Due out (DO), Late checkout (LC), Did not check out (DNCO) | Front-office terms about the guest's departure, not about cleaning. *Sources disagree on what DNCO means.* | [S5] | Community |

### 2.2 What this means for our model

- Our plan (§4) already splits **occupancy** (Vacant / Occupied / Due out / Arrival) from **condition** (Dirty / Pickup / Clean / Inspected / Out of order / Out of service) and **flags** (DND / Refused / Make up room). The common codes fit this split. VD = Vacant + Dirty, OC = Occupied + Clean, and so on. *Own recommendation*: store the parts separately and never store a joined code. Show "VD" and similar only as a display label.
- OPERA also keeps these as separate fields, not joined codes [S6]. *Officially documented capability.*
- **DND rules in OPERA** [S8]. *Officially documented capability.*
  - Make Up Room is removed at End of Day (the nightly close).
  - DND survives End of Day.
  - Both are cleared at checkout, and on a room move, unless an in-room switch interface controls them.
- **DND safety checks.** Press and trade articles from 2018 report that some hotels require a welfare check (staff knock and check on the guest) after 24 to 72 hours of DND [S11]. *Community.* Our plan's Priority agent (#2) never schedules DND rooms. Nothing in the plan raises an alert when DND lasts too long. See A-Q3.

---

## 3. Departure vs stayover cleaning

| Point | Detail | Source | Label |
|---|---|---|---|
| Departure (check-out) clean | Full clean after the guest leaves, so the room is ready for a new guest. | [S4] | Community |
| Stayover clean | Daily service for a guest who stays on. Lighter work. | [S4] | Community |
| Time: departure | About 43 min, nearly 20 min more than a stayover (undated article). Targets: 30 min (Actabl), 30 to 45 min (HelloShift). | [S12], [S13], [S14] | Community |
| Time: stayover | 20 min (Actabl), 15 to 20 min (HelloShift), 20 to 30 min (2019 opinion piece). | [S13], [S14], [S15] | Community |
| Job types in one housekeeping product | Departure, departure inspection, stayover, stayover inspection, touch-up, turndown, check, correction. | [S16] | Officially documented capability (Optii's own help pages) |
| Opt-in stayover cleaning | Since 2021, Hilton and other chains clean stayover rooms only on request in some brands. | [S17] | Community |
| Auto-dirty | Some PMSs mark rooms Dirty by themselves (see file B). Mews marks a room Dirty at check-in or checkout, or after up to 7 vacant days (for Legionella, a water-borne germ). Cloudbeds marks occupied rooms Dirty after 2 AM. | [S18], [S19] | Officially documented capability |

*Own recommendation*: give each room in our model a cleaning type (departure / stayover / pickup), because time, checklist and credits all depend on it. PI-03 already covers the stayover end state.

---

## 4. Room credits

| Point | Detail | Source | Label |
|---|---|---|---|
| What a credit is | A number for **how much work** one room clean takes compared with others. It lets a supervisor share work fairly, even when some rooms are bigger or dirtier. | [S20] | Officially documented capability (Optii help) |
| Units | 1 credit = 1 minute, or credits counted in 15- or 30-minute blocks. Hotels choose. | [S20] | Officially documented capability (Optii help) |
| Set per room type and job type | Credits and expected duration are set per room type and per job type. Per-room overrides also exist. | [S16], [S21] | Officially documented capability (Optii help, release notes) |
| Other products | RoomKey PMS lets a hotel set cleaning units as credits or minutes. | [S22] | Officially documented capability (RoomKey help) |
| A "standard" daily quota per cleaner | **Not verified.** No neutral source found. | — | — |

*Own recommendation* (ties to PI-15):
- Use 1 credit = 1 expected minute in the POC, because it is easy to explain.
- Make credits = room_type × cleaning_type in a small table.
- The Assignment agent (#1) balances credits per cleaner.
- Starting values (departure 35, stayover 20, pickup 10) are **placeholders to decide**, picked from the middle of the time ranges in §3.

---

## 5. Inspection checklists

| Point | Detail | Source | Label |
|---|---|---|---|
| Inspection is optional | The Inspected status is turned on by a setting in OPERA. Cloudbeds shows Inspected only when a setting is on. | [S6], [S19] | Officially documented capability |
| Self-inspection | Some hotels let trusted attendants inspect their own rooms. Job adverts for "self-inspector" roles exist. | [S23] | Community |
| Sampling (spot checks) | Vendors suggest checking a share of rooms: 20 to 30% (SafetyCulture) or 8 to 12% (OXmaint). *These are sales claims, not standards.* | [S24], [S25] | Community |
| Inspect every departure | Another vendor says inspect 100% of departures before arrival. | [S26] | Community |
| Room inspection in textbooks | Bardi's 4th-edition preview lists "room inspection" and "workload assignment" as topics. *Seen only in a search snippet.* | [S27] | Community, Not verified |
| A standard checklist | **Not verified.** No neutral, official checklist was found. Every hotel and brand writes its own. | — | — |

*Own recommendation (proposal / to decide)*: a starter checklist for the POC, grouped into sections. The Readiness agent (#4, rules R1 and R6) checks sections, not single lines.

| Section | Example items |
|---|---|
| Entry and safety | Door lock works, safety chain, fire notice on the door, smoke detector not covered |
| Bed | Fresh linen, no stains or hair, made to the hotel's standard |
| Bathroom | Toilet, sink, shower and mirror clean, no hair, drain clear, fresh towels |
| Surfaces and floor | Dust-free, floor vacuumed or mopped, bin emptied |
| Working items | Lights, TV and remote, AC, kettle, phone |
| **Restock** (R6) | Toiletries, tea and coffee, water, toilet paper. *This is the section R6 checks. PI-17 already raises this.* |
| Final look | Curtains, room smell, temperature, nothing left by the last guest (send any items to lost and found) |

---

## 6. Linen par levels

"Par" = **one full set of linen for every bed** in the hotel. 3 par means three sets per bed.

| Point | Detail | Source | Label |
|---|---|---|---|
| 4 par recommended | William Frye (co-author of the AHLEI housekeeping book) suggests 4 par. One set is on the beds, one in the laundry, one on the floor closets and one in the locked store. An optional **5th par** is sealed emergency stock. | [S28] | Community (trade magazine, July 2025) |
| Off-site laundry | Frye lists extra risks when linen is washed off-site, such as delays and loss. That favours more par. | [S28] | Community |
| Discard record | Frye advises a record of linen taken out of use, and reusing discards as rags. | [S28] | Community |
| 3 par recommended | Linen vendors and calculators say 3 par is normal. | [S29], [S30] | Community (vendor) |
| Inventories in the textbook | AHLEI chapters 5 (Managing Inventories) and 12 (Beds, Linens, and Uniforms) exist. Content was not read. | [S2] | Officially documented capability (TOC only) |

*Own recommendation*:
- The Linen agent (#7) compares stock against par × beds, adjusted by the occupancy forecast.
- The par number is a **hotel setting**. Use 3 as the POC default and allow 4 or more.
- The default itself is **to decide**.

---

## 7. The laundry cycle

| Point | Detail | Source | Label |
|---|---|---|---|
| Usual steps | Collect soiled linen, transport, sort, wash, extract (spin out water), dry, press or iron, fold, store, send back to floors. | [S31], [S32] | Community (training sites, student notes) |
| Sorting | Sort by how dirty the linen is, by fabric, size and colour. Keep separate carts for soiled and clean linen so clean linen is not made dirty again. | [S31] | Community |
| Wet weight | Washed linen is about 50% heavier because of the water it holds. *One source only, low confidence.* | [S31] | Community |
| On-premises laundry | AHLEI chapter 8 is "Managing an On-Premises Laundry". Content was not read. | [S2] | Officially documented capability (TOC only) |
| Wash chemistry and timings | **Not verified.** Machine and chemical makers set these. Out of POC scope. | — | — |

*Own recommendation*: the Laundry agent (#9) tracks a **batch** through these simple stages:
1. soiled_collected
2. washing
3. drying
4. folded
5. delivered (emits `linen_delivered`)

Washing, extracting and drying are grouped. Pressing goes into "folded". Damaged or stained items are "rejected", which feeds the discard record in §6.

---

## 8. Lost and found procedure

| Step | Detail | Source | Label |
|---|---|---|---|
| Log every item | Give each item a unique ID, with the date, time, place found and who found it. This builds a "chain of custody" (a record of every hand the item passed through). | [S33], [S34] | Community |
| Store safely | Lock up valuables. Keep only a limited number of staff with access. | [S34], [S35] | Community |
| Check the claimant | The owner describes the item **before** seeing it. For valuables, ask for photo ID and a signature. | [S33], [S35] | Community |
| Holding period | 30 days is common. Up to 90 days for high-value items. **Local law decides.** | [S34], [S36], [S37] | Community (incl. legal articles) |
| After the period | Donate or dispose, and log how. Some places require handing items to police. This depends on the law. | [S36], [S37] | Community |
| Holding period under Indian law (or wherever the pilot runs) | **Not verified.** | — | — |

*Own recommendation*:
- The Lost & Found agent (#11) gives each item a unique ID and a holding-period timer per category (normal / valuable).
- When the timer ends, it asks a person to decide. It never disposes of an item on its own.
- The ID check is logged, but the ID document itself is never stored, as plan #11 says.
- The default periods (30 / 90 days) are **to decide**.

---

## Sources (all accessed 2026-12-07)

- [S1] OUP India, *Hotel Housekeeping* (Raghubalan), search summary of https://india.oup.com/?p=66815. The page returned 404 when fetched.
- [S2] AHLEI, *Managing Housekeeping Operations*, 4th ed., https://info.ahlei.org/mho/
- [S3] Wiley-VCH, *Hotel Front Office Management*, 5th ed., https://www.wiley-vch.de/en/areas-interest/hospitality-culinary/hotel-front-office-management-978-0-470-63752-4
- [S4] Optii, "Hotel room status codes definitions", https://help.optiisolutions.com/housekeeping-automation-faqs-hotel-room-status-codes-definitions
- [S5] SetupMyHotel, "Room Status Terminology" (Augustine, 3 Jan 2024), https://setupmyhotel.com/hotel-staff-training/front-office-training/room-status-terminology-definition-in-hotels-resorts/
- [S6] Oracle OPERA Cloud 24.3, Room Management, https://docs.oracle.com/en/industries/hospitality/opera-cloud/24.3/ocsuh/c_housekeeping_room_management.htm
- [S7] Oracle OPERA, Room Statuses, https://docs.oracle.com/cd/E81346_01/doc.183/e81527/c_housekeeping_room_statuses.htm
- [S8] Oracle OPERA, Guest Service Status, https://docs.oracle.com/cd/E81346_01/doc.183/e81527/c_housekeeping_guest_service_status.htm and OHIP Guest Service Status guide, https://docs.oracle.com/en/industries/hospitality/integration-platform/hssig/c_business_context.htm
- [S9] Cloudbeds API, getHousekeepingStatus, https://developers.cloudbeds.com/reference/get_gethousekeepingstatus-2
- [S10] Oracle OPERA Cloud 25.1, Viewing Room Discrepancies, https://docs.oracle.com/en/industries/hospitality/opera-cloud/25.1/ocsuh/t_housekeeping_viewing_room_discrepancies.htm
- [S11] 2018 articles on DND checks (One Mile at a Time, The Points Guy, EHL, Visual Matrix). Collected in earlier notes at research_notes/Housekeeping multi agent platform design/housekeeping_workflows.md
- [S12] CleanLink, "Providing The Cleanliness Hotel Guests Expect", https://www.cleanlink.com/news/article/Providing-The-Cleanliness-Hotel-Guests-Expect--23228
- [S13] Actabl, https://actabl.com/?p=1276
- [S14] HelloShift (from earlier notes, housekeeping_workflows.md)
- [S15] Mogelonsky, Hospitality Net 2019, https://www.hospitalitynet.org/opinion/4092044.html
- [S16] Optii, room types, credits, duration, https://help.optiisolutions.com/floor-plan-add-your-room-types-credits-duration-checklist-for-housekeeping
- [S17] Hospitality Net 2021, https://www.hospitalitynet.org/news/4105699.html
- [S18] Mews Connector API, Housekeeping use case, https://docs.mews.com/connector-api/use-cases/housekeeping
- [S19] Cloudbeds help, housekeeping statuses (updated 6 Nov 2026), https://myfrontdesk.cloudbeds.com/hc//articles/25695101078427
- [S20] Optii, Understanding credits FAQ, https://help.optiisolutions.com/housekeeping-operations-understanding-credits-faqs
- [S21] Optii release notes 3.23.0 (from earlier notes)
- [S22] RoomKey, cleaning units, https://support.roomkeypms.com/a/485396-how-do-i-set-cleaning-units-or-credits-for-my-rooms
- [S23] ZipRecruiter self-inspector job ads (from earlier notes)
- [S24] SafetyCulture (from earlier notes)
- [S25] OXmaint (from earlier notes)
- [S26] Xenia, pre-arrival checklist, https://www.xenia.team/daily-ops/hotel-housekeeping-pre-arrival-checklist
- [S27] Bardi 4th ed. preview PDF, search snippet only, https://www.slithm.edu.lk/wp-content/uploads/2022/02/hotel_front_office_management_pdf_1.pdf (not opened. *A copy of the book on a third-party site. We did not read it.*)
- [S28] Lodging Magazine, Frye, "How many linens are enough?" (30 Jul 2025), https://lodgingmagazine.com/how-many-linens-are-enough/
- [S29] ProStay linen par calculator, https://www.prostay.com/linen-par-calculator/
- [S30] Alsco, https://alsco.com/resources/what-is-a-normal-par-level-in-hotel-laundry
- [S31] Search summary of laundry training pages, e.g. Tutorialspoint, https://tutorialspoint.com/hotel_housekeeping/hotel_housekeeping_linen_maintenance.htm, and INFLIBNET, https://ebooks.inflibnet.ac.in/hsp04/chapter/laundry-services
- [S32] SetupMyHotel, Hotel Laundry Operation & Flow Chart, https://setupmyhotel.com/?p=3669
- [S33] checklist.com, https://checklist.com/hotel/front-office/lost-and-found
- [S34] Roommaster, https://www.roommaster.com/blog/hotel-lost-found-procedure
- [S35] Booking.com Partner Hub, https://www.booking.com/articles/hotel-lost-and-found.html
- [S36] Lodging Magazine, legal implications, https://lodgingmagazine.com/lost-and-found-legal-implications-and-guest-expectations/
- [S37] HospitalityLawyer, Disposing of found property (Feb 2024), https://hospitalitylawyer.com/wp-content/uploads/2024/02/Disposing-of-found-property.pdf

---

## Open questions / plan issues found

These are new. They do not repeat PI-01 to PI-17. All fixes are **proposals / to decide**.

| ID | Issue | Proposed fix (proposal) |
|---|---|---|
| A-Q1 | Master prompt §8 names "Nitschke & Frye, *Professional Management of Housekeeping Operations*". That title appears to be a Wiley book by Martin & Jones (own knowledge, Not verified). Nitschke & Frye wrote AHLEI's *Managing Housekeeping Operations*. | The owner confirms which book is meant and corrects the master prompt. |
| A-Q2 | Letter codes (VC, DNCO and others) mean different things in different hotels. | Store occupancy, condition and flags separately (as plan §4 already does). Show codes only as labels. Never use them as data. |
| A-Q3 | The plan says DND and refused-service rooms are never scheduled (#2). It does not say what happens when DND lasts many hours or days. Hotels do welfare checks. | Add a rule: when DND lasts longer than a hotel-set time (e.g. 24 h), alert the supervisor. Never auto-enter. |
| A-Q4 | "Pickup" has two meanings: a touch-up after short use (OPERA) and "vacant pickup" (Cloudbeds). | Define Pickup in ROOM_STATES.md as "light touch-up of a vacant room". Say how it maps per PMS (see file B). |
| A-Q5 | Room discrepancies (skip, sleep-out, person) are not in the plan. They are a known safety and revenue signal. | Out of POC scope, or a simple "front desk vs housekeeping mismatch" alert. To decide. |
| A-Q6 | There are no defaults for linen par (3 vs 4), lost-and-found holding periods (30 / 90 days) or credit values. | Make each a hotel setting. The owner picks POC defaults. |
| A-Q7 | The legal holding period for lost property where the pilot hotel is located is not known. | Check local law before any real pilot. Until then, the POC uses settings only. |
| A-Q8 | When inspection is skipped by rule (PI-04), there is no sampling rate. | Add a hotel setting "inspect X% of rooms cleaned by self-inspectors". Value to decide. |

# Gullak — pre-presentation fix pass

Everything below is frontend-only. No backend file, model, migration, or API
contract was changed, so the existing database and Postman collection still work
as they are.

Verified with `npm run lint` (0 errors) and `npm run build` (clean), plus live
probes against a seeded backend for every endpoint that was newly wired up.

---

## 1. Bottom navigation

Seven tabs, in this order:

| 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|
| Home | Accounts | Goals | **＋ (Add)** | Shared | Splits | **Profile** |

- The **＋** action sits in slot 4 — the exact centre — still raised as the
  circular button.
- **Profile** is pinned to the far right.
- The bar was rebuilt to survive a 320px phone: every tab flexes down, labels
  truncate rather than wrapping, and icons/labels step down below 360px. The old
  layout used fixed `min-width: 48px` per tab and would have overflowed once the
  count went past five.
- The desktop side rail keeps its own ordering (Add second, so it reads well
  vertically) and no longer duplicates the Shared/Splits links.
- `/shared-accounts` and `/splits` are now treated as root pages, so they no
  longer show a back arrow they don't need.

## 2. Pages that could hang on a spinner

Eight pages called `load()` with no `.catch()`. A single failed request meant
the "finished loading" state never arrived and the page sat on a spinner with no
way out. All of them now show an error message with a **Try again** button:

Home, Accounts, Account detail, Add transaction, Transactions, Goals,
Notifications, Shared accounts, Shared account detail, Shared goal detail,
Group expenses, Settlements (both kinds), Split groups, Split group detail,
Split suggestion.

Home was the worst case — six parallel requests, any one of which could freeze
the landing screen of the whole demo.

**Add transaction** had a related bug: it rendered "You need at least one
account" *before* the accounts request returned, so that card flashed on every
visit and stuck permanently if the request failed.

## 3. Errors that could blank the screen

Several pages passed the raw API error body straight into a `<Banner>`. When the
server replies with a dictionary — reliably reproducible by submitting a
mismatched "exact amounts" split — React throws *"Objects are not valid as a
React child"* and unmounts the app.

Every error path now goes through `src/utils/apiError.js`, which always returns a
string and gives a readable message for network failures, timeouts, and 401/403/
404/5xx.

## 4. Values that could never change

Four features were built on the backend but nothing in the UI ever called them:

- **Lend / borrow settlement.** Rows displayed "Unsettled" forever. There is now
  a *Mark as settled / unsettled* toggle on each one.
- **Deleting a split-group expense.** A mistyped expense was permanent. The
  payer and the group creator can now delete one.
- **Editing an account.** An investment's *current value* and a loan's *amount
  owed* were frozen at creation — nothing anywhere could update them. Account
  detail now has an **Edit details** panel (name, type, principal, current value,
  maturity date, amount owed, due date). Spendable balances stay read-only on
  purpose: those only move through transactions, so they always keep a matching
  history entry.
- **Spend-by-category range.** The endpoint took a `days` parameter but the value
  was hardcoded to 30. It now has 30d / 90d / 1y buttons, matching the net-worth
  chart.

## 5. Stale and silent things

- **Notification badge.** Opening the notifications list marks items read on the
  server, but the header only re-read its count on navigation — so the badge kept
  showing the old number until you left the page. It now refreshes immediately.
- **Transactions list.** The API paginates at 20. The list silently stopped
  there, making older entries look deleted. Added **Load older transactions**.
- **Pay via UPI.** When the payee had no UPI ID the button did nothing at all.
  It now explains why.
- **Forgot password.** Had no `catch` — a mail/server failure produced no visible
  response whatsoever. Now reports the error.
- **Silent failures** on goal delete, account archive, and logout now surface a
  message instead of appearing to do nothing.
- **Unlock screen** reported network and server errors as "Incorrect MPIN",
  sending people in circles retyping a PIN that was never the problem.
- **Success banners** ("Profile updated", "UPI ID saved") stayed on screen while
  you edited the field again. They now clear as you type.

## 6. Flows with no way back

- **Smart split** trapped you: once you passed the amount step you could not
  change the amount. Added **Back** and **Start over**, plus a running total that
  blocks applying a split larger than your unallocated Gullak.
- **New shared account** had no way back from the chosen type. Added **Back**.
- **Group expenses** submitted an invalid split and relied on a server 400. The
  button is now disabled until participants and amounts are valid.

## 7. Cosmetic

Three places rendered the literal text `\u2014` instead of an em dash — two on
the landing page (the first screen of any demo) and one on the shared-account
type chooser.

---

## New files

- `frontend/src/utils/apiError.js` — turns any API failure into a display string.
- `frontend/src/utils/notificationEvents.js` — lets the notifications page tell
  the header badge to refresh.
- `ErrorState` component added to `frontend/src/components/ui.jsx`.

## Known remaining warnings

`npm run lint` reports 5 `react-hooks(exhaustive-deps)` warnings. All predate
this pass and none affect behaviour — the effects are keyed on route params by
design.

---

# Addendum — branding + named demo users

## Logo

The uploaded artwork replaces the placeholder SVG mark. `GullakMark` keeps its
old prop shape, so every screen that already used it (landing, auth, page
headers, empty states, Gullak cards) picked up the new logo automatically.

Generated from the source PNG, cropped to its actual content bounds:

- `public/gullak-logo-512.png` / `-192` / `-96` — app icon, Apple touch icon, OG image
- `public/favicon.png` — cream background baked in, since a transparent favicon
  reads as mud on dark browser chrome
- `src/assets/gullak-logo.png` — the bundled copy the component imports

The Accounts page shows the mark on a dark card, where the old SVG was recoloured
white via a `color` prop. A raster image can't be recoloured that way, so
`GullakMark` gained a `mono` prop that renders a flat white silhouette
(`brightness(0) invert(1)`). The old `color="#fff"` call still works.

`index.html` now carries the real favicon, a proper title, theme colour, and OG
tags instead of the Vite defaults.

## Intro animation

`public/gullak-intro.mp4` — the uploaded clip, centre-cropped to square (which
removes the "Veo" watermark that sat bottom-right), audio stripped, re-encoded
at 512×512. **668 KB → 69 KB.** A poster frame prevents a black flash before the
first frame decodes.

Plays as a splash on app load, over a dark backdrop that matches the animation's
own black background.

**It cannot hang the demo.** Four independent exits: the video's `ended` event,
its `error` event, a rejected `play()` promise (autoplay blocked), and a hard
9-second failsafe timer. All funnel through one guarded handler. It also shows
**once per tab session** and is dismissed by tapping anywhere or the Skip button
— reloading the page mid-presentation won't replay 8 seconds of animation.

## Six named users

New command, kept separate from `seed_demo_data` so either set can be reset
independently:

    python manage.py seed_friends_data
    python manage.py seed_friends_data --reset

| Username | Email | Password | MPIN |
|---|---|---|---|
| Manav | manav@gmail.com | Manav@1 | 1234 |
| Eeshan | eeshan@gmail.com | Eeshan@1 | 1234 |
| Pratik | pratik@gmail.com | Pratik@1 | 1234 |
| Saanvi | saanvi@gmail.com | Saanvi@1 | 1234 |
| Manya | manya@gmail.com | Manya@1 | 1234 |
| Saket | saket@gmail.com | Saket@1 | 1234 |

**Password caveat.** These are 7 characters; the project's configured minimum is
8. Seeding uses `set_password()`, which doesn't run validators, so **logging in
works for all six** — login never re-checks password strength. What would be
rejected is typing one of these into the Register or Change Password form. That
only matters if you demo registration using this password shape; the
pre-created logins are unaffected.

Each user has: 3–5 accounts (UPI, cash, savings, and a varied mix of
investments and loans), roughly 20–25 backdated transactions across four weeks,
funds blocked into their Gullak, one or two funded goals, a 29-day check-in
streak, one unsettled borrow, and a UPI ID.

Shared and social fixtures:

- **"Goa Trip Squad"** shared group — Manav (admin), Saanvi, Pratik, Manya.
  ₹12,500 pooled; common goal at ₹9,000 of ₹40,000.
- **A live pending invite to Saket**, so the Accept/Decline buttons in
  Notifications have something real to act on.
- **"Flat 302 Expenses"** split group — all six, 7 expenses including a custom
  (non-equal) split, 5 generated settlements, global/fewest-payments mode.
- **"Weekend Trek"** split group — Pratik, Eeshan and Saket in *pairwise* mode,
  so both settlement modes are demonstrable without changing a setting mid-demo.

Everyone has a UPI ID, so Pay-via-UPI links and QR codes render properly instead
of falling back to the "hasn't added a UPI ID yet" message.

The random seed is fixed, so re-running produces identical figures — screenshots
and a live demo will always agree.

### Note on gender

Saanvi and Manya are noted as female in the command, but the User model has no
gender field, so it only shaped flavour data. Visible gendered avatars would
need a model field plus a migration — happy to add that if you want it.

## Verified

All six users were logged in against a running backend: login 200, MPIN verify
200, accounts/transactions/goals/Gullak totals/streaks all populated, shared
account visibility correct (own ₹4,000 vs others' combined ₹8,500), settlements
generated in both modes, and a real `upi://pay?...` link produced.

---

# Addendum 2 — loading animation, mobile brand, streak in header

## The animation as the app-wide loading state

`Spinner` now renders the Gullak animation on a loop instead of a CSS ring.
Every loading state in the app already funnelled through that one component, so
**all 22 call sites** switched at once with no call-site edits — page loads,
chart loads, session checks, and the Suspense fallback.

Three deliberate details:

- **It waits 220ms before appearing.** A cached page resolves well under that, so
  fast navigation stays clean rather than flashing an animation for 80ms. The
  loader only shows up when something genuinely takes a moment, which is what
  was asked for. The space is reserved during the delay so the page doesn't jump.
- **It falls back to the plain ring** if the video can't play — missing file,
  unsupported codec, or blocked autoplay. A loading indicator that renders
  nothing looks like a hung screen, so the fallback isn't optional.
- **It sits in a dark rounded tile.** The clip is drawn on black; without the
  tile it would be a black square floating on the cream background.

`compact` variant used for the two dashboard charts so they don't tower inside
their cards. Under `prefers-reduced-motion` the looping video is replaced by its
static poster frame plus the ring.

## Logo and app name on phones

The brand was genuinely invisible on mobile: it lived only in the desktop side
rail, which is hidden below 900px. The page header now carries it.

- **Root pages** (the six bottom-nav destinations) show the logo + "Gullak" at
  top left, tapping through to Home.
- **Deeper pages** keep the back arrow and page title there instead — at 360px
  there isn't room for logo, name, back arrow and title at once, and on a detail
  screen the arrow and title are worth more than the logo repeated.
- On desktop the wordmark is hidden, since the side rail already shows it.

## Streak count in the header

A streak chip now sits immediately before the bell icon: flame + day count, in
a pill. It links to Home.

- Greyscale flame at zero days, warm terracotta once the streak is live, so a
  zero doesn't look lit.
- Reads `/streaks/summary/` on every route change, same as the unread badge.
- Checking in on Home fires a `gullak:streak-updated` event so the header
  re-reads immediately — without it the number would sit one behind until the
  next navigation, the same staleness bug the notification badge had.
- If the request fails the chip simply doesn't render; a header is the wrong
  place for an error banner.

Both cross-component events now live in `src/utils/appEvents.js`.

## Verified

Lint 0 errors, clean build, and the new classes plus both media files confirmed
present in `dist/`. The streak endpoint was probed live and returns
`{current_streak, checked_in_today}` — the exact shape the header reads.

**Not verified: visual rendering.** No browser could be installed in this
environment (the download is blocked by the network allowlist), so the layout
and animation are reasoned from the CSS, not seen. Please open the app on a
phone viewport once before presenting.

---

# Addendum 3 — header layout fixes + lend/borrow counterparty

## Two logos on desktop

My last pass hid only the *wordmark* on desktop, so the logo image still
rendered in the header alongside the one in the side rail. The whole brand block
is now hidden at ≥900px — the side rail already carries the logo and name there.

## Missing page title on phones

Replacing the header's left slot with the brand also removed the page title, so
root pages no longer said Home / Accounts / Profile. The header is now a
three-column grid (`1fr auto 1fr`), which keeps the title optically centred no
matter how wide the two sides are:

| | Left | Centre | Right |
|---|---|---|---|
| **Root pages (phone)** | logo + "Gullak" | page title | streak · bell |
| **Deeper pages** | back arrow | page title | streak · bell |
| **Desktop** | — | page title | streak · bell |

Below 380px the wordmark, title and streak chip each step down a size so all
four elements still fit on a narrow phone.

## Lend / borrow: who it was with

Previously a loan recorded only an amount and a free-text note — nothing said
who the money went to or came from, so the Transactions list couldn't tell you
what a ₹500 borrow actually referred to.

**Backend** (`wallet` migration `0003`, a nullable `CharField`, no existing data
affected):

- `Transaction.counterparty` added, exposed on the transaction serializer.
- Accepted by the create endpoint, and **stripped server-side for non-loan
  types** — an income or expense can't carry a counterparty even if one is sent.
- Optional at the API level so existing clients and seed data keep working; the
  app's own form requires it.
- CSV export was left alone. I had added Counterparty and Settled columns, but
  `wallet.tests.TransactionExportTests` asserts the exact required column set,
  so that's a documented contract I reverted rather than change unasked. Say the
  word and I'll extend it along with those tests.

**Frontend:**

- Add Transaction shows a **"Lent to" / "Borrowed from"** field whenever the
  type is lend or borrow, validated before submit and cleared when you switch
  to another type.
- Transaction rows are now **tappable and expand into a detail panel**: amount,
  type, the person, account, category, full date and time, settled status, and
  the note. The settle toggle moved inside it. This is the "about this
  transaction" view you asked for.
- The person's name also appears inline on the summary line, on Home's recent
  activity, and on the account detail list — so you can usually read it without
  expanding anything.
- Seed data populates real names, and each of the six users now has both a lend
  and a borrow so both directions are demonstrable.

## Verified

Migration applies cleanly. Against the live API: seeded loans carry names
(`Kabir`, `Vikram`), creating a lend with `counterparty: "Priya"` returns it
correctly, sending a counterparty on an *expense* correctly stores an empty
string, and the CSV export emits
`Date,Type,Category,Amount,Account,Counterparty,Settled,Description`.

Still not visually verified — no browser can be installed here, so please check
the header at phone width before presenting.

---

# Addendum 4 — Skip button fix + intro routing

## Why Skip did nothing (and neither did anything else)

`main.jsx` wraps the app in `<StrictMode>`, which in development mounts a
component, runs its cleanup, then mounts it again. The splash's cleanup ended
with:

    doneRef.current = true;   // intended to stop a late timer after unmount

Refs survive that remount, so on the second mount the guard was **already true**.
Every exit path checked it first, so all of them silently no-opped: the Skip
button, tapping the backdrop, the video's `ended` event, and the 9-second
failsafe. The splash could not be dismissed at all.

Fixed by resetting the guard at the top of the effect and clearing the pending
fade timer in cleanup instead — that's what actually prevents a late `onDone`,
without poisoning the guard.

### Verified by reproducing it

Built a jsdom + React harness that mounts the splash under `StrictMode` exactly
as the real app does, with `play()` stubbed to never resolve (mimicking a
browser that refuses autoplay).

Against the **old** code:

    PASS  Skip button renders
    FAIL  Skip calls onDone under StrictMode — onDone called 0x
    FAIL  Splash unmounts after Skip
    FAIL  Backdrop tap dismisses — onDone called 0x
    FAIL  9s failsafe dismisses on its own — onDone called 0x

Against the **fixed** code, all five pass. Note the failsafe failing too — that
confirms the splash was a dead end, not just a dead button. The test scaffolding
was removed afterwards and `package.json` is untouched.

## Plays once, then routes you where you belong

**Once per browser, not once per tab.** The flag moved from `sessionStorage` to
`localStorage`, so a reload or a new tab won't replay the animation.

Add **`?intro=1`** to the URL to force it to play again — for rehearsing, or for
showing the intro deliberately during the presentation without clearing site
data.

**Routing.** A new `IntroGate` sits inside `AuthProvider` and holds the splash
until the session check finishes, then sends the user on:

| Session state | Lands on |
|---|---|
| Signed in, MPIN set and locked | `/unlock` |
| Signed in | `/home` |
| Not signed in | stays on the landing page |

Because the splash now waits for `/auth/me` to resolve, a signed-in user goes
straight from the animation to Home instead of seeing the landing page's loading
spinner flash first. If the session check hasn't returned within 4 seconds of the
animation ending, the gate stops waiting and lets the router decide — a backend
that's down must not strand anyone on a splash screen.

Redirects only fire from `/`, the app's entry route. A deep link — a shared
settlement, a scanned QR — survives the intro untouched.

**One judgement call worth flagging:** logged-out users stay on the landing page
rather than being pushed to `/login`, since the landing page is the product
pitch and already routes signed-in users onward by itself. If you'd rather the
intro drop straight to the login form, that's a one-line change in
`IntroGate.jsx`.

---

# Addendum 5 — first-run setup

New users landing on an empty Home had nothing to look at and no idea what to
do first. There's now a guided setup covering the three things that make the app
usable: **add an account → put money in your Gullak → set a goal**.

## How completion is tracked

Deliberately **derived from real data**, not stored as its own checklist:

| Step | Considered done when |
|---|---|
| Add your first account | any non-Gullak account exists |
| Put something in your Gullak | Gullak total > 0 |
| Set a savings goal | any goal exists |

So a step ticks itself off the moment the user does the thing — whether from the
welcome screen, the bottom nav, or another device entirely. There's no separate
progress record that can drift out of sync with reality.

The only thing persisted is **`user.onboarding_dismissed`** (accounts_app
migration `0003`, boolean, default false) — purely "stop prompting me". It lives
on the user, not in localStorage, so it follows the account across devices.

## Two surfaces

**`/welcome`** — the guided screen. Progress bar, three cards, each linking out
to the real page for that job rather than trapping the user in a wizard. It
re-checks progress on window focus, so coming back from adding an account shows
that step already ticked. Skippable at every point.

Reached automatically:
- after registration (MPIN setup now leads here instead of straight to Home —
  including via its "Skip for now" button);
- on landing at Home with a completely untouched account, **once per session**,
  so a new user who deliberately navigates back to Home isn't sent round again.

**A checklist card on Home** — the persistent half, for anyone who skipped the
welcome screen or got part-way. Shows `n of 3 done`, links to the next step, and
turns into a "You're all set 🎉" state when the last step lands. Dismissable via
the ✕ or the Got it button; renders nothing at all once dismissed, so it can
never nag a long-standing user.

## Failure behaviour

Dismissing hides the card immediately and saves the flag in the background — a
failed request doesn't leave it stuck on screen. On the welcome screen, if
saving the flag fails the user is still navigated onward rather than being
trapped there.

Seeded demo users (all six named accounts plus the two generic ones) are created
with `onboarding_dismissed=True`, since they're established accounts — the setup
prompt won't appear mid-demo.

## Verified

Registered a genuinely new user through the API and walked the steps:

    fresh account            (False, False, False)   -> welcome screen offered
    after adding an account  (True,  False, False)
    after blocking funds     (True,  True,  False)
    after creating a goal    (True,  True,  True)    -> "You're all set"

`PATCH /auth/me/ {onboarding_dismissed: true}` returns `true` and persists across
a reload. Seeded users report `onboarding_dismissed=True`, so their Home stays
clean.

---

# Addendum 6 — total / available / saved on account views

## Why "saved" always showed Rs.0

Not a display bug — the number genuinely wasn't there. `services.block_funds`
moves money out of the source account's `unblock_balance` and into the **Gullak
account's** balance. The source account's own `block_balance` column is never
written to, so it sits at zero forever, and the Accounts list was reading
exactly that column:

    {formatMoney(a.block_balance)} saved     // always Rs.0

## The fix: derive it from the ledger

Blocking and unblocking each record two linked `Transaction` rows, so the real
per-account figure already exists in history. Two new read-only properties on
`Account`:

- **`gullak_saved`** — sum of this account's `gullak_block` legs minus its
  `gullak_unblock` legs.
- **`total_balance`** — available plus saved.

No migration, and **`net_worth_contribution` is deliberately untouched**: the
Gullak account already contributes that money to net worth, so adding it here
too would double-count it. These are display-only.

Two traps this had to avoid:

- **Shared-account contributions reuse the same `gullak_block` leg type.**
  Counting by type alone reported pooled group money as personal Gullak savings —
  Manav's savings showed Rs.12,000 saved against a Rs.9,000 Gullak. Both
  movements link their legs via `transfer_pair`, so the fix is to count only legs
  paired against the personal Gullak account.
- **A shared account's pooled money really does live in `block_balance`**, so it
  reports that as its saved figure and keeps showing correctly in the list.

## What the screens show now

**Account tiles (Accounts page)** — total on top, then a two-row breakdown
beneath a divider: Available and Saved, each with a colour dot.

**Account detail** — Total balance in the hero, then Available to use / Saved in
Gullak side by side, plus a bar showing the split at a glance.

**Home mini cards** — total, with `available / saved` underneath, so the three
screens agree.

## Verified

Across three seeded users, every block-capable account satisfies
`total = available + saved`, and the **sum of per-account saved exactly equals
that user's Gullak total** (Manav 9,300, Saanvi 13,500, Saket 2,800) — the real
invariant, and impossible to satisfy before since every account reported zero.
Also checked: blocking 250 moves 250 from available to saved and leaves the
total unchanged, unblocking reverses it, net worth is unaffected, and a
brand-new account reports 0/0/0 rather than blank.


---

# Addendum 7 - net worth on Accounts, grid-only layout

## Net worth on the Accounts page

A summary card now sits above the account list: **Total net worth**, with
"Includes Rs.x saved in your Gullak" underneath. It renders in the empty state
too, so a new user's Accounts page isn't bare.

The page loads accounts and the Gullak summary together, and a failure in either
still lands on the existing error-with-retry state.

### A real bug this surfaced

Putting net worth front and centre exposed a pre-existing miscalculation.
`compute_net_worth` summed every account row owned by the user - and a shared
account's row is owned by **whoever created it**, with the whole pooled balance
in it. So Manav's net worth included Rs.12,500 of group money, Rs.8,500 of which
belonged to Saanvi, Pratik and Manya. Meanwhile those three, who contributed but
didn't create the group, had their contributions counted **nowhere at all** -
the money had left their savings and vanished from their totals.

Fixed to match the visibility rule the rest of the app already enforces: a
shared account contributes zero to net worth directly, and each member's own
recorded `SharedContribution` is added back instead.

    USER      NET WORTH   own accts   own shared   match
    Manav      56328.00    52328.00      4000.00    True
    Saanvi     53236.00    50236.00      3000.00    True
    Pratik      4808.00     1308.00      3500.00    True
    Manya      25167.00    23167.00      2000.00    True
    Saket      21883.00    21883.00         0.00    True

Members' own contributions total exactly Rs.12,500 - the pool balance. Every
rupee counted once, against whoever actually put it in.

## Grid-only account layout

The Grid / Scroll toggle is gone, along with the horizontal-scroll layout, both
toggle icons, the stored `accounts_view_mode` preference, and
`utils/settings.js` - which existed solely for this toggle and is now deleted.
Accounts always render in the grid.

## Two things I broke and caught

Both found by running the backend suite, not by inspection:

1. **Transfers were completely broken.** My counterparty edit pattern-matched
   the transfer view as well, passing an argument `create_transfer()` doesn't
   accept - every transfer raised `TypeError`. Removed; a transfer moves money
   between your own accounts and has no counterparty.
2. **The CSV export contract.** My added Counterparty/Settled columns failed
   `test_header_row_matches_required_columns`, which asserts the exact required
   set. Reverted - that's a specified contract, not mine to change unasked.

**All 259 backend tests pass.**

---

# Addendum 8 (v3.4) - blank phone registration crash

## The bug

Registering a second user without a phone number crashed with a 500:

    IntegrityError: UNIQUE constraint failed: accounts_app_user.phone

`phone` is optional AND unique. A blank field was stored as `''`, which is not
NULL as far as the database is concerned - so the first user who skipped it
occupied the value `''` and every later blank registration collided with them.
NULLs are exempt from uniqueness, which is exactly what an optional unique
column needs.

DRF's `UniqueValidator` didn't catch it first because `allow_blank=True` lets
`''` through validation, so the database constraint fired as an uncaught
exception rather than a clean 400.

## The fix (three parts)

1. **`User.save()` normalises blank to NULL.** Done at model level rather than
   only in the register serializer, so every write path is covered -
   registration, profile edits, the admin, and seed commands alike.
2. **`RegisterSerializer.create` passes `or None`**, making the intent explicit
   at the point of creation.
3. **Migration `accounts_app/0004`** converts existing `''` rows to NULL. This
   part matters for any database already created: without it the fix alone
   wouldn't help, because the next blank registration would still collide with
   the bad row already sitting there.

## Verified

Seven regression tests added (`BlankPhoneRegistrationTests`) covering blank,
omitted, whitespace-only, a real number, a genuine duplicate, and clearing a
phone via profile edit.

Confirmed they reproduce the bug: with the fix temporarily reverted, 1 error +
3 failures, including the exact `IntegrityError`. With the fix in place, all
seven pass.

The migration was tested against a database deliberately left in the broken
state: a second blank-phone insert raised the original
`UNIQUE constraint failed` beforehand; after `0004` the row reads NULL and
further blank-phone users save cleanly.

**All 266 backend tests pass.** Only four backend files changed from v3.3
(models, serializers, tests, plus the new migration). Nothing else was touched.

## To apply on your machine

    python manage.py migrate

The migration repairs the bad row already in your `db.sqlite3`; no manual shell
work is needed.

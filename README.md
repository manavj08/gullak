# Gullak V3

**Block. Earn. Learn.** — a behaviour-first money app for students, built on India's UPI rails.

UPI made spending frictionless. Gullak puts the friction back where it protects you: money you
block leaves your spendable balance for real, and getting it back takes a deliberate emergency
unblock that shows up in your history.

This is V3: the same product as V2, rebuilt as a single **server-rendered Django application**.
The React SPA and the DRF/JWT API layer are gone. Every page is a Django template, styled with a
Tailwind CLI build, authenticated with Django sessions.

---

## Technology

| Layer | What it is |
|---|---|
| Backend | Django 5.1+, server-rendered views and forms |
| Templates | Django Templates |
| Styling | Tailwind CSS 3, built with the Tailwind CLI (`npm run build:css`) |
| Interactivity | Vanilla JavaScript, one file (`static/js/app.js`) |
| Charts | Chart.js 4, served locally from `static/vendor/` |
| Database | SQLite (PostgreSQL is a settings change away) |
| Auth | Django sessions, Argon2 hashing, separate MPIN quick-unlock |
| QR codes | `qrcode` + Pillow, rendered server-side as inline data URIs |
| Static files | WhiteNoise |
| Deployment | Render (blueprint included), Gunicorn |

Requires **Python 3.11+** and **Node 18+** (Node is only needed to build the CSS).

---

## Quick start

```bash
# 1. Python side
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env

# 2. Database + demo data
python manage.py migrate
python manage.py seed_demo_data

# 3. Run
python manage.py runserver
```

This zip already contains the built stylesheet and Chart.js, so the three steps above are
enough to see the app. Rebuild them whenever you change the styling:

```bash
npm install                        # also copies chart.js into static/vendor/
npm run build:css                  # or: npm run watch:css
```

Open <http://127.0.0.1:8000>. You land on the public page — use **Sign in**.

**Demo logins** (both have MPIN `1234`):

| Email | Password | Username |
|---|---|---|
| `demo@gullak.app` | `Demo@12345` | `demo_student` |
| `demo2@gullak.app` | `Demo@12345` | `demo_friend` |

They already share a group account and a split group, so the shared and split screens have
something in them from both sides.

---

## What the app does

### Your money

- **The Gullak is a real account.** It has its own page, its own ledger, and its own history. Money
  only ever enters it by being blocked and leaves it by being unblocked — it has no direct income
  or expenses.
- **Blocking** moves money out of a Daily Transaction or Savings account's spendable balance.
- **Emergency unblock** brings it back. If it goes past your unallocated money, the rest is taken
  off your goals in proportion to what each one holds, and a notification tells you exactly which.
- **Four other account categories**: Daily Transaction, Savings, Revenue Generation, Loan/Debt.
- **Transactions**: income, expense, lend, borrow, and transfers between your own accounts, with
  filters, search, and a filter-aware CSV export.
- **Streaks**: a daily check-in counter that uses your browser's date, so a late-night check-in
  lands on the right day.

### Goals

- Promise slices of your live Gullak total to what you are actually saving for. The total promised
  can never exceed what is in the Gullak.
- **Smart split**: propose how to spread a new deposit across underfunded goals, weighted by
  urgency — what is missing, divided by days remaining. Every figure stays editable and nothing
  moves until you apply it.

### Saving together

- **Pair accounts** — two people, no admin, equal partners.
- **Group accounts** — two or more people, admin-managed, usually tied to an occasion.
- **Invites are by username and must be accepted.** Nobody is added without approval.
- **Aggregate-only visibility**: you always see your own contribution in full; everyone else's is
  a single combined figure. Enforced server-side, not hidden in the UI — not even the admin can
  see a per-member breakdown.
- **You can only take back your own share.** Capped at what you personally contributed.
- **Common goals** are funded from one shared account and never from personal Gullak, and the
  reverse. No cross-funding.

### Splitting bills

- **Group expenses** inside a shared account: split equally or by exact amounts, then generate the
  fewest payments that square everyone up, and settle over a UPI link.
- **Standalone split groups** (`/splits/`), independent of any wallet account: equal, exact, or
  percentage splits; a choice between fewest-payments and direct-pairwise settlement; a UPI link
  and a scannable QR for whoever owes you; and a **Show calculation** page tracing every figure
  back to the expenses that produced it.

---

## How money is handled

- **Exact decimal rupees end to end.** Never floats, never paise-as-integers.
- **Ledger-first.** Blocks, unblocks and transfers are append-only transaction rows. Balances are
  derived from what happened, not overwritten.
- **Double-submit protection.** Every money form carries a one-time request id, so a refresh or a
  double tap cannot charge you twice.
- **One rounding rule everywhere.** Split a bill and the leftover paise are handed out one at a
  time in ascending user-id order, so shares always sum to the total exactly — for ₹100 across 3
  people, ₹100 across 6, or ₹0.01 across 3.
- **The Gullak's block/unblock legs stay off the general Transactions page** and appear only on the
  Gullak's own page.

---

## Project layout

```
gullak/
├── config/              settings, URLs, WSGI, error pages
├── accounts_app/        users, session login, MPIN gate, profile, password reset
├── wallet/              accounts, transactions, the Gullak, dashboard, analytics
├── goals/               goals, allocation caps, smart split, deduction handling
├── streaks/             daily check-ins
├── social/              shared and group accounts, invites, notifications
├── expenses/            group expense ledger and UPI settlement
├── splits/              standalone Splitwise-style groups
├── templates/           base shell, public shell, partials, error pages
├── static/
│   ├── src/input.css    Tailwind source
│   ├── css/gullak.css   built output (generated — not in version control)
│   ├── js/app.js        charts, form switchers, confirmations
│   └── vendor/          Chart.js, copied in by npm install
├── tailwind.config.js
├── package.json
└── requirements.txt
```

Each app keeps its business rules in `services.py` and its HTTP handling in `views.py`. The
services are the same files V2 used — they were always framework-agnostic, so replacing the API
layer did not touch them.

---

## Tests

```bash
python manage.py test
```

129 tests: the settlement mathematics (rounding, pairwise netting, global simplification,
explainability) carried over from V2 unchanged, plus view-level tests covering blocking,
idempotency, allocation caps, automatic deduction, aggregate-only visibility, own-share limits,
the MPIN gate, and password reset.

---

## Environment

Everything in `.env.example` has a working default for local development.

| Variable | Default | What it does |
|---|---|---|
| `SECRET_KEY` | insecure dev key | Change before deploying |
| `DEBUG` | `True` | `False` turns on HTTPS redirects, HSTS, secure cookies, hashed static files |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Add `testserver` to run the test suite against a non-default host |
| `SITE_URL` | `http://127.0.0.1:8000` | Used to build the emailed password-reset link |
| `TIME_ZONE` | `Asia/Kolkata` | |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | empty | Set both for real SMTP; otherwise reset emails print to the server log |
| `PASSWORD_RESET_TIMEOUT` | `3600` | How long a reset link lives, in seconds |

---

## Deploying

`render.yaml` is a working Render blueprint: it installs both dependency sets, builds the CSS,
collects static files, migrates, and starts Gunicorn.

On the free tier, expect cold starts, and note that SQLite storage is ephemeral without a paid
disk — fine for a demo, not for real financial data.

Moving to PostgreSQL is a `DATABASES` change and nothing else. No model, service, or view assumes
SQLite.

---

## What this deliberately does not do

- **No real payment gateway.** A "Pay over UPI" link opens a pre-filled `upi://pay?…` deep link in
  your own UPI app. Gullak never verifies a payment and never moves money — marking a settlement
  received is a manual confirmation by the person who was owed.
- **Notifications refresh on navigation**, not in real time. No WebSockets, no polling.
- **Net worth over time is exact for cash accounts and flat for the rest.** Revenue Generation and
  Loan/Debt accounts have no dated ledger in this app — their value is a field, not a history — so
  their current value is held constant across the chart range rather than guessed at. The dashboard
  says so.
- **Shared-account contributions are aggregate-only by design.** There is intentionally no way to
  see another member's individual figure.

---

## Changes from V2

| V2 | V3 |
|---|---|
| React 19 + Vite SPA | Django Templates |
| DRF + SimpleJWT, `/api/…` endpoints | Django views and forms, session auth |
| JWT in browser storage, MPIN on every reload | Session cookie, MPIN gate held in the session |
| CORS + separate dev servers | One application, one port |
| recharts | Chart.js |
| CSS Modules per page | Tailwind CLI build |
| QR drawn client-side | QR rendered server-side as a data URI |
| Reset link pointed at the SPA | Reset page served by Django |

Models, migrations, and every `services.py` are unchanged, so the database schema and all the money
rules carried over exactly.

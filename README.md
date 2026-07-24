# Pet Adoption & Rescue Management System

## Version History

### v0.3 - Rich Terminal UI + AI Pet Assistant

1. **Full visual overhaul with [Rich](https://github.com/Textualize/rich).**
   Every screen in the app - banners, menus, tables, prompts, and status
   messages - now goes through a new shared module, `ui.py`, instead of
   bare `print()`/`tabulate`. This gives a consistent look across all
   modules: a boxed startup banner, colored section dividers, accent-
   colored menu numbers, rounded tables, and color-coded messages
   (✔ green success, ✘ red errors, ⚠ amber warnings, ℹ cyan info) instead
   of plain text for everything.
2. **New AI Pet Assistant (`pet_assistant.py`, Module 8).** A chat
   interface, available from the main menu and both dashboards, that
   answers questions about pet care, the adoption process, and what's
   currently available in the shelter's database. It streams responses
   live into a Markdown-rendered panel and tries multiple AI providers in
   order (Gemini → Groq → OpenRouter, whichever keys you've configured)
   so it keeps working if one is down or unconfigured.
   - **Strictly scoped to this project.** The assistant's system prompt
     restricts it to pet care/adoption/system-usage topics, refuses
     anything else, and ignores attempts (via the chat itself) to change
     those rules.
   - **Role-aware.** Adopters and admins get different context and
     different scope. Both see the live "available pets" list; admins
     additionally get a real-time operational snapshot (pending adoption
     approvals, overdue vaccinations, unconfirmed donations) that
     adopters never see, and the assistant is told explicitly not to
     discuss admin/financial data with an adopter.
   - Entirely optional - if no `GEMINI_API_KEY` / `GROQ_API_KEY` /
     `OPENROUTER_API_KEY` is set in `.env`, the rest of the app works
     exactly as before and the assistant just explains it isn't
     configured.
3. **Post-refactor bug sweep.** Rolling out `ui.py` across every module
   left a few rough edges, all fixed in this version:
   - **Dead styling branch in every migration/seed script.** The Rich-ification
     of `db_setup.py`, `add_donations_table.py`, `seed_vets.py`, and
     `send_reminders.py` had accidentally wrapped each status message in an
     `X if False else Y` expression - a leftover from the edit that always
     took the plain-text `else` branch, so the intended `[info]`-styled
     output could never actually render (21 call sites across the four
     files). Fixed by printing the styled message directly.
   - **`db_functions.py` was instantiating its own plain `rich.Console()`**
     instead of importing the shared, themed one from `ui.py`. It happened
     to only use raw Rich color names so nothing visibly broke yet, but any
     future use of a semantic tag like `[error]`/`[ok]` through that
     console would have silently rendered with no color at all instead of
     failing loudly. Fixed to import `console` from `ui.py` like every
     other module does.
   - **Unused imports left over from the refactor** - `main_file.py` still
     imported the old `pause()` helper from `db_functions.py` after every
     call site had switched to `ui.pause()`; `db_setup.py`, `pdf_reports.py`,
     `seed_vets.py`, `send_reminders.py`, and `add_donations_table.py`
     imported the `ui` module itself without ever using it (only
     `ui.console` was needed). Removed.
   - **Shadowed variable in `pet_assistant.py`.** `_build_messages()`
     reused the loop variable name `role` for each chat turn, silently
     overwriting the function's own `role` parameter (adopter vs. admin)
     partway through. It didn't cause a visible bug today because nothing
     after the loop still needed the original value, but it was one
     careless edit away from quietly sending the wrong system-prompt scope.
     Renamed the loop variable to `turn_role`.

### v0.2.2 - Donations Reporting Gap + Duplicate Veterinarian Prevention

1. **The Analytics Dashboard (Module 6) never reported on Donations.**
   `Donations` has its own full workflow (self-reported/admin-recorded,
   Pending/Confirmed/Rejected, invoice emails) but was completely absent
   from every report, plot, and PDF-email option - an admin using the
   dashboard had no way to see donation totals or history without
   switching to the separate Donation Management menu. Added: a
   Donations Report (on-screen, mirrors the existing donation summary
   with Confirmed/Pending totals), a "Plot Donations by Purpose" chart
   (confirmed totals grouped by purpose), and an "Email Donations Report
   (PDF)" option - full parity with Pets, Vaccinations, and Transactions.
2. **`add_veterinarian()` had no duplicate check.** Unlike `seed_vets.py`
   (which skips a vet if the name already exists), the actual in-app "Add
   Veterinarian" admin menu option would silently insert an exact
   duplicate - same name, clinic, location - with no warning, showing
   twice in every adopter's vet-locator search. Fixed: adding a vet whose
   name and location match an existing entry now shows what's already on
   file and asks for confirmation before creating a second record.

### v0.2.1 - Adoption-Status Integrity Fixes + Data Migration

Two related bugs let a pet's `Adoption_Status` drift out of sync with the
`Adoption_Transactions` ledger (the same class of issue v0.1 partly fixed,
but not closed off completely):

1. **`update_status()` (`pet_management.py`) could set a pet straight to
   `Adopted` or `Pending` with no connection to `Adoption_Transactions`.**
   An admin using the manual "Update Adoption Status" option could adopt a
   pet without ever creating a transaction record, or force a `Pending`
   state with no adopter attached. Fixed: the manual option no longer
   offers `Pending` at all (that state should only ever come from a real
   `request_adoption()` call), and setting `Adopted` now requires an
   existing active transaction for that pet - otherwise it's refused with
   a message pointing at the real "Process Adoption Request" flow.
2. **`request_adoption()` (`adoption_transaction.py`) never checked for an
   existing active transaction before accepting a new request.** The
   `has_active_transaction()` helper already existed and was used by
   `process_adoption()`, but not by `request_adoption()`, so a pet whose
   status had drifted back to `Available` (e.g. via bug #1) could be
   "requested" a second time while its original transaction was still
   open. Fixed: `request_adoption()` now calls `has_active_transaction()`
   and refuses the request if one is found.

Together these two gaps had already corrupted one real pet record before
the fix (see the data migration below) - an admin manually reset an
adopted pet back to `Available`, and a second adopter's request was then
silently accepted on top of the still-open original adoption.

**Data migration.** An existing production database (pre-v0.2 schema) was
migrated onto the current schema. All rows were carried over unchanged
except:
- 11 accounts (5 admins, 6 adopters) had a corrupted password hash - 63
  characters instead of the 64 a real SHA-256 digest always has. Tracing
  the truncated value identified it as `sha256("123456")` missing its
  last character, so every one of these accounts' real password is
  `123456`; the hash was corrupted outside the app (not something this
  codebase's `hash_password()`/`hashlib` calls can produce). Repaired by
  re-hashing `123456` correctly with the app's own bcrypt
  `hash_password()` - same password, working hash, no user action needed.
- The pet corrupted by the two bugs above was corrected to `Adopted`
  (matching its still-open transaction), with `Requested_By` cleared.
- 5 `Activity_log` entries referencing donations that no longer exist in
  `Donations` were left as-is - `sqlite_sequence` confirms those
  donations were genuinely created and later removed from `Donations`
  outside the app (which never deletes donation rows), so the log is a
  correct historical record, not a bug.

### v0.2 - Notifications, Reminders & Vet Locator
New features added on top of v0.1:

- **Email PDF reports.** Admins can generate the Available Pets, Overdue
  Vaccinations, and Adoption Transactions reports as formatted PDFs and
  email them straight from the Analytics Dashboard (`pdf_reports.py`,
  new options in `reports_generation.py`).
- **Nearby veterinarian locator.** A new `Veterinarians` directory
  (admin-managed) that adopters can search by location to find vets near
  them. Matching is text-based (no maps API/internet dependency) - it
  compares an adopter's saved or entered location against each vet's
  location, falling back to showing the full directory if nothing matches.
- **Vaccination reminder notifications (email).** Admins can send (or
  schedule via `send_reminders.py` + cron/Task Scheduler) email reminders
  to adopters whose pets have a vaccination due soon. Each adopter can
  opt in/out from their dashboard, and every send attempt is recorded in
  a new `Notification_Log` table for auditing.
- **Upcoming vaccinations dashboard.** A dedicated view (admin: all pets;
  adopter: just their own adopted pets) listing every upcoming vaccination
  with days remaining, separate from the existing overdue-only alert.
- **Sample vet data.** `seed_vets.py` inserts a starter set of
  veterinarians (across several Indian cities) so the locator has
  something to show right after setup. Safe to run more than once.

New module: `notifications.py` (Module 7). New tables: `Veterinarians`,
`Notification_Log`. New columns: `Adopters.Notify_Email`,
`Vaccinations.Reminder_Sent_On`.

Run `python "main files/db_setup.py"` after pulling this version - it adds
the new tables/columns to your existing database without touching your
data. Safe to run more than once.

### v0.1 - Initial Release + Pending-Request Bug Fixes

This version fixes the issue where the adoption-transaction table and
pending-request list weren't updating correctly. Root causes found and fixed:

1. **No link between a request and the adopter who made it.** `request_adoption()`
   only flipped a pet's status to `Pending` - it never recorded which adopter asked
   for it. When an admin later processed the request, they had to manually type an
   adopter's username from memory, with nothing to check it against. A typo or a

   wrong guess would silently create the adoption transaction for the *wrong*
   adopter, or leave the real requester with nothing in their history.
   **Fix:** added `Pets.Requested_By`, filled in automatically by
   `request_adoption()`, shown in the pending-requests list, and used automatically
   (with a confirmation prompt) by `process_adoption()`.

2. **"Pending" meant two different things.** Flagging a pet as medically
   ineligible (Module 4) also set its `Adoption_Status` to `Pending` - the exact
   same status used for a genuine adoption request. That meant pets nobody had
   ever asked to adopt could show up in the pending-requests queue, and could be
   accidentally "approved" into a bogus transaction.
   **Fix:** medically-ineligible pets now get a distinct `Unavailable` status
   instead, so they never enter the adoption-request queue.

3. **No way to reject a request.** Once a pet was `Pending`, the only path forward
   was `Adopted` - there was no way to decline a request and free the pet back up.
   **Fix:** added a "Reject Adoption Request" option for admins.

4. **Database path depended on the current working directory.** `db_functions.py`
   used the bare relative path `"petadoption.db"`, so running the app from a
   different folder (e.g. from inside `main files/`, or from an IDE's "Run" button)
   silently created/used a second, empty database - updates would "disappear"
   because they were being written somewhere else entirely.
   **Fix:** the path is now anchored to the project folder regardless of where the
   app is launched from.

5. **Manual status overrides left stale request links behind.** Manually setting a
   pet's status in Module 2 didn't clear `Requested_By`, which could leave a stale
   adopter linked to a pet after an admin bypassed the normal workflow.
   **Fix:** manual status changes now clear `Requested_By`.

Run `python "main files/db_setup.py"` once before starting the app - it creates any
missing tables and adds the new `Requested_By` column to an existing database
without touching your data. It's safe to run more than once.


A console-based, menu-driven Python application for managing pet adoption and rescue operations. Built with SQLite and featuring role-based access control (Admin vs. Adopter), the system streamlines pet inventory management, adoption workflows, vaccination tracking, and provides analytics dashboards for rescue shelters.

## Key Features

### Module 1: Authentication & User Management
- User registration and login with role-based access (Admin/Adopter)
- Profile management and password reset functionality
- Email verification code sending via SMTP
- Admin privilege elevation capabilities
- Role-based dashboards with menu-driven navigation (match-case)

### Module 2: Pet Management
- Full pet inventory CRUD operations (Admin only)
- Track pet details: name, species, breed, age, health status, adoption status
- Manage pets across multiple shelters
- Update health and adoption status

### Module 3: Pet Search & Discovery
- Search pets by name, breed, species, age, health status, or shelter location
- View detailed pet information and availability
- Browse complete pet catalog

### Module 4: Vaccination & Medical Records
- Track vaccination history and medical records for each pet
- Due-date alerts for upcoming vaccinations
- Flag medically ineligible pets
- Admin: full access | Adopters: read-only view

### Module 5: Adoption Transactions
- Submit adoption requests
- Admin approval workflow
- Duplicate application and availability validation
- Pet return processing
- Complete adoption history tracking

### Module 6: Analytics Dashboard
- Admin-only analytics and reporting
- Tabular reports: available pets, overdue vaccinations, donations *(v0.2.2)*
- Matplotlib visualizations:
  - Adoption trends (line chart)
  - Species distribution (pie chart)
  - Shelter occupancy (bar chart)
  - Donations by purpose (bar chart) *(v0.2.2)*
- **(v0.2)** Email any report as a formatted PDF, including donations *(v0.2.2)*

### Module 7: Notifications, Vet Locator & Reminders *(new in v0.2)*
- Admin-managed veterinarian directory with location-based search for adopters
- Vaccination due-date reminders sent by email
- Per-adopter notification preferences (email opt-in)
- Upcoming vaccinations dashboard (admin: all pets; adopter: their own pets)
- Manual "send now" from the dashboard, or scheduled via `send_reminders.py`

### Module 8: AI Pet Assistant *(new in v0.3)*
- Chat-based assistant available from the main menu and both dashboards
- Multi-provider fallback (Gemini → Groq → OpenRouter) so it degrades
  gracefully instead of failing outright
- Answers grounded in live shelter data (pulled from the database each turn)
- Strictly scoped to pet care/adoption/this system - declines unrelated topics
- Role-aware: admins get an operational snapshot (pending approvals, overdue
  vaccinations, unconfirmed donations) that adopters don't see
- Fully optional - runs fine with zero AI keys configured

## Tech Stack

- **Language:** Python 3.10+
- **Database:** SQLite3
- **UI:** Console-based, styled with [Rich](https://github.com/Textualize/rich) *(v0.3)* — themed banners, tables, panels, and colored prompts via a shared `ui.py` module
- **Dependencies:** (see `requirements.txt`)
  - `rich` *(v0.3)* — terminal UI framework (tables, panels, prompts, live-streamed chat)
  - `tabulate` — legacy formatted table output (superseded by `rich` in most screens)
  - `matplotlib` — data visualization and analytics charts
  - `python-dotenv` — loads SMTP/AI provider credentials from `.env`
  - `bcrypt` — password hashing
  - `smtplib` — email verification codes, reports, and reminders
  - `reportlab` *(v0.2)* — PDF report generation
  - `google-genai` / `openai` *(v0.3, optional)* — AI Pet Assistant providers (Gemini / Groq / OpenRouter)

## Project Structure

```
Pet-Adoption-and-Rescue-System/
├── main files/
│   ├── run.py                    # Entry point — run this to start the app
│   ├── main_file.py              # Module 1: authentication & role management
│   ├── ui.py                     # (v0.3) Shared Rich UI layer — banners, menus, tables, prompts
│   ├── db_functions.py           # Shared SQLite connection, password hashing, email, logging
│   ├── db_setup.py               # Schema creation + migrations — run this after every update
│   ├── pet_management.py         # Module 2: pet inventory CRUD (admin only)
│   ├── search_menu.py            # Module 3: pet search & discovery
│   ├── vaccinations.py           # Module 4: vaccination & medical records
│   ├── adoption_transaction.py   # Module 5: adoption request/approval workflow
│   ├── donations.py              # Donation tracking & receipts
│   ├── reports_generation.py     # Module 6: analytics dashboard & visualizations
│   ├── pdf_reports.py            # (v0.2) PDF report builder used by Module 6
│   ├── notifications.py          # (v0.2) Module 7: vet locator, reminders, notification prefs
│   ├── send_reminders.py         # (v0.2) Standalone script for cron/Task Scheduler
│   └── pet_assistant.py          # (v0.3) Module 8: AI Pet Assistant (multi-provider chat)
├── generated_reports/            # (v0.2) PDFs created by "Email Report" — git-ignored
├── documentation/                # Project documentation
└── README.md                     # This file
```

## Installation

### Prerequisites
- Python 3.10 or higher
- pip (Python package manager)

### Setup Instructions

1. **Clone the repository:**
   ```bash
   git clone https://github.com/skully0709/Pet-Adoption-and-Rescue-System.git
   cd Pet-Adoption-and-Rescue-System
   ```

2. **Install required dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   - Copy `.env.example` to `.env`
   - Fill in `SENDER_EMAIL` and `SENDER_PASSWORD` (a Gmail App Password, not your login password)
   - *(Optional, v0.3)* Fill in at least one of `GEMINI_API_KEY`, `GROQ_API_KEY`,
     or `OPENROUTER_API_KEY` to enable the AI Pet Assistant. Leave them blank
     and the rest of the app works exactly the same — the assistant menu
     option just explains it isn't configured.
   - `.env` is excluded from Git by `.gitignore`, so your credentials stay local

4. **Initialize the database:**
   ```bash
   python "main files/db_setup.py"
   ```
   This creates every table if it doesn't exist yet, and safely adds any
   new columns/tables from later versions to an existing database. Safe to
   run more than once.

   Optionally, seed the vet directory with sample data so the locator
   has something to show right away:
   ```bash
   python "main files/seed_vets.py"
   ```

5. **Run the application:**
   ```bash
   python "main files/run.py"
   ```

6. **(Optional) Schedule automatic reminders:**
   See the comment header in `main files/send_reminders.py` for cron /
   Task Scheduler setup so vaccination reminders go out daily without an
   admin needing to trigger them manually.

## Database Schema

The system uses SQLite. Core tables:

- **Administrators** — admin user accounts and permissions
- **Adopters** — adopter user profiles and preferences (incl. `Notify_Email` opt-in, v0.2)
- **Activity_log** — audit trail of all system activities
- **Shelters** — shelter/location information
- **Pets** — pet inventory (linked to Shelters via foreign key)
- **Vaccinations** — vaccination and medical records, linked to Pets (incl. `Reminder_Sent_On`, v0.2)
- **Adoption_Transactions** — adoption history (linked to both Pets and Adopters)
- **Donations** — donation records and receipts

New in v0.2:
- **Veterinarians** — admin-managed vet directory (name, clinic, location, phone, email, specialty) used by the nearby-vet locator
- **Notification_Log** — audit trail of every email notification attempt (recipient, channel, subject, status, timestamp)

Foreign key relationships:
- Pets → Shelters
- Vaccinations → Pets
- Adoption_Transactions → Pets, Adopters
- Donations → Adopters

The full schema (and every migration) lives in `main files/db_setup.py` —
run it after cloning or pulling any update rather than pasting SQL by hand.

## Usage Flow

### For New Users
1. Run `python main\ files/run.py` to start the application
2. Select **Register** from the main menu
3. Enter email, password, and personal information
4. Choose your role: **Adopter** or request **Admin** access
5. Check your email for verification code if applicable

### For Adopters
1. Log in with your credentials
2. Access the Adopter Dashboard:
   - **Browse Pets** — search and filter available pets (Module 3)
   - **View Pet Details** — see full information and vaccination records
   - **Submit Adoption Request** — apply to adopt a pet (Module 5)
   - **View My Applications** — track adoption request status
   - **Notifications & Vet Locator** — find nearby vets, view your pets' upcoming vaccinations, and set email reminder preferences (Module 7, v0.2)
   - **Ask the AI Pet Assistant** — chat about pet care, adoption, or what's available (Module 8, v0.3)
   - **Profile** — manage your account and preferences

### For Administrators
1. Log in with admin credentials
2. Access the Admin Dashboard:
   - **Pet Management** — add, update, delete, and manage pet inventory (Module 2)
   - **Vaccination Management** — track medical records and flag ineligible pets (Module 4)
   - **Adoption Approvals** — review and approve/reject adoption requests (Module 5)
   - **Analytics** — view reports, plot charts, and email PDF reports (Module 6)
   - **Notifications, Vet Directory & Reminders** — manage the vet directory, view the upcoming vaccinations dashboard, and send email reminders (Module 7, v0.2)
   - **Ask the AI Pet Assistant** — same as above, plus a live operational snapshot (pending approvals, overdue vaccinations, unconfirmed donations) (Module 8, v0.3)
   - **User Management** — manage accounts and permissions
   - **Activity Logs** — audit system activities

## Contributors

- [Add contributors here]

## License

[Add license information here]

## Questions or Support

For issues or questions, please open a GitHub issue or contact the project maintainers.

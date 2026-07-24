"""
MODULE 7: Notifications, Vaccination Reminders & Vet Locator
Real-Time Pet Adoption & Rescue Management System
Access Level: Admin (manage vets, send/schedule reminders) | Adopter (view vets,
              see own upcoming vaccinations, set notification preferences)
Added in v0.2

"Send reminders now" is a manual admin action from the dashboard. To
automate it, point a scheduler (cron on Linux/Mac, Task Scheduler on
Windows) at "main files/send_reminders.py" - see that file for details.
"""

from datetime import date, datetime, timedelta
import threading
from rich.panel import Panel

import ui
from ui import console

from db_functions import (
    get_connection, log_activity, send_email,
    get_non_empty_input, is_valid_email, is_valid_phone,
)

# Set once when a dashboard opens; every other function reads from this.
current_user = None


# ---------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------

def _rows(query, params=()):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(query, params)
    rows = cur.fetchall()
    conn.close()
    return rows


# =======================================================================
# 7.1  VETERINARIAN DIRECTORY / "NEARBY VET" LOCATOR
# =======================================================================
# There's no mapping/geolocation API wired in - "nearby" is done by matching
# the adopter's free-text Location against each vet's Location field. Exact
# GPS-based distance would need a maps API key and internet access, which
# is out of scope here; this keeps the feature usable offline.

def list_all_vets():
    rows = _rows("SELECT Vet_ID, Name, Clinic_Name, Location, Phone, Specialty FROM Veterinarians ORDER BY Location")
    if not rows:
        ui.success("No veterinarians registered yet."); return
    ui.table(["ID", "Vet Name", "Clinic", "Location", "Phone", "Specialty"], rows)


def find_nearby_vets(location):
    """Matches `location` against each vet's Location field in both
    directions (substring either way), so 'Pune' matches 'Pune, MH' and
    vice versa. Falls back to showing every vet (clearly labeled) if
    nothing matches, rather than leaving the user with nothing."""
    location = (location or "").strip().lower()
    all_vets = _rows("SELECT Vet_ID, Name, Clinic_Name, Location, Phone, Specialty FROM Veterinarians ORDER BY Location")

    if not all_vets:
        ui.success("No veterinarians registered in the system yet."); return

    if not location:
        ui.success("No location on file - showing all registered veterinarians instead.\n")
        ui.table(["ID", "Vet Name", "Clinic", "Location", "Phone", "Specialty"], all_vets)
        return

    matches = [v for v in all_vets if location in v[3].lower() or v[3].lower() in location]

    if matches:
        ui.section(f"Veterinarians near '{location.title()}'")
        ui.table(["ID", "Vet Name", "Clinic", "Location", "Phone", "Specialty"], matches)
    else:
        ui.success(f"No veterinarians found matching '{location.title()}'. Showing all registered veterinarians instead:\n")
        ui.table(["ID", "Vet Name", "Clinic", "Location", "Phone", "Specialty"], all_vets)


def add_veterinarian():
    ui.section("Add Veterinarian")
    name = get_non_empty_input("Vet Name: ")
    clinic = input("Clinic Name (optional): ").strip()
    location = get_non_empty_input("Location (city/area): ")

    while True:
        phone = get_non_empty_input("Phone (10 digits): ")
        if not is_valid_phone(phone):
            ui.error("Invalid phone number. It must be exactly 10 digits."); continue
        break

    while True:
        email = get_non_empty_input("Email: ")
        if not is_valid_email(email):
            ui.error("Invalid email format."); continue
        break

    specialty = input("Specialty (e.g. Small Animals, Exotic, Surgery) [optional]: ").strip()

    conn = get_connection()
    cur = conn.cursor()

    # Same name at the same location is almost certainly a duplicate entry
    # rather than two different vets - warn and let the admin decide,
    # rather than silently creating a second copy that would show twice
    # in every locator search.
    cur.execute(
        "SELECT Vet_ID, Clinic_Name FROM Veterinarians WHERE LOWER(Name) = LOWER(?) AND LOWER(Location) = LOWER(?)",
        (name, location),
    )
    existing = cur.fetchone()
    if existing:
        confirm = input(
            f"A vet named '{name}' already exists at '{location}' (Vet ID {existing[0]}, "
            f"{existing[1] or 'no clinic listed'}). Add another entry anyway? (y/n): "
        ).strip().lower()
        if confirm != "y":
            conn.close()
            ui.error("Cancelled - no new entry added.")
            return

    cur.execute(
        """INSERT INTO Veterinarians (Name, Clinic_Name, Location, Phone, Email, Specialty)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (name, clinic, location, phone, email, specialty),
    )
    conn.commit()
    conn.close()

    log_activity(current_user["Username"], "admin", f"Added veterinarian '{name}' ({location})")
    ui.success(f"Veterinarian '{name}' added.")


def edit_veterinarian():
    ui.section("Edit Veterinarian")
    list_all_vets()
    vet_id = input("Enter Vet ID to edit: ").strip()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM Veterinarians WHERE Vet_ID = ?", (vet_id,))
    record = cur.fetchone()
    if not record:
        console.print("No veterinarian found with that ID."); conn.close(); return

    _, name, clinic, location, phone, email, specialty = record

    ui.section("Edit (leave blank to keep current value)")
    new_name = input(f"Vet Name [{name}]: ").strip() or name
    new_clinic = input(f"Clinic Name [{clinic or '-'}]: ").strip() or clinic
    new_location = input(f"Location [{location}]: ").strip() or location
    new_phone = input(f"Phone [{phone or '-'}]: ").strip() or phone
    new_email = input(f"Email [{email or '-'}]: ").strip() or email
    new_specialty = input(f"Specialty [{specialty or '-'}]: ").strip() or specialty

    cur.execute(
        """UPDATE Veterinarians SET Name=?, Clinic_Name=?, Location=?, Phone=?, Email=?, Specialty=?
           WHERE Vet_ID=?""",
        (new_name, new_clinic, new_location, new_phone, new_email, new_specialty, vet_id),
    )
    conn.commit()
    conn.close()

    log_activity(current_user["Username"], "admin", f"Edited veterinarian record {vet_id}")
    ui.success("Veterinarian record updated successfully.")


def delete_veterinarian():
    ui.section("Remove Veterinarian")
    list_all_vets()
    vet_id = input("Enter Vet ID to remove: ").strip()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT Name FROM Veterinarians WHERE Vet_ID = ?", (vet_id,))
    row = cur.fetchone()
    if not row:
        console.print("No veterinarian found with that ID."); conn.close(); return

    cur.execute("DELETE FROM Veterinarians WHERE Vet_ID = ?", (vet_id,))
    conn.commit()
    conn.close()

    log_activity(current_user["Username"], "admin", f"Removed veterinarian '{row[0]}' (ID {vet_id})")
    ui.success(f"Veterinarian '{row[0]}' removed.")


# =======================================================================
# 7.2  UPCOMING VACCINATION DASHBOARD
# =======================================================================

def _upcoming_vaccinations(days_ahead, adopter_id=None):
    """Returns every vaccination due today or later, within `days_ahead`
    days, ordered soonest-first. If adopter_id is given, restricted to
    pets that adopter currently has an active (non-returned) adoption for."""
    today = str(date.today())
    cutoff = str(date.today() + timedelta(days=days_ahead))

    base_query = """
        SELECT p.Name, v.Vaccine_Name, v.Next_Due_Date,
               CAST(julianday(v.Next_Due_Date) - julianday(?) AS INTEGER) AS Days_Remaining,
               v.Veterinarian
        FROM Vaccinations v
        LEFT JOIN Pets p ON v.Pet_ID = p.Pet_ID
    """
    params = [today]

    if adopter_id is not None:
        base_query += """
            WHERE v.Next_Due_Date IS NOT NULL AND v.Next_Due_Date BETWEEN ? AND ?
              AND v.Pet_ID IN (
                  SELECT Pet_ID FROM Adoption_Transactions
                  WHERE Adopter_Id = ? AND Return_Date IS NULL
              )
        """
        params += [today, cutoff, adopter_id]
    else:
        base_query += " WHERE v.Next_Due_Date IS NOT NULL AND v.Next_Due_Date BETWEEN ? AND ?"
        params += [today, cutoff]

    base_query += " ORDER BY v.Next_Due_Date ASC"
    return _rows(base_query, tuple(params))


def upcoming_vaccinations_dashboard():
    ui.section("Upcoming Vaccinations Dashboard")
    days = input("Show vaccinations due in the next how many days? [default 30]: ").strip()
    days = int(days) if days.isdigit() else 30

    rows = _upcoming_vaccinations(days)
    if not rows:
        ui.warn(f"No vaccinations due in the next {days} days."); return

    ui.table(["Pet Name", "Vaccine", "Due Date", "Days Remaining", "Veterinarian"], rows)
    log_activity(current_user["Username"], "admin", f"Viewed upcoming vaccinations dashboard ({days}-day window)")


def my_upcoming_vaccinations(user):
    rows = _upcoming_vaccinations(365, adopter_id=user["Adopter_Id"])
    if not rows:
        ui.warn("No upcoming vaccinations for your adopted pets."); return
    ui.section("Your Pets' Upcoming Vaccinations")
    ui.table(["Pet Name", "Vaccine", "Due Date", "Days Remaining", "Veterinarian"], rows)


# =======================================================================
# 7.3  EMAIL VACCINATION REMINDERS
# =======================================================================

def run_vaccination_reminders(days_ahead=7):
    """Finds every vaccination due within `days_ahead` days for a pet that
    is currently actively adopted, and emails the adopter - once per due
    date (tracked via Vaccinations.Reminder_Sent_On so re-running this
    doesn't spam the same reminder). Returns the number of adopters notified.

    Respects each adopter's Notify_Email preference."""
    today = str(date.today())
    cutoff = str(date.today() + timedelta(days=days_ahead))

    due = _rows("""
        SELECT v.Vaccination_ID, p.Name, v.Vaccine_Name, v.Next_Due_Date,
               a.Adopter_Id, a.Full_Name, a.Email, a.Notify_Email
        FROM Vaccinations v
        JOIN Pets p ON v.Pet_ID = p.Pet_ID
        JOIN Adoption_Transactions t ON t.Pet_ID = p.Pet_ID AND t.Return_Date IS NULL
        JOIN Adopters a ON a.Adopter_Id = t.Adopter_Id
        WHERE v.Next_Due_Date IS NOT NULL
          AND v.Next_Due_Date BETWEEN ? AND ?
          AND (v.Reminder_Sent_On IS NULL OR v.Reminder_Sent_On != v.Next_Due_Date)
    """, (today, cutoff))

    if not due:
        ui.warn(f"No unsent reminders - nothing due for adopted pets in the next {days_ahead} days.")
        return 0

    notified = 0
    conn = get_connection()
    cur = conn.cursor()

    for (vacc_id, pet_name, vaccine_name, due_date, adopter_id,
         adopter_name, email, notify_email) in due:

        subject = f"Vaccination Reminder: {pet_name}'s {vaccine_name} due {due_date}"
        body = (
            f"Hi {adopter_name},\n\n"
            f"This is a reminder that your pet {pet_name} is due for the "
            f"{vaccine_name} vaccination on {due_date}.\n\n"
            f"Please schedule a visit with your veterinarian ahead of this date.\n\n"
            f"- Pet Adoption & Rescue Management System"
        )

        sent = notify_email and send_email(email, subject, body)

        if sent:
            cur.execute("UPDATE Vaccinations SET Reminder_Sent_On = ? WHERE Vaccination_ID = ?", (due_date, vacc_id))
            notified += 1

    conn.commit()
    conn.close()

    ui.success(f"Reminders processed for {len(due)} record(s); {notified} notification(s) sent.")
    if current_user:
        log_activity(current_user["Username"], "admin", f"Ran vaccination reminders ({days_ahead}-day window, {notified} sent)")
    return notified


def send_reminders_now():
    days = input("Send reminders for vaccinations due within how many days? [default 7]: ").strip()
    days = int(days) if days.isdigit() else 7
    run_vaccination_reminders(days_ahead=days)


# =======================================================================
# 7.5  AUTO-REMINDER TIMER  (in-app scheduler)
# =======================================================================
# Alternative to send_reminders.py + cron/Task Scheduler for people who
# don't want to touch their OS scheduler: runs run_vaccination_reminders()
# on a repeating interval in a background daemon thread for as long as
# this app process stays open. Being a daemon thread means it's killed
# automatically when the app exits - nothing lingers in the background
# after you quit.

_reminder_thread = None
_reminder_stop_event = None
_reminder_info = {}  # interval_minutes, days_ahead, started_by, started_at


def _reminder_loop(stop_event, interval_minutes, days_ahead, started_by):
    while not stop_event.is_set():
        try:
            count = run_vaccination_reminders(days_ahead=days_ahead)
            log_activity(started_by, "admin", f"[Auto-Reminder Timer] sent {count} notification(s)")
        except Exception as e:
            ui.error(f"\n[Auto-Reminder Timer] Error running reminders: {e}")

        # wait() doubles as the sleep - it returns early the moment
        # stop_event is set, instead of finishing out the full interval.
        stop_event.wait(interval_minutes * 60)


def is_auto_reminders_running():
    return _reminder_thread is not None and _reminder_thread.is_alive()


def start_auto_reminders(interval_minutes, days_ahead, started_by):
    """Starts the background timer. Returns False without doing anything
    if it's already running - stop it first to change the settings."""
    global _reminder_thread, _reminder_stop_event, _reminder_info

    if is_auto_reminders_running():
        ui.warn(f"Auto-reminder timer is already running (every {_reminder_info['interval_minutes']} min).")
        return False

    _reminder_stop_event = threading.Event()
    _reminder_thread = threading.Thread(
        target=_reminder_loop,
        args=(_reminder_stop_event, interval_minutes, days_ahead, started_by),
        daemon=True,
    )
    _reminder_info = {
        "interval_minutes": interval_minutes,
        "days_ahead": days_ahead,
        "started_by": started_by,
        "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    _reminder_thread.start()

    log_activity(started_by, "admin", f"Started auto-reminder timer (every {interval_minutes} min, {days_ahead}-day window)")
    console.print(Panel(
        f"[bold green]Auto-reminder timer started[/bold green]\n"
        f"Checks every [bold]{interval_minutes}[/bold] minute(s) for vaccinations due within "
        f"[bold]{days_ahead}[/bold] day(s), starting now.\n"
        "Keeps running in the background until you stop it or exit the app.",
        border_style="green", expand=False,
    ))
    return True


def stop_auto_reminders():
    """Stops the background timer. Returns False if it wasn't running."""
    global _reminder_thread, _reminder_stop_event

    if not is_auto_reminders_running():
        console.print("[yellow]Auto-reminder timer isn't running.[/yellow]")
        return False

    _reminder_stop_event.set()
    _reminder_thread.join(timeout=2)  # give an in-flight send a moment to finish
    if current_user:
        log_activity(current_user["Username"], "admin", "Stopped auto-reminder timer")
    console.print("[bold red]Auto-reminder timer stopped.[/bold red]")
    _reminder_thread = None
    return True


def auto_reminder_timer_menu():
    while True:
        if is_auto_reminders_running():
            status_text = (
                f"[bold green]RUNNING[/bold green]\n"
                f"Every [bold]{_reminder_info['interval_minutes']}[/bold] min  |  "
                f"[bold]{_reminder_info['days_ahead']}[/bold]-day window\n"
                f"Started by {_reminder_info['started_by']} at {_reminder_info['started_at']}"
            )
            border = "green"
        else:
            status_text = "[bold red]NOT RUNNING[/bold red]"
            border = "red"

        console.print(Panel(status_text, title="Auto-Reminder Timer", border_style=border, expand=False))
        console.print("[accent]1.[/accent] Start")
        console.print("[accent]2.[/accent] Stop")
        console.print("[accent]3.[/accent] Back")
        choice = input("Select an option: ").strip()

        if choice == "1":
            if is_auto_reminders_running():
                console.print("[yellow]Already running - stop it first if you want to change the settings.[/yellow]")
                continue
            interval = input("Check every how many minutes? [default 60]: ").strip()
            interval = int(interval) if interval.isdigit() and int(interval) > 0 else 60
            days = input("Flag vaccinations due within how many days? [default 7]: ").strip()
            days = int(days) if days.isdigit() and int(days) > 0 else 7
            start_auto_reminders(interval, days, current_user["Username"])
        elif choice == "2":
            stop_auto_reminders()
        elif choice == "3":
            return
        else:
            console.print("[red]Invalid option.[/red]")


# =======================================================================
# 7.4  NOTIFICATION PREFERENCES  (Adopter)
# =======================================================================

def notification_preferences(user):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT Notify_Email FROM Adopters WHERE Adopter_Id = ?", (user["Adopter_Id"],))
    (notify_email,) = cur.fetchone()
    conn.close()

    ui.section("Notification Preferences")
    ui.info(f"Email reminders: {'ON' if notify_email else 'OFF'}")
    console.print("[accent]1.[/accent] Toggle Email Reminders")
    console.print("[accent]2.[/accent] Back")
    choice = input("Select an option: ").strip()

    if choice == "1":
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("UPDATE Adopters SET Notify_Email = ? WHERE Adopter_Id = ?", (0 if notify_email else 1, user["Adopter_Id"]))
        conn.commit()
        conn.close()
        ui.success(f"Email reminders turned {'OFF' if notify_email else 'ON'}.")


# =======================================================================
# ADOPTER DASHBOARD
# =======================================================================

def adopter_notifications_menu(user):
    global current_user
    current_user = user

    while True:
        ui.header(f"Notifications & Vet Locator ({user['Full_Name']})", icon="🐾")
        console.print("[accent]1.[/accent] Find Nearby Veterinarians")
        console.print("[accent]2.[/accent] My Upcoming Vaccinations")
        console.print("[accent]3.[/accent] Notification Preferences")
        console.print("[accent]4.[/accent] Back")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                loc = input(f"Search location [blank = your saved location '{user.get('Location') or '-'}']: ").strip() or user.get("Location", "")
                find_nearby_vets(loc)
            case "2":
                my_upcoming_vaccinations(user)
            case "3":
                notification_preferences(user)
            case "4":
                return
            case _:
                ui.error("Invalid option.")


# =======================================================================
# ADMIN DASHBOARD
# =======================================================================

def admin_notifications_menu(user):
    global current_user
    current_user = user

    while True:
        ui.header(f"Notifications, Vet Directory & Reminders ({user['Full_Name']})", icon="🐾")
        console.print("[accent]1.[/accent] View All Veterinarians          (7.1)")
        console.print("[accent]2.[/accent] Find Vets Near a Location        (7.1)")
        console.print("[accent]3.[/accent] Add Veterinarian                 (7.1)")
        console.print("[accent]4.[/accent] Edit Veterinarian                (7.1)")
        console.print("[accent]5.[/accent] Remove Veterinarian               (7.1)")
        console.print("[accent]6.[/accent] Upcoming Vaccinations Dashboard   (7.2)")
        console.print("[accent]7.[/accent] Send Vaccination Reminders Now    (7.3)")
        console.print("[accent]8.[/accent] Auto-Reminder Timer               (7.5)")
        console.print("[accent]9.[/accent] Back")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                list_all_vets()
            case "2":
                loc = input("Search location: ").strip()
                find_nearby_vets(loc)
            case "3":
                add_veterinarian()
            case "4":
                edit_veterinarian()
            case "5":
                delete_veterinarian()
            case "6":
                upcoming_vaccinations_dashboard()
            case "7":
                send_reminders_now()
            case "8":
                auto_reminder_timer_menu()
            case "9":
                return
            case _:
                ui.error("Invalid option.")

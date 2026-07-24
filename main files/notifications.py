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

from datetime import date, timedelta
from tabulate import tabulate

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
        print("No veterinarians registered yet."); return
    print(tabulate(rows, headers=["ID", "Vet Name", "Clinic", "Location", "Phone", "Specialty"], tablefmt="grid"))


def find_nearby_vets(location):
    """Matches `location` against each vet's Location field in both
    directions (substring either way), so 'Pune' matches 'Pune, MH' and
    vice versa. Falls back to showing every vet (clearly labeled) if
    nothing matches, rather than leaving the user with nothing."""
    location = (location or "").strip().lower()
    all_vets = _rows("SELECT Vet_ID, Name, Clinic_Name, Location, Phone, Specialty FROM Veterinarians ORDER BY Location")

    if not all_vets:
        print("No veterinarians registered in the system yet."); return

    if not location:
        print("No location on file - showing all registered veterinarians instead.\n")
        print(tabulate(all_vets, headers=["ID", "Vet Name", "Clinic", "Location", "Phone", "Specialty"], tablefmt="grid"))
        return

    matches = [v for v in all_vets if location in v[3].lower() or v[3].lower() in location]

    if matches:
        print(f"\nVeterinarians near '{location.title()}':")
        print(tabulate(matches, headers=["ID", "Vet Name", "Clinic", "Location", "Phone", "Specialty"], tablefmt="grid"))
    else:
        print(f"No veterinarians found matching '{location.title()}'. Showing all registered veterinarians instead:\n")
        print(tabulate(all_vets, headers=["ID", "Vet Name", "Clinic", "Location", "Phone", "Specialty"], tablefmt="grid"))


def add_veterinarian():
    print("\n-- Add Veterinarian --")
    name = get_non_empty_input("Vet Name: ")
    clinic = input("Clinic Name (optional): ").strip()
    location = get_non_empty_input("Location (city/area): ")

    while True:
        phone = get_non_empty_input("Phone (10 digits): ")
        if not is_valid_phone(phone):
            print("Invalid phone number. It must be exactly 10 digits."); continue
        break

    while True:
        email = get_non_empty_input("Email: ")
        if not is_valid_email(email):
            print("Invalid email format."); continue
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
            print("Cancelled - no new entry added.")
            return

    cur.execute(
        """INSERT INTO Veterinarians (Name, Clinic_Name, Location, Phone, Email, Specialty)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (name, clinic, location, phone, email, specialty),
    )
    conn.commit()
    conn.close()

    log_activity(current_user["Username"], "admin", f"Added veterinarian '{name}' ({location})")
    print(f"Veterinarian '{name}' added.")


def edit_veterinarian():
    print("\n-- Edit Veterinarian --")
    list_all_vets()
    vet_id = input("Enter Vet ID to edit: ").strip()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM Veterinarians WHERE Vet_ID = ?", (vet_id,))
    record = cur.fetchone()
    if not record:
        print("No veterinarian found with that ID."); conn.close(); return

    _, name, clinic, location, phone, email, specialty = record

    print("\n-- Edit (leave blank to keep current value) --")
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
    print("Veterinarian record updated successfully.")


def delete_veterinarian():
    print("\n-- Remove Veterinarian --")
    list_all_vets()
    vet_id = input("Enter Vet ID to remove: ").strip()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT Name FROM Veterinarians WHERE Vet_ID = ?", (vet_id,))
    row = cur.fetchone()
    if not row:
        print("No veterinarian found with that ID."); conn.close(); return

    cur.execute("DELETE FROM Veterinarians WHERE Vet_ID = ?", (vet_id,))
    conn.commit()
    conn.close()

    log_activity(current_user["Username"], "admin", f"Removed veterinarian '{row[0]}' (ID {vet_id})")
    print(f"Veterinarian '{row[0]}' removed.")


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
    print("\n-- Upcoming Vaccinations Dashboard --")
    days = input("Show vaccinations due in the next how many days? [default 30]: ").strip()
    days = int(days) if days.isdigit() else 30

    rows = _upcoming_vaccinations(days)
    if not rows:
        print(f"No vaccinations due in the next {days} days."); return

    print(tabulate(rows, headers=["Pet Name", "Vaccine", "Due Date", "Days Remaining", "Veterinarian"], tablefmt="grid"))
    log_activity(current_user["Username"], "admin", f"Viewed upcoming vaccinations dashboard ({days}-day window)")


def my_upcoming_vaccinations(user):
    rows = _upcoming_vaccinations(365, adopter_id=user["Adopter_Id"])
    if not rows:
        print("No upcoming vaccinations for your adopted pets."); return
    print("\n-- Your Pets' Upcoming Vaccinations --")
    print(tabulate(rows, headers=["Pet Name", "Vaccine", "Due Date", "Days Remaining", "Veterinarian"], tablefmt="grid"))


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
        print(f"No unsent reminders - nothing due for adopted pets in the next {days_ahead} days.")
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

    print(f"Reminders processed for {len(due)} record(s); {notified} notification(s) sent.")
    if current_user:
        log_activity(current_user["Username"], "admin", f"Ran vaccination reminders ({days_ahead}-day window, {notified} sent)")
    return notified


def send_reminders_now():
    days = input("Send reminders for vaccinations due within how many days? [default 7]: ").strip()
    days = int(days) if days.isdigit() else 7
    run_vaccination_reminders(days_ahead=days)


# =======================================================================
# 7.4  NOTIFICATION PREFERENCES  (Adopter)
# =======================================================================

def notification_preferences(user):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT Notify_Email FROM Adopters WHERE Adopter_Id = ?", (user["Adopter_Id"],))
    (notify_email,) = cur.fetchone()
    conn.close()

    print("\n-- Notification Preferences --")
    print(f"Email reminders: {'ON' if notify_email else 'OFF'}")
    print("1. Toggle Email Reminders")
    print("2. Back")
    choice = input("Select an option: ").strip()

    if choice == "1":
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("UPDATE Adopters SET Notify_Email = ? WHERE Adopter_Id = ?", (0 if notify_email else 1, user["Adopter_Id"]))
        conn.commit()
        conn.close()
        print(f"Email reminders turned {'OFF' if notify_email else 'ON'}.")


# =======================================================================
# ADOPTER DASHBOARD
# =======================================================================

def adopter_notifications_menu(user):
    global current_user
    current_user = user

    while True:
        print(f"\n--- Notifications & Vet Locator ({user['Full_Name']}) ---")
        print("1. Find Nearby Veterinarians")
        print("2. My Upcoming Vaccinations")
        print("3. Notification Preferences")
        print("4. Back")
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
                print("Invalid option.")


# =======================================================================
# ADMIN DASHBOARD
# =======================================================================

def admin_notifications_menu(user):
    global current_user
    current_user = user

    while True:
        print(f"\n--- Notifications, Vet Directory & Reminders ({user['Full_Name']}) ---")
        print("1. View All Veterinarians          (7.1)")
        print("2. Find Vets Near a Location        (7.1)")
        print("3. Add Veterinarian                 (7.1)")
        print("4. Edit Veterinarian                (7.1)")
        print("5. Remove Veterinarian               (7.1)")
        print("6. Upcoming Vaccinations Dashboard   (7.2)")
        print("7. Send Vaccination Reminders Now    (7.3)")
        print("8. Back")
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
                return
            case _:
                print("Invalid option.")

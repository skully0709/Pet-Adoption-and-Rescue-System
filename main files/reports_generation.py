"""
MODULE 6: Administrative Dashboard & Analytics
Access Level: Admin Only
Owner: Shaun
"""

import os
from datetime import date
import matplotlib.pyplot as plt

from db_functions import get_connection, AVAILABLE_SQL, send_email, is_valid_email, log_activity
from pdf_reports import build_pdf_report
import ui
from ui import console


# ---------------------------------------------------------------------
# 6.1  SYSTEM MONITORING
# ---------------------------------------------------------------------

def view_all_users():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT Adopter_Id, Full_Name, Email, Username, Status FROM Adopters")
    adopters = cur.fetchall()
    cur.execute("SELECT Admin_Id, Full_Name, Email, Username, Status FROM Administrators")
    admins = cur.fetchall()
    conn.close()

    ui.section("Adopters")
    ui.table(["ID", "Full Name", "Email", "Username", "Status"], adopters, empty_msg="No adopters found.")
    ui.section("Administrators")
    ui.table(["ID", "Full Name", "Email", "Username", "Status"], admins, empty_msg="No administrators found.")


def view_transactions():
    rows = _fetch_transactions()
    if not rows:
        ui.warn("No transactions yet."); return
    ui.table(TRANSACTIONS_HEADERS, rows)


# ---------------------------------------------------------------------
# 6.2  REPORT GENERATION
# ---------------------------------------------------------------------

AVAILABLE_PETS_HEADERS = ["Pet ID", "Name", "Species", "Breed", "Age", "Health"]
OVERDUE_VACC_HEADERS = ["Pet Name", "Vaccine", "Due Date", "Veterinarian"]
TRANSACTIONS_HEADERS = ["Txn ID", "Pet", "Adopter", "Adoption Date", "Return Date", "Status"]
DONATIONS_HEADERS = ["Donation ID", "Date", "Donor", "Amount", "Payment Method", "Purpose", "Status"]


def _fetch_available_pets():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f"""
        SELECT Pet_ID, Name, Species, Breed, Age, Health_Status
        FROM Pets WHERE {AVAILABLE_SQL}
    """)
    rows = cur.fetchall()
    conn.close()
    return rows


def _fetch_overdue_vaccinations():
    today = str(date.today())
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT p.Name, v.Vaccine_Name, v.Next_Due_Date, v.Veterinarian
        FROM Vaccinations v
        LEFT JOIN Pets p ON v.Pet_ID = p.Pet_ID
        WHERE v.Next_Due_Date IS NOT NULL AND v.Next_Due_Date < ?
        ORDER BY v.Next_Due_Date ASC
    """, (today,))
    rows = cur.fetchall()
    conn.close()
    return rows


def _fetch_transactions():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT t.Transaction_ID, p.Name, a.Full_Name, t.Adoption_Date, t.Return_Date
        FROM Adoption_Transactions t
        LEFT JOIN Pets p ON t.Pet_ID = p.Pet_ID
        LEFT JOIN Adopters a ON t.Adopter_Id = a.Adopter_Id
        ORDER BY t.Transaction_ID DESC
    """)
    rows = cur.fetchall()
    conn.close()
    return [[r[0], r[1], r[2], r[3], r[4] or "-", "Returned" if r[4] else "Active"] for r in rows]


def _fetch_donations():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT d.Donation_ID, d.Donation_Date, COALESCE(a.Full_Name, d.Donor_Name),
               d.Amount, d.Payment_Method, d.Purpose, d.Status
        FROM Donations d
        LEFT JOIN Adopters a ON d.Adopter_Id = a.Adopter_Id
        ORDER BY d.Donation_ID DESC
    """)
    rows = cur.fetchall()
    conn.close()
    return rows


def available_pets_report():
    rows = _fetch_available_pets()
    if not rows:
        ui.warn("No pets currently available."); return
    ui.table(AVAILABLE_PETS_HEADERS, rows)


def overdue_vaccinations_report():
    rows = _fetch_overdue_vaccinations()
    if not rows:
        console.print("No overdue vaccinations."); return
    ui.table(OVERDUE_VACC_HEADERS, rows)


def donations_report():
    rows = _fetch_donations()
    if not rows:
        ui.success("No donations have been recorded yet."); return
    display = [[r[0], r[1], r[2], f"{r[3]:.2f}", r[4], r[5], r[6]] for r in rows]
    ui.table(DONATIONS_HEADERS, display)
    confirmed_total = sum(r[3] for r in rows if r[6] == "Confirmed")
    pending_total = sum(r[3] for r in rows if r[6] == "Pending")
    console.print(f"Confirmed total: {confirmed_total:.2f}" + (f"  |  Pending confirmation: {pending_total:.2f}" if pending_total else ""))


# ---------------------------------------------------------------------
# 6.2b  EMAIL REPORT AS PDF (v0.2)
# ---------------------------------------------------------------------

def _email_report_as_pdf(user, title, headers, rows):
    """Builds a PDF for the given report and emails it to an address the
    admin provides (defaulting to their own account email)."""
    if not rows:
        ui.success(f"No data to report for '{title}' - nothing generated."); return

    default_email = user.get("Email", "")
    prompt = f"Send to email [{default_email}]: " if default_email else "Send to email: "
    to_email = input(prompt).strip() or default_email
    if not is_valid_email(to_email):
        ui.error("Invalid email address. Report not sent."); return

    filepath = build_pdf_report(title, headers, rows, subtitle=f"Requested by {user['Full_Name']}")
    ui.success(f"PDF generated: {filepath}")

    sent = send_email(
        to_email,
        subject=f"{title} - {date.today()}",
        text_body=f"Attached is the '{title}' report generated on {date.today()}.",
        attachment_path=filepath,
        attachment_name=os.path.basename(filepath),
    )
    if sent:
        log_activity(user["Username"], "admin", f"Emailed PDF report '{title}' to {to_email}")


def email_available_pets_report(user):
    _email_report_as_pdf(user, "Available Pets Report", AVAILABLE_PETS_HEADERS, _fetch_available_pets())


def email_overdue_vaccinations_report(user):
    _email_report_as_pdf(user, "Overdue Vaccinations Report", OVERDUE_VACC_HEADERS, _fetch_overdue_vaccinations())


def email_transactions_report(user):
    _email_report_as_pdf(user, "Adoption Transactions Report", TRANSACTIONS_HEADERS, _fetch_transactions())


def email_donations_report(user):
    rows = _fetch_donations()
    display = [[r[0], r[1], r[2], f"{r[3]:.2f}", r[4], r[5], r[6]] for r in rows]
    _email_report_as_pdf(user, "Donations Report", DONATIONS_HEADERS, display)


# ---------------------------------------------------------------------
# 6.3  GRAPHICAL ANALYTICS (Matplotlib)
# ---------------------------------------------------------------------

def plot_adoption_trends():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT strftime('%Y-%m', Adoption_Date) AS Month, COUNT(*)
        FROM Adoption_Transactions
        GROUP BY Month ORDER BY Month
    """)
    rows = cur.fetchall()
    conn.close()

    if not rows:
        console.print("No adoption data to plot."); return

    months = [r[0] for r in rows]
    counts = [r[1] for r in rows]

    plt.figure(figsize=(8, 5))
    plt.plot(months, counts, marker="o")
    plt.title("Monthly Adoption Trends")
    plt.xlabel("Month")
    plt.ylabel("Adoptions")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.show()


def plot_species_distribution():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT Species, COUNT(*) FROM Pets GROUP BY Species")
    rows = cur.fetchall()
    conn.close()

    if not rows:
        console.print("No pet data to plot."); return

    species = [r[0] for r in rows]
    counts = [r[1] for r in rows]

    plt.figure(figsize=(6, 6))
    plt.pie(counts, labels=species, autopct="%1.1f%%")
    plt.title("Pet Species Distribution")
    plt.tight_layout()
    plt.show()


def plot_shelter_occupancy():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT s.Shelter_Name, s.Capacity, COUNT(p.Pet_ID)
        FROM Shelters s LEFT JOIN Pets p ON s.Shelter_ID = p.Shelter_ID
        GROUP BY s.Shelter_ID
    """)
    rows = cur.fetchall()
    conn.close()

    if not rows:
        console.print("No shelter data to plot."); return

    names = [r[0] for r in rows]
    capacity = [r[1] for r in rows]
    occupancy = [r[2] for r in rows]

    x = range(len(names))
    plt.figure(figsize=(8, 5))
    plt.bar(x, capacity, width=0.4, label="Capacity", align="center")
    plt.bar([i + 0.4 for i in x], occupancy, width=0.4, label="Occupancy", align="center")
    plt.xticks([i + 0.2 for i in x], names, rotation=45)
    plt.title("Shelter Capacity vs Occupancy")
    plt.ylabel("Pets")
    plt.legend()
    plt.tight_layout()
    plt.show()


def plot_donations_by_purpose():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT Purpose, SUM(Amount)
        FROM Donations
        WHERE Status = 'Confirmed'
        GROUP BY Purpose ORDER BY SUM(Amount) DESC
    """)
    rows = cur.fetchall()
    conn.close()

    if not rows:
        ui.success("No confirmed donation data to plot."); return

    purposes = [r[0] for r in rows]
    totals = [r[1] for r in rows]

    plt.figure(figsize=(8, 5))
    plt.bar(purposes, totals)
    plt.title("Confirmed Donations by Purpose")
    plt.xlabel("Purpose")
    plt.ylabel("Total Amount")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.show()


# =======================================================================
# ADMIN DASHBOARD
# =======================================================================

def open_dashboard(user):
    while True:
        ui.header(f"Analytics Dashboard ({user['Full_Name']})", icon="🐾")
        console.print("[accent]1.[/accent] View All Users                    (6.1)")
        console.print("[accent]2.[/accent] View All Transactions              (6.1)")
        console.print("[accent]3.[/accent] Available Pets Report              (6.2)")
        console.print("[accent]4.[/accent] Overdue Vaccinations Report        (6.2)")
        console.print("[accent]5.[/accent] Donations Report                   (6.2)")
        console.print("[accent]6.[/accent] Plot Adoption Trends               (6.3)")
        console.print("[accent]7.[/accent] Plot Species Distribution          (6.3)")
        console.print("[accent]8.[/accent] Plot Shelter Occupancy             (6.3)")
        console.print("[accent]9.[/accent] Plot Donations by Purpose          (6.3)")
        console.print("[accent]10.[/accent] Email Available Pets Report (PDF) (6.4)")
        console.print("[accent]11.[/accent] Email Overdue Vaccinations (PDF)  (6.4)")
        console.print("[accent]12.[/accent] Email Transactions Report (PDF)   (6.4)")
        console.print("[accent]13.[/accent] Email Donations Report (PDF)      (6.4)")
        console.print("[accent]14.[/accent] Back")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                view_all_users()
            case "2":
                view_transactions()
            case "3":
                available_pets_report()
            case "4":
                overdue_vaccinations_report()
            case "5":
                donations_report()
            case "6":
                plot_adoption_trends()
            case "7":
                plot_species_distribution()
            case "8":
                plot_shelter_occupancy()
            case "9":
                plot_donations_by_purpose()
            case "10":
                email_available_pets_report(user)
            case "11":
                email_overdue_vaccinations_report(user)
            case "12":
                email_transactions_report(user)
            case "13":
                email_donations_report(user)
            case "14":
                return
            case _:
                ui.error("Invalid option.")

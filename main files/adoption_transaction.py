"""
MODULE 5: Adoption Transaction Management
Real-Time Pet Adoption & Rescue Management System
Access Level: Admin (Process & Approve) | Adopter (Request & View History)
Owner: Nishtha

"""

from datetime import date

from db_functions import get_connection, log_activity, is_medically_ineligible, AVAILABLE_SQL
import ui
from ui import console

# Set once when a dashboard opens; every other function reads from this.
current_user = None


# ---------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------

def pet_exists(pet_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT Pet_ID, Name, Adoption_Status, Health_Status FROM Pets WHERE Pet_ID = ?", (pet_id,))
    row = cur.fetchone()
    conn.close()
    return row


def list_available_pets():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f"SELECT Pet_ID, Name, Species, Breed, Adoption_Status FROM Pets WHERE {AVAILABLE_SQL}")
    rows = cur.fetchall()
    conn.close()

    if not rows:
        ui.warn("No pets are currently available."); return
    ui.table(["Pet ID", "Name", "Species", "Breed", "Status"], rows)


def list_pending_pets():
 
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT p.Pet_ID, p.Name, p.Species, p.Breed, p.Adoption_Status,
               a.Username, a.Full_Name
        FROM Pets p
        LEFT JOIN Adopters a ON p.Requested_By = a.Adopter_Id
        WHERE p.Adoption_Status = 'Pending'
    """)
    rows = cur.fetchall()
    conn.close()

    if not rows:
        ui.warn("No pending adoption requests."); return None

    display = [[r[0], r[1], r[2], r[3], r[4], r[6] or "(no requester on file)"] for r in rows]
    ui.table(["Pet ID", "Name", "Species", "Breed", "Status", "Requested By"], display)
    return rows


def find_adopter_by_username(username):
    conn = get_connection()
    conn.row_factory = None
    cur = conn.cursor()
    cur.execute("SELECT Adopter_Id, Full_Name, Username FROM Adopters WHERE Username = ?", (username,))
    row = cur.fetchone()
    conn.close()
    return row


def has_active_transaction(pet_id):
    """True if this pet already has an un-returned (active) adoption."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT 1 FROM Adoption_Transactions WHERE Pet_ID = ? AND Return_Date IS NULL",
        (pet_id,),
    )
    row = cur.fetchone()
    conn.close()
    return row is not None


def _reentry_status(pet_id):
    """Status to give a pet that's coming back into the pool (return, reject).
    Available unless it's been flagged medically ineligible in the meantime."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT Health_Status FROM Pets WHERE Pet_ID = ?", (pet_id,))
    row = cur.fetchone()
    conn.close()
    if row and is_medically_ineligible(row[0]):
        return "Unavailable"
    return "Available"


# ---------------------------------------------------------------------
# 5.1 / 5.2  ADOPTER SIDE - REQUEST ADOPTION
# ---------------------------------------------------------------------

def request_adoption():
    ui.section("Request Adoption")
    list_available_pets()
    pet_id = input("Enter Pet ID you'd like to adopt: ").strip()

    pet = pet_exists(pet_id)
    if not pet:
        console.print("No pet found with that ID."); return

    # 5.2.1 Availability Check
    if pet[2] != "Available":
        ui.error(f"{pet[1]} is not currently available (status: {pet[2]})."); return
    if is_medically_ineligible(pet[3]):
        ui.error(f"{pet[1]} is medically ineligible for adoption."); return
    if has_active_transaction(pet_id):
        ui.error(f"{pet[1]} already has an active adoption on record - the status is out of sync. Contact an administrator."); return

    conn = get_connection()
    cur = conn.cursor()
    
    cur.execute(
        "UPDATE Pets SET Adoption_Status = 'Pending', Requested_By = ? WHERE Pet_ID = ?",
        (current_user["Adopter_Id"], pet_id),
    )
    conn.commit()
    conn.close()

    log_activity(current_user["Username"], "adopter", f"Requested adoption for Pet ID {pet_id}")
    ui.success(f"Adoption request submitted for {pet[1]}. An administrator will review it shortly.")


# ---------------------------------------------------------------------
# ADOPTER SIDE - VIEW HISTORY
# ---------------------------------------------------------------------

def view_my_adoption_history():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT t.Transaction_ID, p.Name, t.Adoption_Date, t.Return_Date
        FROM Adoption_Transactions t
        LEFT JOIN Pets p ON t.Pet_ID = p.Pet_ID
        WHERE t.Adopter_Id = ?
        ORDER BY t.Transaction_ID DESC
    """, (current_user["Adopter_Id"],))
    rows = cur.fetchall()
    conn.close()

    if not rows:
        console.print("You have no adoption history yet."); return

    display = [[r[0], r[1], r[2], r[3] or "-", "Returned" if r[3] else "Active"] for r in rows]
    ui.table(["Transaction ID", "Pet", "Adoption Date", "Return Date", "Status"], display)


def return_my_pet():
    """Lets an adopter return one of their own currently-adopted pets.
    Scoped to their own Adopter_Id only - they can't return anyone else's."""
    ui.section("Return a Pet")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT t.Transaction_ID, p.Pet_ID, p.Name
        FROM Adoption_Transactions t
        LEFT JOIN Pets p ON t.Pet_ID = p.Pet_ID
        WHERE t.Adopter_Id = ? AND t.Return_Date IS NULL
    """, (current_user["Adopter_Id"],))
    active = cur.fetchall()
    conn.close()

    if not active:
        ui.warn("You have no active adoptions to return."); return

    ui.table(["Transaction ID", "Pet ID", "Pet Name"], active)
    transaction_id = input("Enter the Transaction ID for the pet you're returning: ").strip()

    match = next((row for row in active if str(row[0]) == transaction_id), None)
    if not match:
        console.print("That transaction ID isn't one of your active adoptions."); return

    pet_id = match[1]
    return_date = str(date.today())
    new_status = _reentry_status(pet_id)

    conn = get_connection()
    cur = conn.cursor()
    # 5.3.2 History Tracking: fill in Return_Date, never delete the row
    cur.execute(
        "UPDATE Adoption_Transactions SET Return_Date = ? WHERE Transaction_ID = ?",
        (return_date, transaction_id),
    )
    cur.execute("UPDATE Pets SET Adoption_Status = ? WHERE Pet_ID = ?", (new_status, pet_id))
    conn.commit()
    conn.close()

    log_activity(current_user["Username"], "adopter", f"Returned Pet ID {pet_id}")
    if new_status == "Available":
        ui.success(f"{match[2]} has been returned and is now marked Available again.")
    else:
        ui.error(f"{match[2]} has been returned. It is currently flagged medically ineligible, so it's marked Unavailable rather than Available.")


# ---------------------------------------------------------------------
# 5.1 / 5.2  ADMIN SIDE - PROCESS ADOPTION REQUESTS
# ---------------------------------------------------------------------

def view_pending_requests():
    ui.section("Pending Adoption Requests")
    list_pending_pets()


def process_adoption():
    ui.section("Process Adoption Request")
    pending = list_pending_pets()
    if not pending:
        return

    pet_id = input("Enter Pet ID to finalize: ").strip()
    pet = pet_exists(pet_id)
    if not pet:
        console.print("No pet found with that ID."); return

    # 5.2.1 Availability Check (must still be Pending, not already grabbed)
    if pet[2] != "Pending":
        ui.error(f"{pet[1]} is not awaiting approval (status: {pet[2]})."); return
    if is_medically_ineligible(pet[3]):
        ui.error(f"{pet[1]} was flagged medically ineligible after this request was made and cannot be finalized."); return

    # 5.2.2 Duplicate Check
    if has_active_transaction(pet_id):
        ui.error(f"{pet[1]} already has an active adoption on record."); return

  
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT Requested_By FROM Pets WHERE Pet_ID = ?", (pet_id,))
    requested_by = cur.fetchone()
    conn.close()
    requested_by = requested_by[0] if requested_by else None

    if requested_by:
        conn = get_connection()
        conn.row_factory = None
        cur = conn.cursor()
        cur.execute("SELECT Adopter_Id, Full_Name, Username FROM Adopters WHERE Adopter_Id = ?", (requested_by,))
        adopter = cur.fetchone()
        conn.close()
        if not adopter:
            console.print("The adopter who requested this pet no longer has an account.")
            requested_by = None

    if not requested_by:
        username = input("No requester on file - enter the Adopter's Username to link this adoption to: ").strip()
        adopter = find_adopter_by_username(username)
        if not adopter:
            console.print("No adopter found with that username."); return
    else:
        ui.info(f"Linking this adoption to the adopter who requested it: {adopter[1]} ({adopter[2]})")
        confirm = input("Confirm this is correct? (Y/N): ").strip().upper()
        if confirm != "Y":
            console.print("Adoption not processed."); return

    adoption_date = str(date.today())

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO Adoption_Transactions (Pet_ID, Adopter_Id, Adoption_Date) VALUES (?, ?, ?)",
        (pet_id, adopter[0], adoption_date),
    )

    cur.execute("UPDATE Pets SET Adoption_Status = 'Adopted', Requested_By = NULL WHERE Pet_ID = ?", (pet_id,))
    conn.commit()
    conn.close()

    log_activity(current_user["Username"], "admin", f"Approved adoption of Pet ID {pet_id} by {adopter[2]}")
    ui.success(f"Adoption finalized: {pet[1]} -> {adopter[1]} ({adoption_date}).")


def reject_adoption_request():

    ui.section("Reject Adoption Request")
    pending = list_pending_pets()
    if not pending:
        return

    pet_id = input("Enter Pet ID to reject: ").strip()
    pet = pet_exists(pet_id)
    if not pet:
        console.print("No pet found with that ID."); return
    if pet[2] != "Pending":
        ui.error(f"{pet[1]} is not awaiting approval (status: {pet[2]})."); return

    conn = get_connection()
    cur = conn.cursor()
    new_status = _reentry_status(pet_id)
    cur.execute(
        "UPDATE Pets SET Adoption_Status = ?, Requested_By = NULL WHERE Pet_ID = ?",
        (new_status, pet_id),
    )
    conn.commit()
    conn.close()

    log_activity(current_user["Username"], "admin", f"Rejected adoption request for Pet ID {pet_id}")
    if new_status == "Available":
        ui.warn(f"Request for {pet[1]} has been rejected. The pet is Available again.")
    else:
        ui.error(f"Request for {pet[1]} has been rejected. The pet is currently flagged medically ineligible, so it's marked Unavailable.")


# ---------------------------------------------------------------------
# 5.3  ADMIN SIDE - RETURN MANAGEMENT
# ---------------------------------------------------------------------

def process_return():
    ui.section("Process Pet Return")
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT Pet_ID, Name, Species, Breed FROM Pets WHERE Adoption_Status = 'Adopted'")
    adopted = cur.fetchall()
    conn.close()

    if not adopted:
        ui.success("No pets are currently marked as adopted."); return
    ui.table(["Pet ID", "Name", "Species", "Breed"], adopted)

    pet_id = input("Enter Pet ID being returned: ").strip()
    pet = pet_exists(pet_id)
    if not pet:
        console.print("No pet found with that ID."); return
    if pet[2] != "Adopted":
        ui.error(f"{pet[1]} is not currently marked as adopted."); return

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT Transaction_ID FROM Adoption_Transactions WHERE Pet_ID = ? AND Return_Date IS NULL",
        (pet_id,),
    )
    active = cur.fetchone()
    if not active:
        ui.warn("No active adoption transaction found for this pet."); conn.close(); return

    return_date = str(date.today())
    new_status = _reentry_status(pet_id)
    # 5.3.2 History Tracking: fill in Return_Date, never delete the row
    cur.execute(
        "UPDATE Adoption_Transactions SET Return_Date = ? WHERE Transaction_ID = ?",
        (return_date, active[0]),
    )
    cur.execute("UPDATE Pets SET Adoption_Status = ? WHERE Pet_ID = ?", (new_status, pet_id))
    conn.commit()
    conn.close()

    log_activity(current_user["Username"], "admin", f"Processed return of Pet ID {pet_id}")
    if new_status == "Available":
        ui.success(f"{pet[1]} has been marked as returned and is now Available again.")
    else:
        ui.error(f"{pet[1]} has been marked as returned. It is currently flagged medically ineligible, so it's marked Unavailable rather than Available.")


def view_all_transactions():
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

    if not rows:
        console.print("No adoption transactions yet."); return

    display = [[r[0], r[1], r[2], r[3], r[4] or "-", "Returned" if r[4] else "Active"] for r in rows]
    ui.table(["Transaction ID", "Pet", "Adopter", "Adoption Date", "Return Date", "Status"], display)


# =======================================================================
# ADOPTER DASHBOARD
# =======================================================================

def adopter_adoption_dashboard(user):
    global current_user
    current_user = user

    while True:
        ui.header(f"Adoption ({current_user['Full_Name']})", icon="🐾")
        console.print("[accent]1.[/accent] Request Adoption                 (5.1 / 5.2)")
        console.print("[accent]2.[/accent] View My Adoption History")
        console.print("[accent]3.[/accent] Return a Pet                      (5.3)")
        console.print("[accent]4.[/accent] Back")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                request_adoption()
            case "2":
                view_my_adoption_history()
            case "3":
                return_my_pet()
            case "4":
                return
            case _:
                ui.error("Invalid option.")


# =======================================================================
# ADMIN DASHBOARD
# =======================================================================

def admin_adoption_dashboard(user):
    global current_user
    current_user = user

    while True:
        ui.header(f"Manage Adoptions ({current_user['Full_Name']})", icon="🐾")
        console.print("[accent]1.[/accent] View Pending Adoption Requests")
        console.print("[accent]2.[/accent] Process Adoption Request          (5.1 / 5.2)")
        console.print("[accent]3.[/accent] Reject Adoption Request")
        console.print("[accent]4.[/accent] Process Pet Return                 (5.3)")
        console.print("[accent]5.[/accent] View All Adoption Transactions")
        console.print("[accent]6.[/accent] Back")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                view_pending_requests()
            case "2":
                process_adoption()
            case "3":
                reject_adoption_request()
            case "4":
                process_return()
            case "5":
                view_all_transactions()
            case "6":
                return
            case _:
                ui.error("Invalid option.")
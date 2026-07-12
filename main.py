"""
MODULE 1: System Access & User Management
Real-Time Pet Adoption & Rescue Management System

Database : SQLite (petadoption.db)  -- shared by every module, same file
Libraries: sqlite3 (built-in), hashlib (built-in), tabulate (for tables)

--------------------------------------------------------------------------
HOW TO PLUG IN MODULES 2-5 (already imported below via wildcard imports)
--------------------------------------------------------------------------
Modules 2-5 are already imported at the top of this file:

    from pet_management import *        # Module 2
    from vaccinations import *          # Module 4
    from adoption_transaction import *  # Module 5
    from search_menu import *           # Module 3

Because these are wildcard imports, every function defined in those files
is already available directly in this file's namespace (no dot-prefix
needed). At each "# >>> INTEGRATION POINT" marker below, replace the
placeholder print() with the real function call from that module, e.g.:

    case "1":
        browse_pets(user)      # whatever the real function is named

NOTE: the exact function names in pet_management.py, vaccinations.py,
adoption_transaction.py and search_menu.py were not provided, so the
placeholders below are left as clearly marked TODOs. Swap each one for
the actual function name/signature from the corresponding file.

Every module should use get_connection() from this file so all modules
read/write the same petadoption.db database, and call log_activity() so
every action lands in the same Activity_log table.
--------------------------------------------------------------------------
"""

from pet_management import *
from vaccinations import *
from adoption_transaction import *
from search_menu import *

import sqlite3
import hashlib
import random
import smtplib
from email.mime.text import MIMEText
from tabulate import tabulate

DB_NAME = "petadoption.db"

# ---- SMTP settings: fill these in with a real sender account ----
# Gmail example: use an "App Password", not your normal Gmail password.
# (Google Account -> Security -> 2-Step Verification -> App Passwords)
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "gamesharing71@gmail.com"
SENDER_PASSWORD = "kbqa hkvi dlfn tjhb"


ROLE_PERMISSIONS = {
    "admin": [1, 2, 3, 4, 5, 6],
    "adopter": [1, 2, 3, 4, 5],
}



# DATABASE SETUP


def get_connection():

    return sqlite3.connect(DB_NAME)


# def create_tables():
#     conn = get_connection()
#     cur = conn.cursor()

#     cur.execute("""
#         CREATE TABLE IF NOT EXISTS Adopters (
#             Adopter_Id INTEGER PRIMARY KEY AUTOINCREMENT,
#             Full_Name TEXT,
#             Email TEXT UNIQUE,
#             Phone TEXT,
#             Location TEXT,
#             Username TEXT UNIQUE,
#             Password_Hash TEXT,
#             Status TEXT DEFAULT 'active'
#         )
#     """)

#     cur.execute("""
#         CREATE TABLE IF NOT EXISTS Administrators (
#             Admin_Id INTEGER PRIMARY KEY AUTOINCREMENT,
#             Full_Name TEXT,
#             Email TEXT UNIQUE,
#             Phone TEXT,
#             Username TEXT UNIQUE,
#             Password_Hash TEXT,
#             Status TEXT DEFAULT 'active',
#             Granted_By TEXT
#         )
#     """)

#     cur.execute("""
#         CREATE TABLE IF NOT EXISTS Activity_log (
#             Log_Id INTEGER PRIMARY KEY AUTOINCREMENT,
#             Username TEXT,
#             Role TEXT,
#             Action TEXT,
#             Log_Time TEXT DEFAULT CURRENT_TIMESTAMP
#         )
#     """)

#     conn.commit()
#     conn.close()


# ---------------------------------------------------------------------
# SIMPLE HELPERS (password, validation, logging)
# ---------------------------------------------------------------------

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def verify_password(password, hashed):
    return hash_password(password) == hashed


def is_valid_email(email):
    return "@" in email and "." in email


def is_valid_phone(phone):
    return phone.isdigit() and len(phone) == 10


def is_strong_password(password):
    has_letter = any(c.isalpha() for c in password)
    has_digit = any(c.isdigit() for c in password)
    return len(password) >= 8 and has_letter and has_digit


def generate_code():
    return str(random.randint(1000, 9999))


def send_verification_email(to_email, code):
    """Sends the 6-digit code to the user's real email address via SMTP."""
    message = MIMEText(f"Your verification code is: {code}")
    message["Subject"] = "Pet Adoption System - Verification Code"
    message["From"] = SENDER_EMAIL
    message["To"] = to_email

    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=10) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, to_email, message.as_string())
        print(f"Verification code sent to {to_email}.")
    except Exception as e:
        print(f"Could not send email ({e}).")


def log_activity(username, role, action):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO Activity_log (Username, Role, Action) VALUES (?, ?, ?)",
        (username, role, action),
    )
    conn.commit()
    conn.close()


def table_name(role):
    return "Administrators" if role == "admin" else "Adopters"


def id_column(role):
    return "Admin_Id" if role == "admin" else "Adopter_Id"


def find_user(identifier, role):
    """Returns the user row as a dictionary, or None."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        f"SELECT * FROM {table_name(role)} WHERE Username = ? OR Email = ?",
        (identifier, identifier),
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def username_or_email_exists(username, email):
    conn = get_connection()
    cur = conn.cursor()
    for table in ("Adopters", "Administrators"):
        cur.execute(
            f"SELECT 1 FROM {table} WHERE Username = ? OR Email = ?",
            (username, email),
        )
        if cur.fetchone():
            conn.close()
            return True
    conn.close()
    return False


# ---------------------------------------------------------------------
# 1.1  SYSTEM ENTRY & ROLE SELECTION
# ---------------------------------------------------------------------

def main_menu():
    print("\n===== PET ADOPTION & RESCUE MANAGEMENT SYSTEM =====")
    print("1. Login as Adopter")
    print("2. Login as Administrator")
    print("3. Create Account")
    choice = input("Select an option: ").strip()

    match choice:
        case "1":
            login("adopter")
        case "2":
            login("admin")
        case "3":
            register_adopter()
            main_menu()
        case _:
            print("Invalid option.")
            main_menu()


# ---------------------------------------------------------------------
# 1.2  ADOPTER REGISTRATION
# ---------------------------------------------------------------------

def register_adopter():
    print("\n-- Adopter Registration --")
    full_name = input("Full Name: ").strip()
    email = input("Email Address: ").strip()
    phone = input("Phone Number (10 digits): ").strip()
    location = input("Location/Address: ").strip()
    username = input("Choose a Username: ").strip()
    password = input("Set a Password: ").strip()
    confirm = input("Confirm Password: ").strip()

    if not is_valid_email(email):
        print("Invalid email format."); return
    if not is_valid_phone(phone):
        print("Invalid phone number."); return
    if password != confirm:
        print("Passwords do not match."); return
    if not is_strong_password(password):
        print("Password needs 8+ characters with letters and numbers."); return
    if username_or_email_exists(username, email):
        print("Username or email already in use."); return

    # send a real verification code to the adopter's email
    code = generate_code()
    send_verification_email(email, code)
    entered = input("Enter the verification code: ").strip()
    if entered != code:
        print("Verification failed. Registration cancelled."); return

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO Adopters (Full_Name, Email, Phone, Location, Username, Password_Hash)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (full_name, email, phone, location, username, hash_password(password)),
    )
    conn.commit()
    conn.close()

    log_activity(username, "adopter", "Account registered")
    print(f"Registration successful! Welcome, {full_name}.")


# ---------------------------------------------------------------------
# 1.3  LOGIN
# ---------------------------------------------------------------------

def login(role):
    print(f"\n-- {role.capitalize()} Login --")
    identifier = input("Username or Email: ").strip()
    password = input("Password: ").strip()

    user = find_user(identifier, role)
    if not user:
        print("Account not found."); return
    if user["Status"] == "inactive":
        print("This account is deactivated."); return
    if not verify_password(password, user["Password_Hash"]):
        print("Incorrect password."); return

    # send a real verification code to confirm it's really the account owner
    code = generate_code()
    send_verification_email(user["Email"], code)
    entered = input("Enter the verification code: ").strip()
    if entered != code:
        print("Verification failed. Login cancelled."); return

    log_activity(user["Username"], role, "Logged in")
    print(f"\nLogin successful. Welcome, {user['Full_Name']}!")

    if role == "admin":
        admin_dashboard(user)
    else:
        adopter_dashboard(user)


# ---------------------------------------------------------------------
# 1.4  PROFILE MANAGEMENT (shared helpers)
# ---------------------------------------------------------------------

def view_profile(user):
    rows = [
        ["Full Name", user["Full_Name"]],
        ["Email", user["Email"]],
        ["Phone", user["Phone"]],
        ["Location", user.get("Location", "-")],
        ["Username", user["Username"]],
        ["Status", user["Status"]],
    ]
    print(tabulate(rows, headers=["Field", "Value"], tablefmt="grid"))


def edit_profile(user, role):
    print("\n-- Edit Profile (leave blank to keep current value) --")
    full_name = input(f"Full Name [{user['Full_Name']}]: ").strip() or user["Full_Name"]
    email = input(f"Email [{user['Email']}]: ").strip() or user["Email"]
    phone = input(f"Phone [{user['Phone']}]: ").strip() or user["Phone"]
    location = input(f"Location [{user.get('Location', '-')}]: ").strip() or user.get("Location", "")

    if not is_valid_email(email) or not is_valid_phone(phone):
        print("Invalid email or phone. Update cancelled."); return user

    conn = get_connection()
    cur = conn.cursor()
    if role == "adopter":
        cur.execute(
            "UPDATE Adopters SET Full_Name=?, Email=?, Phone=?, Location=? WHERE Username=?",
            (full_name, email, phone, location, user["Username"]),
        )
    else:
        cur.execute(
            "UPDATE Administrators SET Full_Name=?, Email=?, Phone=? WHERE Username=?",
            (full_name, email, phone, user["Username"]),
        )
    conn.commit()
    conn.close()

    user.update({"Full_Name": full_name, "Email": email, "Phone": phone, "Location": location})
    log_activity(user["Username"], role, "Profile updated")
    print("Profile updated successfully.")
    return user


# ---------------------------------------------------------------------
# 1.5  PASSWORD & SECURITY
# ---------------------------------------------------------------------

def change_password(user, role):
    current = input("Current Password: ").strip()
    if not verify_password(current, user["Password_Hash"]):
        print("Current password is incorrect."); return

    new_pw = input("New Password: ").strip()
    confirm = input("Confirm New Password: ").strip()
    if new_pw != confirm:
        print("Passwords do not match."); return
    if not is_strong_password(new_pw):
        print("Password needs 8+ characters with letters and numbers."); return

    new_hash = hash_password(new_pw)
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {table_name(role)} SET Password_Hash=? WHERE Username=?",
        (new_hash, user["Username"]),
    )
    conn.commit()
    conn.close()

    user["Password_Hash"] = new_hash
    log_activity(user["Username"], role, "Password changed")
    print("Password changed successfully.")


def forgot_password(role):
    identifier = input("Enter your registered Username or Email: ").strip()
    user = find_user(identifier, role)
    if not user:
        print("No matching account found."); return

    code = generate_code()
    send_verification_email(user["Email"], code)
    entered = input("Enter the verification code: ").strip()
    if entered != code:
        print("Verification failed."); return

    new_pw = input("Enter New Password: ").strip()
    if not is_strong_password(new_pw):
        print("Password needs 8+ characters with letters and numbers."); return

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {table_name(role)} SET Password_Hash=? WHERE Username=?",
        (hash_password(new_pw), user["Username"]),
    )
    conn.commit()
    conn.close()

    log_activity(user["Username"], role, "Password reset via recovery")
    print("Password reset successful. You can now log in.")


# ---------------------------------------------------------------------
# 1.6  ADMINISTRATOR PRIVILEGE MANAGEMENT
# ---------------------------------------------------------------------

def elevate_to_admin(admin_user):
    username = input("Enter the username of the Adopter to elevate: ").strip()
    target = find_user(username, "adopter")
    if not target:
        print("Adopter not found."); return

    conn = get_connection()
    cur = conn.cursor()

    # remove from Adopters, add to Administrators
    cur.execute("DELETE FROM Adopters WHERE Username=?", (username,))
    cur.execute(
        """INSERT INTO Administrators (Full_Name, Email, Phone, Username, Password_Hash, Granted_By)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (target["Full_Name"], target["Email"], target["Phone"],
         target["Username"], target["Password_Hash"], admin_user["Username"]),
    )
    conn.commit()
    conn.close()

    log_activity(admin_user["Username"], "admin", f"Elevated {username} to Admin")
    print(f"{target['Full_Name']} has been elevated to Administrator.")


def create_admin_directly(admin_user):
    print("\n-- Register New Administrator --")
    full_name = input("Full Name: ").strip()
    email = input("Email Address: ").strip()
    phone = input("Phone Number: ").strip()
    username = input("Username: ").strip()
    password = input("Password: ").strip()

    if not is_valid_email(email) or not is_valid_phone(phone):
        print("Invalid email or phone."); return
    if username_or_email_exists(username, email):
        print("Username or email already in use."); return
    if not is_strong_password(password):
        print("Password needs 8+ characters with letters and numbers."); return

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO Administrators (Full_Name, Email, Phone, Username, Password_Hash, Granted_By)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (full_name, email, phone, username, hash_password(password), admin_user["Username"]),
    )
    conn.commit()
    conn.close()

    log_activity(admin_user["Username"], "admin", f"Created new admin {username}")
    print(f"Administrator '{full_name}' created successfully.")


# ---------------------------------------------------------------------
# 1.7  MODULE ACCESS & AUTHORIZATION
# ---------------------------------------------------------------------

def check_access(role, module_number):
    """Other modules call this before running a protected action.
    Example: if not check_access(role, 6): return
    """
    return module_number in ROLE_PERMISSIONS.get(role, [])


def get_menu(role):
    """Returns the module numbers a role is allowed to see."""
    return ROLE_PERMISSIONS.get(role, [])


# ---------------------------------------------------------------------
# 1.8  ACCOUNT STATUS & ACTIVITY
# ---------------------------------------------------------------------

def set_account_status(username, role, new_status):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {table_name(role)} SET Status=? WHERE Username=?",
        (new_status, username),
    )
    conn.commit()
    conn.close()
    log_activity(username, role, f"Account set to {new_status}")
    print(f"Account '{username}' is now {new_status}.")


def delete_account(user, role):
    confirm = input(f"Type 'DELETE' to permanently delete account '{user['Username']}': ").strip()
    if confirm != "DELETE":
        print("Deletion cancelled."); return False

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f"DELETE FROM {table_name(role)} WHERE Username=?", (user["Username"],))
    conn.commit()
    conn.close()

    log_activity(user["Username"], role, "Account deleted")
    print("Account deleted successfully.")
    return True


def view_activity_log(username):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT Log_Time, Action FROM Activity_log WHERE Username=? ORDER BY Log_Time DESC",
        (username,),
    )
    rows = cur.fetchall()
    conn.close()

    if not rows:
        print("No activity recorded yet."); return
    print(tabulate(rows, headers=["Timestamp", "Action"], tablefmt="grid"))


def list_users(role):
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(f"SELECT * FROM {table_name(role)}")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()

    if not rows:
        print(f"No {role}s found."); return
    table = [[r[id_column(role)], r["Full_Name"], r["Email"], r["Username"], r["Status"]] for r in rows]
    print(tabulate(table, headers=["ID", "Full Name", "Email", "Username", "Status"], tablefmt="grid"))


# =======================================================================
# ADOPTER DASHBOARD  --  grouped top-level menu -> submenus via match-case
# =======================================================================

def adopter_dashboard(user):
    while True:
        print(f"\n===== ADOPTER DASHBOARD ({user['Full_Name']}) =====")
        print("1. My Account")
        print("2. Pets & Adoption")
        print("3. Logout")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                if adopter_account_menu(user) == "deleted":
                    return
            case "2":
                adopter_pets_menu(user)
            case "3":
                print("Logged out.")
                return
            case _:
                print("Invalid option.")


def adopter_account_menu(user):
    """Returns 'deleted' if the account was deleted, so the caller can log out."""
    while True:
        print(f"\n--- My Account ({user['Full_Name']}) ---")
        print("1. View Profile")
        print("2. Edit Profile")
        print("3. Change Password")
        print("4. View My Activity Log")
        print("5. Deactivate My Account")
        print("6. Delete My Account")
        print("7. Back")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                view_profile(user)
            case "2":
                user = edit_profile(user, "adopter")
            case "3":
                change_password(user, "adopter")
            case "4":
                view_activity_log(user["Username"])
            case "5":
                set_account_status(user["Username"], "adopter", "inactive")
                return "deleted"  # deactivated -> also kick back to login
            case "6":
                if delete_account(user, "adopter"):
                    return "deleted"
            case "7":
                return
            case _:
                print("Invalid option.")


def adopter_pets_menu(user):
    while True:
        print(f"\n--- Pets & Adoption ({user['Full_Name']}) ---")
        print("1. Browse Available Pets            (Module 2 - read-only)")
        print("2. Search & Filter Pets              (Module 3)")
        print("3. View Pet Vaccination Records      (Module 4 - read-only)")
        print("4. Request Adoption                  (Module 5)")
        print("5. View My Adoption History           (Module 5)")
        print("6. Back")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                pet_management_menu()  # >>> INTEGRATION POINT - Module 2 (pet_management.py)

            case "2":
                # >>> INTEGRATION POINT - Module 3 (search_menu.py)
                search_menu

            case "3":
                # >>> INTEGRATION POINT - Module 4 (vaccinations.py)
               
                print("[Module 4 not connected yet] View Vaccination Records goes here.")
            case "4":
                # >>> INTEGRATION POINT - Module 5 (adoption_transaction.py)
                # TODO: replace with the real request-adoption function name, e.g. request_adoption(user)
                print("[Module 5 not connected yet] Request Adoption goes here.")
            case "5":
                # >>> INTEGRATION POINT - Module 5 (adoption_transaction.py)
                # TODO: replace with the real history function name, e.g. view_my_adoptions(user)
                print("[Module 5 not connected yet] View My Adoption History goes here.")
            case "6":
                return
            case _:
                print("Invalid option.")


# =======================================================================
# ADMIN DASHBOARD  --  grouped top-level menu -> submenus via match-case
# =======================================================================

def admin_dashboard(user):
    while True:
        print(f"\n===== ADMIN DASHBOARD ({user['Full_Name']}) =====")
        print("1. My Account")
        print("2. User Management")
        print("3. Pets, Medical & Adoptions")
        print("4. Analytics Dashboard")
        print("5. Logout")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                user = admin_account_menu(user)
            case "2":
                admin_user_management_menu(user)
            case "3":
                admin_pets_menu(user)
            case "4":
                # >>> INTEGRATION POINT - Module 6
                # TODO: replace with the real analytics dashboard function, e.g. open_dashboard(user)
                print("[Module 6 not connected yet] Analytics Dashboard goes here.")
            case "5":
                print("Logged out.")
                return
            case _:
                print("Invalid option.")


def admin_account_menu(user):
    while True:
        print(f"\n--- My Account ({user['Full_Name']}) ---")
        print("1. View Profile")
        print("2. Edit Profile")
        print("3. Change Password")
        print("4. View My Activity Log")
        print("5. Back")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                view_profile(user)
            case "2":
                user = edit_profile(user, "admin")
            case "3":
                change_password(user, "admin")
            case "4":
                view_activity_log(user["Username"])
            case "5":
                return user
            case _:
                print("Invalid option.")


def admin_user_management_menu(user):
    while True:
        print(f"\n--- User Management ({user['Full_Name']}) ---")
        print("1. Elevate Adopter to Admin")
        print("2. Register New Admin Directly")
        print("3. View All Adopters")
        print("4. View All Admins")
        print("5. Activate/Deactivate a User")
        print("6. Back")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                elevate_to_admin(user)
            case "2":
                create_admin_directly(user)
            case "3":
                list_users("adopter")
            case "4":
                list_users("admin")
            case "5":
                target = input("Username to update: ").strip()
                target_role = input("Role (adopter/admin): ").strip().lower()
                action = input("Activate or Deactivate? (a/d): ").strip().lower()
                set_account_status(target, target_role, "active" if action == "a" else "inactive")
            case "6":
                return
            case _:
                print("Invalid option.")


def admin_pets_menu(user):
    while True:
        print(f"\n--- Pets, Medical & Adoptions ({user['Full_Name']}) ---")
        print("1. Manage Pet Inventory              (Module 2)")
        print("2. Search Pets                        (Module 3)")
        print("3. Manage Vaccination Records         (Module 4)")
        print("4. Process Adoption Requests          (Module 5)")
        print("5. Back")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                # >>> INTEGRATION POINT - Module 2 (pet_management.py)
                # TODO: replace with the real admin CRUD function, e.g. manage_pets(user)
                print("[Module 2 not connected yet] Manage Pet Inventory goes here.")
            case "2":
                # >>> INTEGRATION POINT - Module 3 (search_menu.py)
                # TODO: replace with the real search function name, e.g. search_pets(user)
                print("[Module 3 not connected yet] Search Pets goes here.")
            case "3":
                # >>> INTEGRATION POINT - Module 4 (vaccinations.py)
                # TODO: replace with the real admin CRUD function, e.g. manage_vaccinations(user)
                print("[Module 4 not connected yet] Manage Vaccination Records goes here.")
            case "4":
                # >>> INTEGRATION POINT - Module 5 (adoption_transaction.py)
                # TODO: replace with the real admin processing function, e.g. process_adoptions(user)
                print("[Module 5 not connected yet] Process Adoption Requests goes here.")
            case "5":
                return
            case _:
                print("Invalid option.")


# ---------------------------------------------------------------------
# ENTRY POINT
# ---------------------------------------------------------------------

def main():
    create_tables()
    main_menu()


if __name__ == "__main__":
    main()
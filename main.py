"""
MODULE 1: System Access & User Management
Real-Time Pet Adoption & Rescue Management System

Database : SQLite (pet_system.db)  -- shared by every module, same file
Libraries: sqlite3 (built-in), hashlib (built-in), tabulate (for tables)

No login sessions are kept - the logged-in user is simply passed as a normal
Python variable from function to function. Other modules can reuse the
functions below directly, e.g.:

    from module1_auth import get_connection, check_access

--------------------------------------------------------------------------
HOW TO PLUG IN MODULES 2-6
--------------------------------------------------------------------------
Each other module should expose ONE main function per feature, taking the
logged-in `user` dict (and sometimes `role`) as its only argument, e.g.:

    module2_inventory.manage_pets(user)          # Module 2
    module2_inventory.browse_pets(user)           # Module 2 (adopter view)
    module3_search.search_pets(user)              # Module 3
    module4_medical.manage_vaccinations(user)     # Module 4
    module4_medical.view_vaccinations(user)       # Module 4 (adopter view)
    module5_adoption.request_adoption(user)       # Module 5 (adopter)
    module5_adoption.view_my_adoptions(user)      # Module 5 (adopter)
    module5_adoption.process_adoptions(user)      # Module 5 (admin)
    module6_analytics.open_dashboard(user)        # Module 6 (admin only)

STEP 1 - IMPORT (top of this file, where the commented-out imports are):

    import module2_inventory
    import module3_search
    import module4_medical
    import module5_adoption
    import module6_analytics

STEP 2 - CALL (inside the submenu functions below, at each
"# >>> INTEGRATION POINT" marker), replace the placeholder print() with
the real function call shown in the comment above it.

Every module should use get_connection() from this file so all modules
read/write the same pet_system.db database, and call log_activity() so
every action lands in the same activity_log table.
--------------------------------------------------------------------------
"""

import sqlite3
import hashlib
import random
import smtplib
from email.mime.text import MIMEText
from tabulate import tabulate

# --- STEP 1: Uncomment these once the other modules exist in the project folder ---
# import module2_inventory
# import module3_search
# import module4_medical
# import module5_adoption
# import module6_analytics

DB_NAME = "pet_system.db"

# ---- SMTP settings: fill these in with a real sender account ----
# Gmail example: use an "App Password", not your normal Gmail password.
# (Google Account -> Security -> 2-Step Verification -> App Passwords)
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "youraddress@gmail.com"
SENDER_PASSWORD = "your16digitapppassword"

# Which modules each role is allowed to open (module 6 = admin only)
ROLE_PERMISSIONS = {
    "admin": [1, 2, 3, 4, 5, 6],
    "adopter": [1, 2, 3, 4, 5],
}


# ---------------------------------------------------------------------
# DATABASE SETUP
# ---------------------------------------------------------------------

def get_connection():
    """Every function opens/closes its own connection - keeps things simple."""
    return sqlite3.connect(DB_NAME)


def create_tables():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS adopters (
            adopter_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT,
            email TEXT UNIQUE,
            phone TEXT,
            location TEXT,
            username TEXT UNIQUE,
            password_hash TEXT,
            status TEXT DEFAULT 'active'
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS administrators (
            admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT,
            email TEXT UNIQUE,
            phone TEXT,
            username TEXT UNIQUE,
            password_hash TEXT,
            status TEXT DEFAULT 'active',
            granted_by TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS activity_log (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            role TEXT,
            action TEXT,
            log_time TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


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
        "INSERT INTO activity_log (username, role, action) VALUES (?, ?, ?)",
        (username, role, action),
    )
    conn.commit()
    conn.close()


def table_name(role):
    return "administrators" if role == "admin" else "adopters"


def id_column(role):
    return "admin_id" if role == "admin" else "adopter_id"


def find_user(identifier, role):
    """Returns the user row as a dictionary, or None."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        f"SELECT * FROM {table_name(role)} WHERE username = ? OR email = ?",
        (identifier, identifier),
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def username_or_email_exists(username, email):
    conn = get_connection()
    cur = conn.cursor()
    for table in ("adopters", "administrators"):
        cur.execute(
            f"SELECT 1 FROM {table} WHERE username = ? OR email = ?",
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
        """INSERT INTO adopters (full_name, email, phone, location, username, password_hash)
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
    if user["status"] == "inactive":
        print("This account is deactivated."); return
    if not verify_password(password, user["password_hash"]):
        print("Incorrect password."); return

    # send a real verification code to confirm it's really the account owner
    code = generate_code()
    send_verification_email(user["email"], code)
    entered = input("Enter the verification code: ").strip()
    if entered != code:
        print("Verification failed. Login cancelled."); return

    log_activity(user["username"], role, "Logged in")
    print(f"\nLogin successful. Welcome, {user['full_name']}!")

    if role == "admin":
        admin_dashboard(user)
    else:
        adopter_dashboard(user)


# ---------------------------------------------------------------------
# 1.4  PROFILE MANAGEMENT (shared helpers)
# ---------------------------------------------------------------------

def view_profile(user):
    rows = [
        ["Full Name", user["full_name"]],
        ["Email", user["email"]],
        ["Phone", user["phone"]],
        ["Location", user.get("location", "-")],
        ["Username", user["username"]],
        ["Status", user["status"]],
    ]
    print(tabulate(rows, headers=["Field", "Value"], tablefmt="grid"))


def edit_profile(user, role):
    print("\n-- Edit Profile (leave blank to keep current value) --")
    full_name = input(f"Full Name [{user['full_name']}]: ").strip() or user["full_name"]
    email = input(f"Email [{user['email']}]: ").strip() or user["email"]
    phone = input(f"Phone [{user['phone']}]: ").strip() or user["phone"]
    location = input(f"Location [{user.get('location', '-')}]: ").strip() or user.get("location", "")

    if not is_valid_email(email) or not is_valid_phone(phone):
        print("Invalid email or phone. Update cancelled."); return user

    conn = get_connection()
    cur = conn.cursor()
    if role == "adopter":
        cur.execute(
            "UPDATE adopters SET full_name=?, email=?, phone=?, location=? WHERE username=?",
            (full_name, email, phone, location, user["username"]),
        )
    else:
        cur.execute(
            "UPDATE administrators SET full_name=?, email=?, phone=? WHERE username=?",
            (full_name, email, phone, user["username"]),
        )
    conn.commit()
    conn.close()

    user.update({"full_name": full_name, "email": email, "phone": phone, "location": location})
    log_activity(user["username"], role, "Profile updated")
    print("Profile updated successfully.")
    return user


# ---------------------------------------------------------------------
# 1.5  PASSWORD & SECURITY
# ---------------------------------------------------------------------

def change_password(user, role):
    current = input("Current Password: ").strip()
    if not verify_password(current, user["password_hash"]):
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
        f"UPDATE {table_name(role)} SET password_hash=? WHERE username=?",
        (new_hash, user["username"]),
    )
    conn.commit()
    conn.close()

    user["password_hash"] = new_hash
    log_activity(user["username"], role, "Password changed")
    print("Password changed successfully.")


def forgot_password(role):
    identifier = input("Enter your registered Username or Email: ").strip()
    user = find_user(identifier, role)
    if not user:
        print("No matching account found."); return

    code = generate_code()
    send_verification_email(user["email"], code)
    entered = input("Enter the verification code: ").strip()
    if entered != code:
        print("Verification failed."); return

    new_pw = input("Enter New Password: ").strip()
    if not is_strong_password(new_pw):
        print("Password needs 8+ characters with letters and numbers."); return

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {table_name(role)} SET password_hash=? WHERE username=?",
        (hash_password(new_pw), user["username"]),
    )
    conn.commit()
    conn.close()

    log_activity(user["username"], role, "Password reset via recovery")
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

    # remove from adopters, add to administrators
    cur.execute("DELETE FROM adopters WHERE username=?", (username,))
    cur.execute(
        """INSERT INTO administrators (full_name, email, phone, username, password_hash, granted_by)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (target["full_name"], target["email"], target["phone"],
         target["username"], target["password_hash"], admin_user["username"]),
    )
    conn.commit()
    conn.close()

    log_activity(admin_user["username"], "admin", f"Elevated {username} to Admin")
    print(f"{target['full_name']} has been elevated to Administrator.")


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
        """INSERT INTO administrators (full_name, email, phone, username, password_hash, granted_by)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (full_name, email, phone, username, hash_password(password), admin_user["username"]),
    )
    conn.commit()
    conn.close()

    log_activity(admin_user["username"], "admin", f"Created new admin {username}")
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
        f"UPDATE {table_name(role)} SET status=? WHERE username=?",
        (new_status, username),
    )
    conn.commit()
    conn.close()
    log_activity(username, role, f"Account set to {new_status}")
    print(f"Account '{username}' is now {new_status}.")


def delete_account(user, role):
    confirm = input(f"Type 'DELETE' to permanently delete account '{user['username']}': ").strip()
    if confirm != "DELETE":
        print("Deletion cancelled."); return False

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f"DELETE FROM {table_name(role)} WHERE username=?", (user["username"],))
    conn.commit()
    conn.close()

    log_activity(user["username"], role, "Account deleted")
    print("Account deleted successfully.")
    return True


def view_activity_log(username):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT log_time, action FROM activity_log WHERE username=? ORDER BY log_time DESC",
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
    table = [[r[id_column(role)], r["full_name"], r["email"], r["username"], r["status"]] for r in rows]
    print(tabulate(table, headers=["ID", "Full Name", "Email", "Username", "Status"], tablefmt="grid"))


# =======================================================================
# ADOPTER DASHBOARD  --  grouped top-level menu -> submenus via match-case
# =======================================================================

def adopter_dashboard(user):
    while True:
        print(f"\n===== ADOPTER DASHBOARD ({user['full_name']}) =====")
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
        print(f"\n--- My Account ({user['full_name']}) ---")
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
                view_activity_log(user["username"])
            case "5":
                set_account_status(user["username"], "adopter", "inactive")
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
        print(f"\n--- Pets & Adoption ({user['full_name']}) ---")
        print("1. Browse Available Pets            (Module 2 - read-only)")
        print("2. Search & Filter Pets              (Module 3)")
        print("3. View Pet Vaccination Records      (Module 4 - read-only)")
        print("4. Request Adoption                  (Module 5)")
        print("5. View My Adoption History           (Module 5)")
        print("6. Back")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                # >>> INTEGRATION POINT - Module 2 (Shravani)
                # Replace this line with: module2_inventory.browse_pets(user)
                print("[Module 2 not connected yet] Browse Available Pets goes here.")
            case "2":
                # >>> INTEGRATION POINT - Module 3 (Kadambari)
                # Replace this line with: module3_search.search_pets(user)
                print("[Module 3 not connected yet] Search & Filter Pets goes here.")
            case "3":
                # >>> INTEGRATION POINT - Module 4 (Avishkar)
                # Replace this line with: module4_medical.view_vaccinations(user)
                print("[Module 4 not connected yet] View Vaccination Records goes here.")
            case "4":
                # >>> INTEGRATION POINT - Module 5 (Nishtha)
                # Replace this line with: module5_adoption.request_adoption(user)
                print("[Module 5 not connected yet] Request Adoption goes here.")
            case "5":
                # >>> INTEGRATION POINT - Module 5 (Nishtha)
                # Replace this line with: module5_adoption.view_my_adoptions(user)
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
        print(f"\n===== ADMIN DASHBOARD ({user['full_name']}) =====")
        print("1. My Account")
        print("2. User Management")
        print("3. Pets, Medical & Adoptions")
        print("4. Analytics Dashboard              (Module 6)")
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
                # >>> INTEGRATION POINT - Module 6 (Shaun)
                # Replace this line with: module6_analytics.open_dashboard(user)
                print("[Module 6 not connected yet] Analytics Dashboard goes here.")
            case "5":
                print("Logged out.")
                return
            case _:
                print("Invalid option.")


def admin_account_menu(user):
    while True:
        print(f"\n--- My Account ({user['full_name']}) ---")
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
                view_activity_log(user["username"])
            case "5":
                return user
            case _:
                print("Invalid option.")


def admin_user_management_menu(user):
    while True:
        print(f"\n--- User Management ({user['full_name']}) ---")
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
        print(f"\n--- Pets, Medical & Adoptions ({user['full_name']}) ---")
        print("1. Manage Pet Inventory              (Module 2)")
        print("2. Search Pets                        (Module 3)")
        print("3. Manage Vaccination Records         (Module 4)")
        print("4. Process Adoption Requests          (Module 5)")
        print("5. Back")
        choice = input("Select an option: ").strip()

        match choice:
            case "1":
                # >>> INTEGRATION POINT - Module 2 (Shravani)
                # Replace this line with: module2_inventory.manage_pets(user)
                print("[Module 2 not connected yet] Manage Pet Inventory goes here.")
            case "2":
                # >>> INTEGRATION POINT - Module 3 (Kadambari)
                # Replace this line with: module3_search.search_pets(user)
                print("[Module 3 not connected yet] Search Pets goes here.")
            case "3":
                # >>> INTEGRATION POINT - Module 4 (Avishkar)
                # Replace this line with: module4_medical.manage_vaccinations(user)
                print("[Module 4 not connected yet] Manage Vaccination Records goes here.")
            case "4":
                # >>> INTEGRATION POINT - Module 5 (Nishtha)
                # Replace this line with: module5_adoption.process_adoptions(user)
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
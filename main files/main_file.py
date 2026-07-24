"""
MODULE 1: System Access & User Management
Real-Time Pet Adoption & Rescue Management System
Owner: Sarthak

Contains all functions: registration, login, profile, dashboards.
Run the system with run.py, not this file.
"""

import ui
from ui import console

from db_functions import (
    get_connection, hash_password, verify_password, needs_rehash, is_valid_email,
    is_valid_phone, is_strong_password, is_valid_username,
    verify_with_otp, get_non_empty_input,
    log_activity, table_name, id_column, find_user,
    email_exists, username_exists, phone_exists,
)

from pet_management import pet_management_menu_admin
from search_menu import search_menu
from vaccinations import admin_vaccination_dashboard, adopter_vaccination_dashboard
from adoption_transaction import adopter_adoption_dashboard, admin_adoption_dashboard
from donations import adopter_donation_dashboard, admin_donation_dashboard
from reports_generation import open_dashboard
from notifications import admin_notifications_menu, adopter_notifications_menu
from pet_assistant import ai_assistant_chat


# ---------------------------------------------------------------------
# 1.1  SYSTEM ENTRY & ROLE SELECTION
# ---------------------------------------------------------------------

def main_menu():
    ui.app_banner()
    choice = ui.menu("Main Menu", [
        ("1", "Login as Adopter"),
        ("2", "Login as Administrator"),
        ("3", "Create Account"),
        ("4", "Forgot Password"),
        ("5", "Ask the AI Pet Assistant"),
        ("6", "Exit"),
    ])

    try:
        match choice:
            case "1":
                login("adopter")
            case "2":
                login("admin")
            case "3":
                register_adopter()
            case "4":
                role = ui.ask("Reset password for (adopter/admin)").strip().lower()
                forgot_password(role)
            case "5":
                ai_assistant_chat(user=None)
            case "6":
                ui.panel("Goodbye. Thank you for helping pets find homes.", style="brand")
                return
            case _:
                ui.error("Invalid option.")
    except KeyboardInterrupt:
        ui.warn("\nInterrupted. Returning to the main menu...")
    except Exception as e:
        ui.error(f"An unexpected error occurred: {e}")

    main_menu()


# ---------------------------------------------------------------------
# 1.2  ADOPTER REGISTRATION
# ---------------------------------------------------------------------

def register_adopter():
    ui.header("Adopter Registration")
    full_name = get_non_empty_input("Full Name: ")

    while True:
        email = get_non_empty_input("Email Address: ")
        if not is_valid_email(email):
            ui.error("Invalid email format."); continue
        if email_exists(email):
            ui.error("An account with this email already exists."); continue
        break

    while True:
        phone = get_non_empty_input("Phone Number (10 digits): ")
        if not is_valid_phone(phone):
            ui.error("Invalid phone number. It must be exactly 10 digits."); continue
        if phone_exists(phone):
            ui.error("An account with this phone number already exists."); continue
        break

    location = ui.ask("Location/Address", default="").strip()

    while True:
        username = get_non_empty_input("Choose a Username: ")
        if not is_valid_username(username):
            ui.error("Usernames must be 3-20 characters: letters, numbers, or underscores only."); continue
        if username_exists(username):
            ui.error("That username is already taken."); continue
        break

    while True:
        password = get_non_empty_input("Set a Password: ")
        strong, reason = is_strong_password(password)
        if not strong:
            ui.error(reason); continue
        confirm = get_non_empty_input("Confirm Password: ")
        if password != confirm:
            ui.error("Passwords do not match."); continue
        break

    if not verify_with_otp(email):
        ui.error("Verification failed. Registration cancelled."); return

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
    ui.success(f"Registration successful! Welcome, {full_name}.")


# ---------------------------------------------------------------------
# 1.3  LOGIN
# ---------------------------------------------------------------------

def login(role):
    ui.header(f"{role.capitalize()} Login", icon="🔐")
    identifier = get_non_empty_input("Username or Email: ")
    password = get_non_empty_input("Password: ")

    user = find_user(identifier, role)
    if not user:
        ui.error("Account not found."); return
    if user["Status"] == "inactive":
        ui.error("This account is deactivated."); return
    if not verify_password(password, user["Password_Hash"]):
        ui.error("Incorrect password."); return

    if needs_rehash(user["Password_Hash"]):
        new_hash = hash_password(password)
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(f"UPDATE {table_name(role)} SET Password_Hash=? WHERE Username=?", (new_hash, user["Username"]))
        conn.commit()
        conn.close()
        user["Password_Hash"] = new_hash

    if not verify_with_otp(user["Email"]):
        ui.error("Verification failed. Login cancelled."); return

    log_activity(user["Username"], role, "Logged in")
    ui.success(f"Login successful. Welcome, {user['Full_Name']}!")

    if role == "admin":
        admin_dashboard(user)
    else:
        adopter_dashboard(user)


# ---------------------------------------------------------------------
# 1.4  PROFILE MANAGEMENT (shared helpers)
# ---------------------------------------------------------------------

def view_profile(user):
    ui.key_value_panel([
        ("Full Name", user["Full_Name"]),
        ("Email", user["Email"]),
        ("Phone", user["Phone"]),
        ("Location", user.get("Location", "-")),
        ("Username", user["Username"]),
        ("Status", user["Status"]),
    ], title="Profile")


def edit_profile(user, role):
    ui.header("Edit Profile", icon="✏️")
    console.print("[muted]Leave a field blank to keep its current value.[/muted]\n")
    full_name = ui.ask("Full Name", default=user["Full_Name"])

    while True:
        email = ui.ask("Email", default=user["Email"])
        if not is_valid_email(email):
            ui.error("Invalid email format."); continue
        if email != user["Email"] and email_exists(email):
            ui.error("That email is already in use by another account."); continue
        break

    while True:
        phone = ui.ask("Phone", default=user["Phone"])
        if not is_valid_phone(phone):
            ui.error("Invalid phone number. It must be exactly 10 digits."); continue
        if phone != user["Phone"] and phone_exists(phone):
            ui.error("That phone number is already in use by another account."); continue
        break

    location = ui.ask("Location", default=user.get("Location", "") or "")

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
    ui.success("Profile updated successfully.")
    return user


# ---------------------------------------------------------------------
# 1.5  PASSWORD & SECURITY
# ---------------------------------------------------------------------

def change_password(user, role):
    current = get_non_empty_input("Current Password: ")
    if not verify_password(current, user["Password_Hash"]):
        ui.error("Current password is incorrect."); return

    while True:
        new_pw = get_non_empty_input("New Password: ")
        strong, reason = is_strong_password(new_pw)
        if not strong:
            ui.error(reason); continue
        confirm = get_non_empty_input("Confirm New Password: ")
        if new_pw != confirm:
            ui.error("Passwords do not match."); continue
        break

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
    ui.success("Password changed successfully.")


def forgot_password(role):
    identifier = get_non_empty_input("Enter your registered Username or Email: ")
    user = find_user(identifier, role)
    if not user:
        ui.error("No matching account found."); return

    if not verify_with_otp(user["Email"]):
        ui.error("Verification failed."); return

    while True:
        new_pw = get_non_empty_input("Enter New Password: ")
        strong, reason = is_strong_password(new_pw)
        if not strong:
            ui.error(reason); continue
        confirm = get_non_empty_input("Confirm New Password: ")
        if new_pw != confirm:
            ui.error("Passwords do not match."); continue
        break

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {table_name(role)} SET Password_Hash=? WHERE Username=?",
        (hash_password(new_pw), user["Username"]),
    )
    conn.commit()
    conn.close()

    log_activity(user["Username"], role, "Password reset via recovery")
    ui.success("Password reset successful. You can now log in.")


# ---------------------------------------------------------------------
# 1.6  ADMINISTRATOR PRIVILEGE MANAGEMENT
# ---------------------------------------------------------------------

def elevate_to_admin(admin_user):
    username = ui.ask("Enter the username of the Adopter to elevate").strip()
    target = find_user(username, "adopter")
    if not target:
        ui.error("Adopter not found."); return

    conn = get_connection()
    cur = conn.cursor()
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
    ui.success(f"{target['Full_Name']} has been elevated to Administrator.")


def create_admin_directly(admin_user):
    ui.header("Register New Administrator", icon="🛡️")
    full_name = get_non_empty_input("Full Name: ")

    while True:
        email = get_non_empty_input("Email Address: ")
        if not is_valid_email(email):
            ui.error("Invalid email format."); continue
        if email_exists(email):
            ui.error("An account with this email already exists."); continue
        break

    while True:
        phone = get_non_empty_input("Phone Number (10 digits): ")
        if not is_valid_phone(phone):
            ui.error("Invalid phone number. It must be exactly 10 digits."); continue
        if phone_exists(phone):
            ui.error("An account with this phone number already exists."); continue
        break

    while True:
        username = get_non_empty_input("Username: ")
        if not is_valid_username(username):
            ui.error("Usernames must be 3-20 characters: letters, numbers, or underscores only."); continue
        if username_exists(username):
            ui.error("That username is already taken."); continue
        break

    while True:
        password = get_non_empty_input("Password: ")
        strong, reason = is_strong_password(password)
        if strong:
            break
        ui.error(reason)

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
    ui.success(f"Administrator '{full_name}' created successfully.")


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
    ui.success(f"Account '{username}' is now {new_status}.")


def delete_account(user, role):
    confirm = ui.ask(f"Type 'DELETE' to permanently delete account '{user['Username']}'").strip()
    if confirm != "DELETE":
        ui.warn("Deletion cancelled."); return False

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f"DELETE FROM {table_name(role)} WHERE Username=?", (user["Username"],))
    conn.commit()
    conn.close()

    log_activity(user["Username"], role, "Account deleted")
    ui.success("Account deleted successfully.")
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
    ui.table(["Timestamp", "Action"], rows, title="Activity Log", empty_msg="No activity recorded yet.")


def list_users(role):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f"SELECT {id_column(role)}, Full_Name, Email, Username, Status FROM {table_name(role)}")
    rows = cur.fetchall()
    conn.close()
    ui.table(["ID", "Full Name", "Email", "Username", "Status"], rows,
              title=f"All {role.capitalize()}s", empty_msg=f"No {role}s found.")


# =======================================================================
# ADOPTER DASHBOARD
# =======================================================================

def adopter_dashboard(user):
    while True:
        choice = ui.menu(f"Adopter Dashboard — {user['Full_Name']}", [
            ("1", "My Account"),
            ("2", "Pets & Adoption"),
            ("3", "Donations"),
            ("4", "Ask the AI Pet Assistant"),
            ("5", "Logout"),
        ])

        try:
            match choice:
                case "1":
                    if adopter_account_menu(user) == "deleted":
                        return
                case "2":
                    adopter_pets_menu(user)
                case "3":
                    adopter_donation_dashboard(user)
                case "4":
                    ai_assistant_chat(user, role="adopter")
                case "5":
                    ui.panel("Logged out. See you soon!", style="brand")
                    return
                case _:
                    ui.error("Invalid option.")
        except Exception as e:
            ui.error(f"An unexpected error occurred: {e}")
        ui.pause()


def adopter_account_menu(user):
    while True:
        choice = ui.menu(f"My Account — {user['Full_Name']}", [
            ("1", "View Profile"),
            ("2", "Edit Profile"),
            ("3", "Change Password"),
            ("4", "View My Activity Log"),
            ("5", "Deactivate My Account"),
            ("6", "Delete My Account"),
            ("7", "Back"),
        ])

        try:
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
                    if ui.confirm("Deactivate your account?"):
                        set_account_status(user["Username"], "adopter", "inactive")
                        return "deleted"
                case "6":
                    if delete_account(user, "adopter"):
                        return "deleted"
                case "7":
                    return
                case _:
                    ui.error("Invalid option.")
        except Exception as e:
            ui.error(f"An unexpected error occurred: {e}")
        ui.pause()


def adopter_pets_menu(user):
    while True:
        choice = ui.menu("Pets & Adoption", [
            ("1", "Browse / Search Available Pets"),
            ("2", "View Pet Vaccination Records"),
            ("3", "Request Adoption / My History"),
            ("4", "Notifications & Vet Locator"),
            ("5", "Back"),
        ])

        try:
            match choice:
                case "1":
                    search_menu(user)
                case "2":
                    adopter_vaccination_dashboard(user)
                case "3":
                    adopter_adoption_dashboard(user)
                case "4":
                    adopter_notifications_menu(user)
                case "5":
                    return
                case _:
                    ui.error("Invalid option.")
        except Exception as e:
            ui.error(f"An unexpected error occurred: {e}")
        ui.pause()


# =======================================================================
# ADMIN DASHBOARD
# =======================================================================

def admin_dashboard(user):
    while True:
        choice = ui.menu(f"Admin Dashboard — {user['Full_Name']}", [
            ("1", "My Account"),
            ("2", "User Management"),
            ("3", "Pets, Medical & Adoptions"),
            ("4", "Donation Management"),
            ("5", "Analytics Dashboard"),
            ("6", "Notifications, Vet Directory & Reminders"),
            ("7", "Ask the AI Pet Assistant"),
            ("8", "Logout"),
        ])

        try:
            match choice:
                case "1":
                    user = admin_account_menu(user)
                case "2":
                    admin_user_management_menu(user)
                case "3":
                    admin_pets_menu(user)
                case "4":
                    admin_donation_dashboard(user)
                case "5":
                    open_dashboard(user)
                case "6":
                    admin_notifications_menu(user)
                case "7":
                    ai_assistant_chat(user, role="admin")
                case "8":
                    ui.panel("Logged out. See you soon!", style="brand")
                    return
                case _:
                    ui.error("Invalid option.")
        except Exception as e:
            ui.error(f"An unexpected error occurred: {e}")
        ui.pause()


def admin_account_menu(user):
    while True:
        choice = ui.menu(f"My Account — {user['Full_Name']}", [
            ("1", "View Profile"),
            ("2", "Edit Profile"),
            ("3", "Change Password"),
            ("4", "View My Activity Log"),
            ("5", "Back"),
        ])

        try:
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
                    ui.error("Invalid option.")
        except Exception as e:
            ui.error(f"An unexpected error occurred: {e}")
        ui.pause()


def admin_user_management_menu(user):
    while True:
        choice = ui.menu(f"User Management — {user['Full_Name']}", [
            ("1", "Elevate Adopter to Admin"),
            ("2", "Register New Admin Directly"),
            ("3", "View All Adopters"),
            ("4", "View All Admins"),
            ("5", "Activate/Deactivate a User"),
            ("6", "Back"),
        ])

        try:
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
                    target = get_non_empty_input("Username to update: ")
                    target_role = ui.ask("Role (adopter/admin)").strip().lower()
                    action = ui.ask("Activate or Deactivate? (a/d)").strip().lower()
                    set_account_status(target, target_role, "active" if action == "a" else "inactive")
                case "6":
                    return
                case _:
                    ui.error("Invalid option.")
        except Exception as e:
            ui.error(f"An unexpected error occurred: {e}")
        ui.pause()


def admin_pets_menu(user):
    while True:
        choice = ui.menu(f"Pets, Medical & Adoptions — {user['Full_Name']}", [
            ("1", "Manage Pet Inventory"),
            ("2", "Search Pets"),
            ("3", "Manage Vaccination Records"),
            ("4", "Process Adoption Requests"),
            ("5", "Back"),
        ])

        try:
            match choice:
                case "1":
                    pet_management_menu_admin(user)
                case "2":
                    search_menu(user)
                case "3":
                    admin_vaccination_dashboard(user)
                case "4":
                    admin_adoption_dashboard(user)
                case "5":
                    return
                case _:
                    ui.error("Invalid option.")
        except Exception as e:
            ui.error(f"An unexpected error occurred: {e}")
        ui.pause()

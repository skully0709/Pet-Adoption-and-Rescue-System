"""
MODULE 2: Pet Inventory & Listing Management
Access Level: Admin Only
Owner: Shravani
"""

from db_functions import get_connection, log_activity, is_medically_ineligible
import ui
from ui import console

current_user = None


def add_pets():
    name = input("Enter Pet Name : ")
    species = input("Enter Species : ")
    breed = input("Enter Breed : ")
    age = int(input("Enter Age : "))

    ui.section("Health Status")
    console.print("[accent]1.[/accent] Healthy")
    console.print("[accent]2.[/accent] Needs Care")
    console.print("[accent]3.[/accent] Special Needs")
    h = input("Choose : ")

    match h:
        case "1":
            health = "Healthy"
        case "2":
            health = "Needs Care"
        case _:
            health = "Special Needs"

    status = "Available"
    shelter = int(input("Enter Shelter ID : "))

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO Pets (Name, Species, Breed, Age, Health_Status, Adoption_Status, Shelter_ID)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (name, species, breed, age, health, status, shelter))
    conn.commit()
    conn.close()

    log_activity(current_user["Username"], "admin", f"Added new pet '{name}'")
    ui.success("\nPet Added Successfully")


def view_pet():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT Pet_ID, Name, Species, Breed, Age, Health_Status, Adoption_Status, Shelter_ID FROM Pets")
    data = cur.fetchall()
    conn.close()

    if not data:
        ui.warn("No pets found."); return
    ui.table(["Pet ID", "Name", "Species", "Breed", "Age", "Health", "Status", "Shelter"], data)


def update_age():
    while True:
        ui.section("UPDATE PET AGE")
        console.print("[accent]1.[/accent] Update by Pet ID")
        console.print("[accent]2.[/accent] Update by Pet Name")
        console.print("[accent]3.[/accent] Back")
        choice = input("Enter Choice : ")

        match choice:
            case "1":
                pid = int(input("Enter Pet ID : "))
                age = int(input("Enter New Age : "))

                conn = get_connection()
                cur = conn.cursor()
                cur.execute("UPDATE Pets SET Age = ? WHERE Pet_ID = ?", (age, pid))
                conn.commit()
                updated = cur.rowcount
                conn.close()

                if updated > 0:
                    log_activity(current_user["Username"], "admin", f"Updated age for Pet ID {pid}")
                    ui.success("Age Updated Successfully.")
                else:
                    ui.error("Pet ID Not Found.")

            case "2":
                name = input("Enter Pet Name : ")
                age = int(input("Enter New Age : "))

                conn = get_connection()
                cur = conn.cursor()
                cur.execute("UPDATE Pets SET Age = ? WHERE Name = ?", (age, name))
                conn.commit()
                updated = cur.rowcount
                conn.close()

                if updated > 0:
                    log_activity(current_user["Username"], "admin", f"Updated age for pet '{name}'")
                    ui.success("Age Updated Successfully.")
                else:
                    ui.error("Pet Name Not Found.")

            case "3":
                return

            case _:
                ui.error("Invalid Choice")


def update_health():
    while True:
        ui.section("UPDATE HEALTH STATUS")
        console.print("[accent]1.[/accent] Update by Pet ID")
        console.print("[accent]2.[/accent] Update by Pet Name")
        console.print("[accent]3.[/accent] Back")
        choice = input("Enter Choice : ")

        match choice:
            case "1":
                pet_id = int(input("Enter Pet ID : "))

                ui.section("Select Health Status")
                console.print("[accent]1.[/accent] Healthy")
                console.print("[accent]2.[/accent] Needs Care")
                console.print("[accent]3.[/accent] Special Needs")
                ch = input("Enter Choice : ")

                match ch:
                    case "1":
                        health = "Healthy"
                    case "2":
                        health = "Needs Care"
                    case "3":
                        health = "Special Needs"
                    case _:
                        ui.error("Invalid Choice"); continue

                conn = get_connection()
                cur = conn.cursor()
                cur.execute("UPDATE Pets SET Health_Status = ? WHERE Pet_ID = ?", (health, pet_id))
                conn.commit()
                updated = cur.rowcount
                conn.close()

                if updated > 0:
                    log_activity(current_user["Username"], "admin", f"Updated health status for Pet ID {pet_id}")
                    ui.success("Health Status Updated Successfully.")
                else:
                    ui.error("Pet ID Not Found.")

            case "2":
                pet_name = input("Enter Pet Name : ")

                ui.section("Select Health Status")
                console.print("[accent]1.[/accent] Healthy")
                console.print("[accent]2.[/accent] Needs Care")
                console.print("[accent]3.[/accent] Special Needs")
                ch = input("Enter Choice : ")

                match ch:
                    case "1":
                        health = "Healthy"
                    case "2":
                        health = "Needs Care"
                    case "3":
                        health = "Special Needs"
                    case _:
                        ui.error("Invalid Choice"); continue

                conn = get_connection()
                cur = conn.cursor()
                cur.execute("UPDATE Pets SET Health_Status = ? WHERE Name = ?", (health, pet_name))
                conn.commit()
                updated = cur.rowcount
                conn.close()

                if updated > 0:
                    log_activity(current_user["Username"], "admin", f"Updated health status for '{pet_name}'")
                    ui.success("Health Status Updated Successfully.")
                else:
                    ui.error("Pet Name Not Found.")

            case "3":
                return

            case _:
                ui.error("Invalid Choice")


def update_status():
    pid = int(input("Enter Pet ID : "))

    console.print("[accent]1.[/accent] Available")
    console.print("[accent]2.[/accent] Adopted (manual correction only - use 'Process Adoption Request' for a real adoption)")
    ch = input("Choose : ")

    match ch:
        case "1":
            status = "Available"
        case "2":
            status = "Adopted"
        case _:
            ui.error("Invalid Choice."); return

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT Health_Status FROM Pets WHERE Pet_ID = ?", (pid,))
    row = cur.fetchone()
    if not row:
        conn.close()
        ui.error("Pet ID Not Found.")
        return

    if status == "Available":
        if is_medically_ineligible(row[0]):
            conn.close()
            ui.warn(f"This pet is medically ineligible for adoption ({row[0]}). Clear the medical flag before marking it Available.")
            return

    if status == "Adopted":
        # Setting Adopted here must never happen without a matching row in
        # Adoption_Transactions - otherwise the pet is "adopted" everywhere
        # in the UI but invisible to transaction history, reports, and the
        # vaccination-reminder join (which all key off Adoption_Transactions
        # with Return_Date IS NULL). Refuse if one doesn't already exist,
        # and point the admin at the workflow that creates one correctly.
        cur.execute("SELECT 1 FROM Adoption_Transactions WHERE Pet_ID = ? AND Return_Date IS NULL", (pid,))
        if not cur.fetchone():
            conn.close()
            console.print(
                "Can't set Adopted directly - there's no active adoption transaction for this pet. "
                "Use 'Process Adoption Request' (Module 5) so a transaction record is created too."
            )
            return

    cur.execute("UPDATE Pets SET Adoption_Status = ?, Requested_By = NULL WHERE Pet_ID = ?", (status, pid))
    conn.commit()
    updated = cur.rowcount
    conn.close()

    if updated > 0:
        log_activity(current_user["Username"], "admin", f"Updated status for Pet ID {pid} to {status}")
        ui.success("Status Updated Successfully")
    else:
        ui.error("Pet ID Not Found.")


def delete_pet():
    while True:
        ui.section("DELETE PET")
        console.print("[accent]1.[/accent] Delete by Pet ID")
        console.print("[accent]2.[/accent] Delete by Pet Name")
        console.print("[accent]3.[/accent] Delete All Records")
        console.print("[accent]4.[/accent] Back")
        choice = input("Enter Choice : ")

        match choice:
            case "1":
                pet_id = int(input("Enter Pet ID : "))
                confirm = input("Are you sure? (Y/N) : ")

                if confirm.upper() == "Y":
                    conn = get_connection()
                    cur = conn.cursor()
                    cur.execute("DELETE FROM Pets WHERE Pet_ID = ?", (pet_id,))
                    conn.commit()
                    deleted = cur.rowcount
                    conn.close()

                    if deleted > 0:
                        log_activity(current_user["Username"], "admin", f"Deleted Pet ID {pet_id}")
                        ui.success("Pet Deleted Successfully.")
                    else:
                        ui.error("Pet ID Not Found.")
                else:
                    ui.error("Deletion Cancelled.")

            case "2":
                pet_name = input("Enter Pet Name : ")
                confirm = input("Are you sure? (Y/N) : ")

                if confirm.upper() == "Y":
                    conn = get_connection()
                    cur = conn.cursor()
                    cur.execute("DELETE FROM Pets WHERE Name = ?", (pet_name,))
                    conn.commit()
                    deleted = cur.rowcount
                    conn.close()

                    if deleted > 0:
                        log_activity(current_user["Username"], "admin", f"Deleted pet '{pet_name}'")
                        ui.success("Pet Deleted Successfully.")
                    else:
                        ui.error("Pet Name Not Found.")
                else:
                    ui.error("Deletion Cancelled.")

            case "3":
                confirm = input("Delete ALL pet records? (YES/NO) : ")
                if confirm.upper() == "YES":
                    conn = get_connection()
                    cur = conn.cursor()
                    cur.execute("DELETE FROM Pets")
                    conn.commit()
                    conn.close()

                    log_activity(current_user["Username"], "admin", "Deleted ALL pet records")
                    ui.success("All Pet Records Deleted Successfully.")
                else:
                    ui.error("Deletion Cancelled.")

            case "4":
                return

            case _:
                ui.error("Invalid Choice")


def pet_management_menu_admin(user):
    global current_user
    current_user = user

    while True:
        ui.section("PET INVENTORY")
        console.print("[accent]1.[/accent] Add New Pet")
        console.print("[accent]2.[/accent] View All Pets")
        console.print("[accent]3.[/accent] Update Pet Age")
        console.print("[accent]4.[/accent] Update Health Status")
        console.print("[accent]5.[/accent] Update Adoption Status")
        console.print("[accent]6.[/accent] Delete Pet")
        console.print("[accent]7.[/accent] Back")
        ch = input("Enter Choice : ")

        match ch:
            case "1":
                add_pets()
            case "2":
                view_pet()
            case "3":
                update_age()
            case "4":
                update_health()
            case "5":
                update_status()
            case "6":
                delete_pet()
            case "7":
                return
            case _:
                ui.error("Invalid Choice")

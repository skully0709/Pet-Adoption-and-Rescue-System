"""
Database setup / migration script.

Run this once before starting the app for the first time (creates every
table if it doesn't exist yet), and also any time after pulling this fix
(it safely adds the new Pets.Requested_By column to an existing database
without touching your existing data).

Usage:
    python "main files/db_setup.py"

Safe to run multiple times - every statement is guarded so it only makes
a change if that change hasn't been made yet.
"""

import sqlite3
from db_functions import DB_NAME
from ui import console

SCHEMA = """
CREATE TABLE IF NOT EXISTS Administrators (
    Admin_Id       INTEGER PRIMARY KEY AUTOINCREMENT,
    Full_Name      TEXT NOT NULL,
    Email          TEXT NOT NULL UNIQUE,
    Phone          TEXT,
    Username       TEXT NOT NULL UNIQUE,
    Password_Hash  TEXT NOT NULL,
    Status         TEXT NOT NULL DEFAULT 'active',
    Granted_By     TEXT,
    FOREIGN KEY (Granted_By) REFERENCES Administrators(Username)
);

CREATE TABLE IF NOT EXISTS Adopters (
    Adopter_Id     INTEGER PRIMARY KEY AUTOINCREMENT,
    Full_Name      TEXT NOT NULL,
    Email          TEXT NOT NULL UNIQUE,
    Phone          TEXT,
    Location       TEXT,
    Username       TEXT NOT NULL UNIQUE,
    Password_Hash  TEXT NOT NULL,
    Status         TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE IF NOT EXISTS Activity_log (
    Log_Id         INTEGER PRIMARY KEY AUTOINCREMENT,
    Username       TEXT NOT NULL,
    Role           TEXT NOT NULL,
    Action         TEXT NOT NULL,
    Log_Time       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS Shelters (
    Shelter_ID     INTEGER PRIMARY KEY AUTOINCREMENT,
    Shelter_Name   TEXT NOT NULL,
    Location       TEXT NOT NULL,
    Capacity       INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS Pets (
    Pet_ID          INTEGER PRIMARY KEY AUTOINCREMENT,
    Name            TEXT NOT NULL,
    Species         TEXT NOT NULL,
    Breed           TEXT,
    Age             INTEGER,
    Health_Status   TEXT,
    Adoption_Status TEXT,
    Shelter_ID      INTEGER,
    Requested_By    INTEGER,
    FOREIGN KEY (Shelter_ID) REFERENCES Shelters(Shelter_ID),
    FOREIGN KEY (Requested_By) REFERENCES Adopters(Adopter_Id)
);

CREATE TABLE IF NOT EXISTS Vaccinations (
    Vaccination_ID    INTEGER PRIMARY KEY AUTOINCREMENT,
    Pet_ID            INTEGER,
    Vaccine_Name      TEXT NOT NULL,
    Date_Administered TEXT NOT NULL,
    Next_Due_Date     TEXT,
    Veterinarian      TEXT,
    FOREIGN KEY (Pet_ID) REFERENCES Pets(Pet_ID)
);

CREATE TABLE IF NOT EXISTS Adoption_Transactions (
    Transaction_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    Pet_ID         INTEGER,
    Adopter_Id     INTEGER,
    Adoption_Date  TEXT NOT NULL,
    Return_Date    TEXT,
    FOREIGN KEY (Pet_ID) REFERENCES Pets(Pet_ID),
    FOREIGN KEY (Adopter_Id) REFERENCES Adopters(Adopter_Id)
);

CREATE TABLE IF NOT EXISTS Donations (
    Donation_ID    INTEGER PRIMARY KEY AUTOINCREMENT,
    Adopter_Id     INTEGER,
    Donor_Name     TEXT,
    Donor_Email    TEXT,
    Amount         REAL NOT NULL,
    Donation_Date  TEXT NOT NULL,
    Payment_Method TEXT,
    Purpose        TEXT,
    Notes          TEXT,
    Recorded_By    TEXT,
    Status         TEXT NOT NULL DEFAULT 'Confirmed',
    FOREIGN KEY (Adopter_Id) REFERENCES Adopters(Adopter_Id)
);

-- Added in v0.2 --------------------------------------------------------

CREATE TABLE IF NOT EXISTS Veterinarians (
    Vet_ID       INTEGER PRIMARY KEY AUTOINCREMENT,
    Name         TEXT NOT NULL,
    Clinic_Name  TEXT,
    Location     TEXT NOT NULL,
    Phone        TEXT NOT NULL,
    Email        TEXT NOT NULL,
    Specialty    TEXT
);

CREATE TABLE IF NOT EXISTS Notification_Log (
    Log_Id     INTEGER PRIMARY KEY AUTOINCREMENT,
    Recipient  TEXT NOT NULL,
    Channel    TEXT NOT NULL,
    Subject    TEXT,
    Status     TEXT NOT NULL,
    Sent_At    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def column_exists(cur, table, column):
    cur.execute(f"PRAGMA table_info({table})")
    return any(row[1] == column for row in cur.fetchall())


def column_is_not_null(cur, table, column):
    cur.execute(f"PRAGMA table_info({table})")
    for row in cur.fetchall():
        # PRAGMA table_info row layout: (cid, name, type, notnull, dflt_value, pk)
        if row[1] == column:
            return bool(row[3])
    return False


def main():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    # 1. Create any missing tables (no-ops if the DB already has them).
    cur.executescript(SCHEMA)

    # 2. Migrate an existing Pets table that predates this fix: add the
    #    Requested_By column used to link a pending request to the adopter
    #    who made it. This is what request_adoption() / process_adoption()
    #    now rely on to stop mismatching adopters and transactions.
    if not column_exists(cur, "Pets", "Requested_By"):
        console.print("[info]" + "Migrating: adding Pets.Requested_By ..." + "[/info]")
        cur.execute("ALTER TABLE Pets ADD COLUMN Requested_By INTEGER REFERENCES Adopters(Adopter_Id)")
    else:
        console.print("[info]" + "Pets.Requested_By already present, nothing to migrate." + "[/info]")

    # 3. Migrate an existing Donations table that predates the invoice
    #    feature: add the Donor_Email column used to email a receipt to
    #    walk-in donors who aren't registered Adopters.
    if not column_exists(cur, "Donations", "Donor_Email"):
        console.print("[info]" + "Migrating: adding Donations.Donor_Email ..." + "[/info]")
        cur.execute("ALTER TABLE Donations ADD COLUMN Donor_Email TEXT")
    else:
        console.print("[info]" + "Donations.Donor_Email already present, nothing to migrate." + "[/info]")

    # 4. Migrate an existing Donations table that predates the
    #    Pending/Confirmed workflow: add Status, defaulting existing rows
    #    to Confirmed since they were already treated as real donations.
    if not column_exists(cur, "Donations", "Status"):
        console.print("[info]" + "Migrating: adding Donations.Status ..." + "[/info]")
        cur.execute("ALTER TABLE Donations ADD COLUMN Status TEXT NOT NULL DEFAULT 'Confirmed'")
    else:
        console.print("[info]" + "Donations.Status already present, nothing to migrate." + "[/info]")

    # 5. (v0.2) Per-adopter email reminder opt-in, defaulting to enabled so
    #    existing adopters keep getting reminders unless they turn it off.
    if not column_exists(cur, "Adopters", "Notify_Email"):
        console.print("[info]" + "Migrating: adding Adopters.Notify_Email ..." + "[/info]")
        cur.execute("ALTER TABLE Adopters ADD COLUMN Notify_Email INTEGER NOT NULL DEFAULT 1")
    else:
        console.print("[info]" + "Adopters.Notify_Email already present, nothing to migrate." + "[/info]")

    # 6. (v0.2) Track the last date a reminder was sent for a vaccination
    #    record, so run_vaccination_reminders() never emails/texts the same
    #    upcoming due date twice.
    if not column_exists(cur, "Vaccinations", "Reminder_Sent_On"):
        console.print("[info]" + "Migrating: adding Vaccinations.Reminder_Sent_On ..." + "[/info]")
        cur.execute("ALTER TABLE Vaccinations ADD COLUMN Reminder_Sent_On TEXT")
    else:
        console.print("[info]" + "Vaccinations.Reminder_Sent_On already present, nothing to migrate." + "[/info]")

    # 7. (v0.2.2) Phone and Email are now mandatory when adding a vet
    #    (add_veterinarian() validates both before insert), so the schema
    #    should reject a NULL/blank value too rather than relying on the
    #    app layer alone. SQLite can't ALTER a column's NOT NULL flag
    #    directly, so this rebuilds the table - safe to run more than
    #    once, and it backs out (leaving the columns nullable) rather than
    #    risk data loss if any existing row is still missing one.
    if not (column_is_not_null(cur, "Veterinarians", "Phone") and column_is_not_null(cur, "Veterinarians", "Email")):
        cur.execute("SELECT COUNT(*) FROM Veterinarians WHERE Phone IS NULL OR TRIM(Phone) = '' OR Email IS NULL OR TRIM(Email) = ''")
        incomplete = cur.fetchone()[0]
        if incomplete:
            console.print(
                f"Skipping Veterinarians.Phone/Email NOT NULL migration - {incomplete} existing "
                "record(s) are missing a phone or email. Fill those in (Edit Veterinarian) and "
                "rerun this script to enforce the constraint."
            )
        else:
            console.print("[info]" + "Migrating: making Veterinarians.Phone and Veterinarians.Email NOT NULL ..." + "[/info]")
            cur.execute(
                """CREATE TABLE Veterinarians_new (
                    Vet_ID       INTEGER PRIMARY KEY AUTOINCREMENT,
                    Name         TEXT NOT NULL,
                    Clinic_Name  TEXT,
                    Location     TEXT NOT NULL,
                    Phone        TEXT NOT NULL,
                    Email        TEXT NOT NULL,
                    Specialty    TEXT
                )"""
            )
            cur.execute(
                """INSERT INTO Veterinarians_new (Vet_ID, Name, Clinic_Name, Location, Phone, Email, Specialty)
                   SELECT Vet_ID, Name, Clinic_Name, Location, Phone, Email, Specialty FROM Veterinarians"""
            )
            cur.execute("DROP TABLE Veterinarians")
            cur.execute("ALTER TABLE Veterinarians_new RENAME TO Veterinarians")
    else:
        console.print("[info]" + "Veterinarians.Phone/Email already NOT NULL, nothing to migrate." + "[/info]")

    conn.commit()
    conn.close()
    console.print("[info]" + f"Database '{DB_NAME}' is ready." + "[/info]")


if __name__ == "__main__":
    main()

"""
Seed script: inserts sample veterinarian records into the Veterinarians
table, so the nearby-vet locator has something to show out of the box.

Safe to run multiple times - it only inserts vets whose Name isn't already
in the table, so re-running won't create duplicates.

Usage:
    cd "main files"
    python seed_vets.py
"""

import sqlite3
from db_functions import DB_NAME
from ui import console

SAMPLE_VETS = [
    # Name,                  Clinic_Name,              Location,              Phone,        Email,                          Specialty
    ("Dr. Anjali Rao",       "Pune Pet Clinic",         "Pune, Maharashtra",   "9822011223", "anjali.rao@punepetclinic.in",  "Small Animals"),
    ("Dr. Vikram Deshmukh",  "Deccan Veterinary Care",  "Pune, Maharashtra",   "9822033445", "vikram.d@deccanvets.in",       "Surgery"),
    ("Dr. Sneha Kulkarni",   "Baner Animal Hospital",   "Pune, Maharashtra",   "9822055667", "sneha.k@banervets.in",         "Vaccinations & Preventive Care"),
    ("Dr. Rahul Mehta",      "Bandra Vet Clinic",       "Mumbai, Maharashtra", "9819011223", "rahul.mehta@bandravets.in",    "Small Animals"),
    ("Dr. Priya Nair",       "Andheri Pet Hospital",    "Mumbai, Maharashtra", "9819033445", "priya.nair@andherivets.in",    "Dermatology"),
    ("Dr. Arjun Reddy",      "Whitefield Animal Clinic","Bengaluru, Karnataka","9880011223", "arjun.reddy@wfvets.in",        "Exotic Animals"),
    ("Dr. Kavya Iyer",       "Indiranagar Vet Care",    "Bengaluru, Karnataka","9880033445", "kavya.iyer@indiranagarvets.in","Small Animals"),
    ("Dr. Sanjay Verma",     "Saket Pet Hospital",      "Delhi, NCR",          "9871011223", "sanjay.verma@saketvets.in",    "Surgery"),
    ("Dr. Meera Pillai",     "Hitech City Vet Clinic",  "Hyderabad, Telangana","9848011223", "meera.pillai@hitechvets.in",   "Vaccinations & Preventive Care"),
    ("Dr. Karan Singh",      "Sector 18 Animal Clinic", "Noida, Uttar Pradesh","9910011223", "karan.singh@noidavets.in",     "Small Animals"),
]


def main():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    inserted = 0
    for name, clinic, location, phone, email, specialty in SAMPLE_VETS:
        cur.execute("SELECT 1 FROM Veterinarians WHERE Name = ?", (name,))
        if cur.fetchone():
            continue
        cur.execute(
            """INSERT INTO Veterinarians (Name, Clinic_Name, Location, Phone, Email, Specialty)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (name, clinic, location, phone, email, specialty),
        )
        inserted += 1

    conn.commit()
    conn.close()
    console.print("[info]" + f"Seeded {inserted} new veterinarian record(s) (skipped any already present)." + "[/info]")


if __name__ == "__main__":
    main()

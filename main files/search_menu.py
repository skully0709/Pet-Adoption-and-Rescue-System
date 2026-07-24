"""
MODULE 3: Pet Search & Discovery
Access Level: Admin (Full Access) | Adopter (Available Pets Only)
Owner: Kadambari
"""

from db_functions import get_connection, AVAILABLE_SQL
import ui
from ui import console


def search_menu(user=None):
    conn = get_connection()
    cur = conn.cursor()

    while True:
        ui.section("PET SEARCH & DISCOVERY")
        console.print("[accent]1.[/accent] Display All Available Pets")
        console.print("[accent]2.[/accent] Search by Name")
        console.print("[accent]3.[/accent] Search by Breed")
        console.print("[accent]4.[/accent] Search by Species")
        console.print("[accent]5.[/accent] Search by Age")
        console.print("[accent]6.[/accent] Search by Health Status")
        console.print("[accent]7.[/accent] Search by Shelter Location")
        console.print("[accent]8.[/accent] View Pet Details")
        console.print("[accent]9.[/accent] Back")
        choice = input("\nEnter Choice : ")

        match choice:
            case "1":
                cur.execute(f"""
                    SELECT Pet_ID, Name, Species, Breed, Age, Health_Status
                    FROM Pets WHERE {AVAILABLE_SQL}
                """)
                data = cur.fetchall()
                if data:
                    ui.table(["Pet ID", "Name", "Species", "Breed", "Age", "Health"], data)
                else:
                    ui.warn("No pets available.")

            case "2":
                name = input("Enter Pet Name : ")
                cur.execute(f"""
                    SELECT Pet_ID, Name, Species, Breed, Age, Health_Status
                    FROM Pets WHERE Name LIKE ? AND {AVAILABLE_SQL}
                """, ('%' + name + '%',))
                data = cur.fetchall()
                if data:
                    ui.table(["Pet ID", "Name", "Species", "Breed", "Age", "Health"], data)
                else:
                    ui.error("Pet not found.")

            case "3":
                breed = input("Enter Breed : ")
                cur.execute(f"""
                    SELECT Pet_ID, Name, Species, Breed, Age, Health_Status
                    FROM Pets WHERE Breed LIKE ? AND {AVAILABLE_SQL}
                """, ('%' + breed + '%',))
                data = cur.fetchall()
                if data:
                    ui.table(["Pet ID", "Name", "Species", "Breed", "Age", "Health"], data)
                else:
                    ui.error("No matching pets.")

            case "4":
                species = input("Enter Species : ")
                cur.execute(f"""
                    SELECT Pet_ID, Name, Species, Breed, Age, Health_Status
                    FROM Pets WHERE Species = ? AND {AVAILABLE_SQL}
                """, (species,))
                data = cur.fetchall()
                if data:
                    ui.table(["Pet ID", "Name", "Species", "Breed", "Age", "Health"], data)
                else:
                    ui.warn("No pets found.")

            case "5":
                age = int(input("Enter Age : "))
                cur.execute(f"""
                    SELECT Pet_ID, Name, Species, Breed, Age, Health_Status
                    FROM Pets WHERE Age = ? AND {AVAILABLE_SQL}
                """, (age,))
                data = cur.fetchall()
                if data:
                    ui.table(["Pet ID", "Name", "Species", "Breed", "Age", "Health"], data)
                else:
                    ui.warn("No pets found.")

            case "6":
                health = input("Enter Health Status : ")
                cur.execute(f"""
                    SELECT Pet_ID, Name, Species, Breed, Age, Health_Status
                    FROM Pets WHERE Health_Status = ? AND {AVAILABLE_SQL}
                """, (health,))
                data = cur.fetchall()
                if data:
                    ui.table(["Pet ID", "Name", "Species", "Breed", "Age", "Health"], data)
                else:
                    ui.warn("No pets found.")

            case "7":
                location = input("Enter Location : ")
                cur.execute(f"""
                    SELECT Pets.Pet_ID, Pets.Name, Pets.Species, Pets.Breed, Pets.Age,
                           Shelters.Shelter_Name, Shelters.Location
                    FROM Pets JOIN Shelters ON Pets.Shelter_ID = Shelters.Shelter_ID
                    WHERE Shelters.Location LIKE ? AND {AVAILABLE_SQL}
                """, ('%' + location + '%',))
                data = cur.fetchall()
                if data:
                    ui.table(["Pet ID", "Name", "Species", "Breed", "Age", "Shelter", "Location"], data)
                else:
                    console.print("No Available pets found in this location.")

            case "8":
                petid = int(input("Enter Pet ID : "))
                cur.execute("""
                    SELECT Pets.Pet_ID, Pets.Name, Pets.Species, Pets.Breed, Pets.Age,
                           Pets.Health_Status, Pets.Adoption_Status,
                           Shelters.Shelter_Name, Shelters.Location,
                           Vaccinations.Vaccine_Name, Vaccinations.Date_Administered,
                           Vaccinations.Next_Due_Date, Vaccinations.Veterinarian
                    FROM Pets
                    JOIN Shelters ON Pets.Shelter_ID = Shelters.Shelter_ID
                    LEFT JOIN Vaccinations ON Pets.Pet_ID = Vaccinations.Pet_ID
                    WHERE Pets.Pet_ID = ?
                """, (petid,))
                row = cur.fetchone()

                if row:
                    details = [
                        ["Pet ID", row[0]], ["Name", row[1]], ["Species", row[2]],
                        ["Breed", row[3]], ["Age", row[4]], ["Health Status", row[5]],
                        ["Adoption Status", row[6]], ["Shelter", row[7]], ["Location", row[8]],
                        ["Vaccine", row[9]], ["Vaccinated On", row[10]],
                        ["Next Due", row[11]], ["Veterinarian", row[12]],
                    ]
                    ui.key_value_panel(details, title=f"Pet Details — {row[1]}")
                else:
                    ui.error("Pet not found.")

            case "9":
                conn.close()
                return

            case _:
                ui.error("Invalid Choice")

import sqlite3

# Connect to the database
conn = sqlite3.connect(r"C:\Users\HP\Downloads\petadoption.db")
cursor = conn.cursor()

def add_vaccination():
    pet_id = int(input("Enter Pet ID: "))
    vaccine_name = input("Enter Vaccine Name: ")
    vaccination_date = input("Enter Vaccination Date (YYYY-MM-DD): ")
    next_due_date = input("Enter Next Due Date (YYYY-MM-DD): ")
    veterinarian = input("Enter Veterinarian Name: ")

    cursor.execute("""
        INSERT INTO Vaccinations
        (Pet_ID, Vaccine_Name, Vaccination_Date, Next_Due_Date, Veterinarian)
        VALUES (?, ?, ?, ?, ?)
    """, (pet_id, vaccine_name, vaccination_date, next_due_date, veterinarian))

    conn.commit()
    print("Vaccination record added successfully!")

def view_medical_history():
    pet_id = int(input("Enter Pet ID: "))

    cursor.execute("""
        SELECT Vaccine_Name, Vaccination_Date, Next_Due_Date, Veterinarian
        FROM Vaccinations
        WHERE Pet_ID = ?
    """, (pet_id,))

    records = cursor.fetchall()

    if records:
        print("\n----- Medical History -----")
        for record in records:
            print(f"Vaccine Name      : {record[0]}")
            print(f"Vaccination Date  : {record[1]}")
            print(f"Next Due Date     : {record[2]}")
            print(f"Veterinarian      : {record[3]}")
            print("-" * 30)
    else:
        print("No vaccination records found.")

while True:
    print("\n===== Vaccination Management =====")
    print("1. Add Vaccination")
    print("2. View Medical History")
    print("3. Exit")

    choice = input("Enter your choice: ")

    if choice == "1":
        add_vaccination()

    elif choice == "2":
        view_medical_history()

    elif choice == "3":
        print("Thank You!")
        break

    else:
        print("Invalid Choice!")

conn.close()
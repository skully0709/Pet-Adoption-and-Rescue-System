import sqlite3

# Database Connection
conn = sqlite3.connect("petadoption (2).db")
cursor = conn.curso


#  Add New Pet 

def add_pets():
    name = input("Enter Pet Name : ")
    species = input("Enter Species : ")
    breed = input("Enter Breed : ")
    age = int(input("Enter Age : "))

    print("\nHealth Status")
    print("1. Healthy")
    print("2. Needs Care")
    print("3. Special Needs")

    h = input("Choose : ")

    if h == "1":
        health = "Healthy"
    elif h == "2":
        health = "Needs Care"
    else:
        health = "Special Needs"

    status = "Available"

    shelter = int(input("Enter Shelter ID : "))

    cursor.execute("""
    INSERT INTO Pets
    (Name,Species,Breed,Age,Health_Status,Adoption_Status,Shelter_ID)
    VALUES(?,?,?,?,?,?,?)
    """,(name,species,breed,age,health,status,shelter))

    conn.commit()

    print("\nPet Added Successfully")


#  View Pets 

def view_pet():

    cursor.execute("SELECT * FROM Pets")

    data = cursor.fetchall()

    print("\n-----------------------------")

    for row in data:
        print(row)


#  Update Age 

def update_pet():

    while True:

        print("\n========== UPDATE PET ==========")
        print("1. Update by Pet ID")
        print("2. Update by Pet Name")
        print("3. Back")

        choice = input("Enter Choice : ")

        match choice:

            case "1":

                pid = int(input("Enter Pet ID : "))

                age = int(input("Enter New Age : "))

                print("\nHealth Status")
                print("1. Healthy")
                print("2. Needs Care")
                print("3. Special Needs")

                ch = input("Enter Choice : ")

                match ch:
                    case "1":
                        health = "Healthy"
                    case "2":
                        health = "Needs Care"
                    case "3":
                        health = "Special Needs"
                    case _:
                        print("Invalid Choice")
                        continue

#  Update Health 

def update_health():

    while True:

        print("\n========== UPDATE HEALTH STATUS ==========")
        print("1. Update by Pet ID")
        print("2. Update by Pet Name")
        print("3. Back")

        choice = input("Enter Choice : ")

        match choice:
            case "1":

                pet_id = int(input("Enter Pet ID : "))

                print("\nSelect Health Status")
                print("1. Healthy")
                print("2. Needs Care")
                print("3. Special Needs")

                ch = input("Enter Choice : ")

                match ch:
                    case "1":
                        health = "Healthy"
                    case "2":
                        health = "Needs Care"
                    case "3":
                        health = "Special Needs"
                    case _:
                        print("Invalid Choice")
                        continue

                cursor.execute("""
                    UPDATE Pets
                    SET Health_Status = ?
                    WHERE Pet_ID = ?
                """, (health, pet_id))

                conn.commit()

                if cursor.rowcount > 0:
                    print("Health Status Updated Successfully.")
                else:
                    print("Pet ID Not Found.")

            case "2":

                pet_name = input("Enter Pet Name : ")

                print("\nSelect Health Status")
                print("1. Healthy")
                print("2. Needs Care")
                print("3. Special Needs")

                ch = input("Enter Choice : ")

                match ch:
                    case "1":
                        health = "Healthy"
                    case "2":
                        health = "Needs Care"
                    case "3":
                        health = "Special Needs"
                    case _:
                        print("Invalid Choice")
                        continue

                cursor.execute("""
                    UPDATE Pets
                    SET Health_Status = ?
                    WHERE Name = ?
                """, (health, pet_name))

                conn.commit()

                if cursor.rowcount > 0:
                    print("Health Status Updated Successfully.")
                else:
                    print("Pet Name Not Found.")

            case "3":
                break

            case _:
                print("Invalid Choice")

#  Update Status -

def update_status():

    pid = int(input("Enter Pet ID : "))

    print("1. Available")
    print("2. Pending")
    print("3. Adopted")

    ch=input("Choose : ")

    if ch=="1":
        status="Available"
    elif ch=="2":
        status="Pending"
    else:
        status="Adopted"

    cursor.execute("""
    UPDATE Pets
    SET Adoption_Status=?
    WHERE Pet_ID=?
    """,(status,pid))

    conn.commit()

    print("Status Updated Successfully")


#  Delete Pet 

def delete_pet():

    while True:

        print("\n========== DELETE PET ==========")
        print("1. Delete by Pet ID")
        print("2. Delete by Pet Name")
        print("3. Delete All Records")
        print("4. Back")

        choice = input("Enter Choice : ")

        match choice:

            #  Delete by Pet ID 
            case "1":

                pet_id = int(input("Enter Pet ID : "))

                confirm = input("Are you sure? (Y/N) : ")

                if confirm.upper() == "Y":

                    cursor.execute("""
                    DELETE FROM Pets
                    WHERE Pet_ID=?
                    """, (pet_id,))

                    conn.commit()

                    if cursor.rowcount > 0:
                        print("Pet Deleted Successfully.")
                    else:
                        print("Pet ID Not Found.")

                else:
                    print("Deletion Cancelled.")

            # Delete by Pet Name 
            case "2":

                pet_name = input("Enter Pet Name : ")

                confirm = input("Are you sure? (Y/N) : ")

                if confirm.upper() == "Y":

                    cursor.execute("""
                    DELETE FROM Pets
                    WHERE Name=?
                    """, (pet_name,))

                    conn.commit()

                    if cursor.rowcount > 0:
                        print("Pet Deleted Successfully.")
                    else:
                        print("Pet Name Not Found.")

                else:
                    print("Deletion Cancelled.")

            # Delete All Records
            case "3":

                confirm = input("Delete ALL pet records? (YES/NO) : ")

                if confirm.upper() == "YES":

                    cursor.execute("DELETE FROM Pets")

                    conn.commit()

                    print("All Pet Records Deleted Successfully.")

                else:
                    print("Deletion Cancelled.")

            
            case "4":
                break

            case _:
                print("Invalid Choice")

# Menu 

while True:

    print("\n========= PET INVENTORY =========")

    print("1. Add New Pet")
    print("2. View All Pets")
    print("3. Update Pet Age")
    print("4. Update Health Status")
    print("5. Update Adoption Status")
    print("6. Delete Pet")
    print("7. Exit")

    ch=input("Enter Choice : ")

    if ch=="1":
        add_pet()

    elif ch=="2":
        view_pet()

    elif ch=="3":
        update_age()

    elif ch=="4":
        update_health()

    elif ch=="5":
        update_status()

    elif ch=="6":
        delete_pet()

    elif ch=="7":
        conn.close()
        print("Thank You")
        break

    else:
        print("Invalid Choice")

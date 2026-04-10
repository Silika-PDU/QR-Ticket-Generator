import qrcode
import hashlib

def main():
    name = input("Enter Your Name: ")
    student_id = input("Enter your student ID: ")
    unique_id = hasher(name, student_id)
    save_id(unique_id)
    ticket_printer(unique_id)

def hasher(name, student_id):
    combined = name.strip().lower() + "|" + student_id.strip()
    return hashlib.sha256(combined.encode()).hexdigest()[:12]

def ticket_printer(unique_id):
    img = qrcode.make(unique_id)
    img.save(f"{unique_id}.png")

def save_id(unique_id):
    with open("valid_ids.txt", "a") as file:
        file.write(unique_id + "\n")

if __name__ == "__main__":
    main()
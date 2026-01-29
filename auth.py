# auth.py
# This file should be placed in the same directory as app.py
import json

# --- Configuration ---
STUDENTS_FILE = "students.json" # Path to your students data

# --- Predefined User Accounts ---
# Passwords should be hashed in a real application.
# For simplicity, using plain text here.
PREDEFINED_USERS = {
    "admin": {"password": "admin@123", "role": "admin"},
    "teacher": {"password": "teacher@123", "role": "invigilator"}
    # Add more invigilators if needed:
    # "invigilator2": {"password": "password123", "role": "invigilator"}
}

def load_students_data():
    """Loads student data for authentication and information retrieval."""
    try:
        with open(STUDENTS_FILE, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"Warning: {STUDENTS_FILE} not found during auth check.")
        return {}
    except json.JSONDecodeError:
        print(f"Warning: Could not decode {STUDENTS_FILE} during auth check.")
        return {}

def verify_login(username, password):
    """
    Verifies login credentials and returns user info including role.
    Returns: dict {'username': str, 'role': str} or None if auth fails
    """
    # Check predefined users (admin, invigilators)
    user_info = PREDEFINED_USERS.get(username)
    if user_info and user_info["password"] == password:
        return {"username": username, "role": user_info["role"]}

    # Check student users (UID as username and password)
    # In a real app, students would have more secure, distinct passwords.
    students = load_students_data()
    if username in students: # Assuming username is the student's UID (NFC ID)
        # For this example, student's password is their UID
        if password == username:
            return {"username": username, "role": "student", "details": students[username]}
        # If students had their own passwords:
        # student_record = students[username]
        # if student_record.get("password") == password: # Assuming a "password" field in students.json
        #     return {"username": username, "role": "student", "details": student_record}


    return None


import flask
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import json
import time
import os
from PIL import Image 
import pyqrcode 
import io
import base64
import requests 

from utils import (
    encrypt_message, decrypt_message_with_key, AES_KEY, generate_ticket, is_ticket_expired
)
from auth import verify_login, load_students_data 

app = Flask(__name__)
# Use an env var for the secret key in production. If not set, a random key is generated for dev.
app.secret_key = os.environ.get('FLASK_SECRET_KEY', os.urandom(24))
# Security-related session cookie settings (toggle SESSION_COOKIE_SECURE in production)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SECURE'] = (os.environ.get('SESSION_COOKIE_SECURE', 'False') == 'True')
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0 

# --- Pinata Configuration (loaded from environment) ---
# For security, do NOT store API keys in source control. Set these via environment variables or a secrets manager.
PINATA_API_KEY = os.environ.get('PINATA_API_KEY')
PINATA_SECRET_API_KEY = os.environ.get('PINATA_SECRET_API_KEY')
PINATA_BASE_URL = os.environ.get('PINATA_BASE_URL', 'https://api.pinata.cloud')
PINATA_GATEWAY_URL = os.environ.get('PINATA_GATEWAY_URL', 'https://gateway.pinata.cloud/ipfs') 

# --- Redirector App Configuration (env-configurable) ---
# IMPORTANT: Replace with the actual URL where your redirect.html will be hosted or set via env var
REDIRECTOR_APP_BASE_URL = os.environ.get('REDIRECTOR_APP_BASE_URL', 'https://your-redirector-app.example.com') # Set via env in production

# --- Constants and Configuration ---
STUDENTS_FILE = "students.json"
VALIDATED_TODAY = {} 
AVAILABLE_EXAM_HALLS = ["Hall A", "Hall B", "Hall C", "Hall D", "Room 101", "Room 102"]

# --- Helper Functions --- (save_students_data, get_student_display_list - remain the same)
def save_students_data(data):
    try:
        with open(STUDENTS_FILE, 'w') as f:
            json.dump(data, f, indent=2)
        return True
    except IOError:
        app.logger.error(f"Error: Could not write to {STUDENTS_FILE}.")
        return False

def get_student_display_list():
    students = load_students_data()
    display_list = []
    for uid, details in students.items():
        display_list.append({"value": uid, "text": f"{details.get('name', 'N/A')} ({details.get('student_id', 'N/A')})"})
    return sorted(display_list, key=lambda x: x['text'])


# --- Decorators for Role-Based Access --- (remains the same)
from functools import wraps

def login_required(role=None):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_role' not in session:
                flask.flash("Please log in to access this page.", "warning")
                return redirect(url_for('login_route'))
            if role and session['user_role'] not in (role if isinstance(role, list) else [role]):
                flask.flash("You do not have permission to access this page.", "error")
                return redirect(url_for('landing_route')) 
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# --- Main Routes --- (landing_route, login_route, logout_route - remain the same)
@app.route('/')
def landing_route():
    if 'user_role' in session:
        if session['user_role'] == 'admin':
            return redirect(url_for('admin_dashboard_route'))
        elif session['user_role'] == 'invigilator':
            return redirect(url_for('invigilator_dashboard_route'))
        elif session['user_role'] == 'student':
            return redirect(url_for('student_dashboard_route'))
    return redirect(url_for('login_route'))

@app.route('/login', methods=['GET', 'POST'])
def login_route():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user_auth_info = verify_login(username, password)

        if user_auth_info:
            session['logged_in'] = True
            session['username'] = user_auth_info['username']
            session['user_role'] = user_auth_info['role']
            if user_auth_info['role'] == 'student':
                session['student_details'] = user_auth_info.get('details', {})
            
            flask.flash('Login Successful!', 'success')
            return redirect(url_for('landing_route'))
        else:
            flask.flash('Invalid username or password.', 'error')
    
    if session.get('logged_in'): 
        return redirect(url_for('landing_route'))
    return render_template('login_v2.html') # Assuming you have login_v2.html

@app.route('/logout')
@login_required()
def logout_route():
    session.clear()
    flask.flash('You have been successfully logged out.', 'info')
    return redirect(url_for('login_route'))

# --- Admin Routes ---
@app.route('/admin/dashboard')
@login_required(role='admin')
def admin_dashboard_route():
    # ... (student loading logic remains the same) ...
    student_list_for_dropdown = get_student_display_list()
    pinata_configured = True
    if not PINATA_API_KEY or not PINATA_SECRET_API_KEY:
        flask.flash("Warning: Pinata API keys are not configured (set PINATA_API_KEY and PINATA_SECRET_API_KEY environment variables). QR upload to IPFS will fail.", "error")
        pinata_configured = False
    if REDIRECTOR_APP_BASE_URL == "https://your-redirector-app.vercel.app" and pinata_configured:
        flask.flash("Warning: REDIRECTOR_APP_BASE_URL in app.py is a placeholder. Update it with your deployed redirector page URL for NFC links to work correctly.", "warning")
    
    return render_template('admin_dashboard.html', # Use the existing admin_dashboard_html_v2_pinata
                           username=session.get('username'),
                           student_dropdown_list=student_list_for_dropdown,
                           available_exam_halls=AVAILABLE_EXAM_HALLS)

@app.route('/admin/get_student_details/<student_uid>')
@login_required(role='admin')
def admin_get_student_details_route(student_uid):
    # ... (remains the same) ...
    students = load_students_data()
    student_details = students.get(student_uid)
    if student_details:
        return jsonify(student_details)
    return jsonify({"error": "Student not found"}), 404


@app.route('/admin/assign_hall', methods=['POST'])
@login_required(role='admin')
def admin_assign_hall_route():
    # ... (remains the same) ...
    student_uid = request.form.get('student_uid')
    exam_hall = request.form.get('exam_hall')

    if not student_uid or not exam_hall:
        return jsonify({"status": "error", "message": "Student UID and Exam Hall are required."}), 400

    students = load_students_data()
    if student_uid not in students:
        return jsonify({"status": "error", "message": "Student not found."}), 404

    students[student_uid]['assigned_exam_hall'] = exam_hall
    if save_students_data(students):
        return jsonify({"status": "success", "message": f"Exam hall '{exam_hall}' assigned to student {students[student_uid]['name']}."})
    else:
        return jsonify({"status": "error", "message": "Failed to save student data."}), 500


@app.route('/admin/generate_and_upload_qr', methods=['POST'])
@login_required(role='admin')
def admin_generate_and_upload_qr_route():
    if not PINATA_API_KEY or not PINATA_SECRET_API_KEY:
        return jsonify({"status": "error", "message": "Pinata API keys are not configured on the server. Set PINATA_API_KEY and PINATA_SECRET_API_KEY env vars."}), 500

    student_uid = request.form.get('student_uid')
    # ... (student data validation remains the same) ...
    students = load_students_data()
    student = students.get(student_uid)
    if not student: return jsonify({"status": "error", "message": "Student not found."}), 404
    if not student.get('assigned_exam_hall'): return jsonify({"status": "error", "message": f"Student {student.get('name')} has no exam hall assigned."}), 400

    encrypted_student_payload_dict = {
        "uid": student.get('nfc_uid'), 
        "name": student.get('name'),
        "student_id": student.get('student_id'), 
        "assigned_exam_hall": student.get('assigned_exam_hall'),
        "timestamp": int(time.time()), 
    }
    encrypted_student_payload_str = encrypt_message(json.dumps(encrypted_student_payload_dict))

    try:
        qr_code_obj = pyqrcode.create(encrypted_student_payload_str)
        qr_buffer = io.BytesIO()
        qr_code_obj.png(qr_buffer, scale=5)
        qr_buffer.seek(0)
        
        img_str_b64 = base64.b64encode(qr_buffer.getvalue()).decode('utf-8')
        original_qr_image_data_url = f"data:image/png;base64,{img_str_b64}"
        qr_buffer.seek(0)

        pinata_api_url = f"{PINATA_BASE_URL}/pinning/pinFileToIPFS"
        headers = {"pinata_api_key": PINATA_API_KEY, "pinata_secret_api_key": PINATA_SECRET_API_KEY}
        file_name = f"student_qr_{student_uid}_{int(time.time())}.png"
        files = {'file': (file_name, qr_buffer, 'image/png')}
        pinata_metadata = json.dumps({'name': f"StudentQR-{student.get('name', 'Unknown')}-{student_uid}"})
        payload_data = {'pinataMetadata': pinata_metadata, 'pinataOptions': json.dumps({'cidVersion': 1})}

        response = requests.post(pinata_api_url, files=files, headers=headers, data=payload_data)
        response.raise_for_status()
        pinata_result = response.json()
        ipfs_hash_cid = pinata_result.get('IpfsHash')

        if not ipfs_hash_cid:
            return jsonify({"status": "error", "message": "Pinata upload succeeded but no IPFS Hash (CID) returned."}), 500

        pinata_qr_image_url = f"{PINATA_GATEWAY_URL}/{ipfs_hash_cid}"

        # Construct the URL for the redirector page
        # Ensure targetUrl is URL-encoded if it contains special characters (Pinata URLs usually don't but good practice)
        import urllib.parse
        encoded_target_url = urllib.parse.quote_plus(pinata_qr_image_url)
        redirector_url_for_nfc = f"{REDIRECTOR_APP_BASE_URL}/redirect.html?targetUrl={encoded_target_url}&cid={ipfs_hash_cid}"
        
        app.logger.info(f"QR for {student_uid} uploaded. CID: {ipfs_hash_cid}. Redirector URL: {redirector_url_for_nfc}")

        return jsonify({
            "status": "success",
            "message": f"QR for {student.get('name')} generated and uploaded.",
            "original_qr_image_data_url": original_qr_image_data_url,
            "redirector_url_for_nfc": redirector_url_for_nfc, # NEW: URL for the redirector page
            "pinata_direct_qr_url": pinata_qr_image_url, # For reference
            "ipfs_cid": ipfs_hash_cid, # For reference
            "encrypted_payload_content": encrypted_student_payload_str,
        })

    except requests.exceptions.RequestException as e:
        app.logger.error(f"Pinata API request error: {e}")
        return jsonify({"status": "error", "message": f"Failed to upload QR to Pinata: {str(e)}"}), 500
    except Exception as e:
        app.logger.error(f"Error generating/uploading QR: {e}")
        return jsonify({"status": "error", "message": f"An unexpected error occurred: {str(e)}"}), 500

# --- NEW Unpin Endpoint ---
@app.route('/api/unpin_from_ipfs/<ipfs_cid>', methods=['POST', 'GET']) # Allow GET for simple testing from browser bar if needed
@login_required(role=['admin', 'invigilator']) # Or just admin if only admin should trigger this via redirector
def unpin_from_ipfs_route(ipfs_cid):
    if not PINATA_API_KEY or not PINATA_SECRET_API_KEY:
        return jsonify({"status": "error", "message": "Pinata API keys are not configured on the server. Set PINATA_API_KEY and PINATA_SECRET_API_KEY env vars."}), 503 # Service Unavailable

    if not ipfs_cid:
        return jsonify({"status": "error", "message": "IPFS CID is required for unpinning."}), 400

    unpin_url = f"{PINATA_BASE_URL}/pinning/unpin/{ipfs_cid}"
    headers = {
        "pinata_api_key": PINATA_API_KEY,
        "pinata_secret_api_key": PINATA_SECRET_API_KEY
    }

    try:
        response = requests.delete(unpin_url, headers=headers)
        
        if response.status_code == 200:
            app.logger.info(f"Successfully unpinned CID: {ipfs_cid} from Pinata.")
            return jsonify({"status": "success", "message": f"CID {ipfs_cid} unpinned successfully."})
        elif response.status_code == 404:
            app.logger.warn(f"CID: {ipfs_cid} not found on Pinata for unpinning. Might have been already unpinned or never existed.")
            return jsonify({"status": "info", "message": f"CID {ipfs_cid} not found or already unpinned."}), 404
        else:
            response.raise_for_status() # Raise an exception for other error codes
            
    except requests.exceptions.RequestException as e:
        app.logger.error(f"Error unpinning CID {ipfs_cid} from Pinata: {e}. Response: {e.response.text if e.response else 'No response'}")
        return jsonify({"status": "error", "message": f"Failed to unpin CID {ipfs_cid}: {str(e)}"}), 500
    except Exception as e:
        app.logger.error(f"Unexpected error during unpinning CID {ipfs_cid}: {e}")
        return jsonify({"status": "error", "message": "An unexpected error occurred during unpinning."}), 500


# --- Invigilator Routes --- (validate_qr_scan - remains the same)
@app.route('/invigilator/dashboard')
@login_required(role='invigilator')
def invigilator_dashboard_route():
    return render_template('invigilator_dashboard.html', 
                           username=session.get('username'),
                           available_exam_halls=AVAILABLE_EXAM_HALLS)

@app.route('/invigilator/validate_qr_scan', methods=['POST'])
@login_required(role='invigilator')
def invigilator_validate_qr_scan_route():
    encrypted_qr_data = request.json.get('qrScannedData') 
    invigilator_selected_hall = request.json.get('invigilatorHall')

    if not encrypted_qr_data or not invigilator_selected_hall:
        return jsonify({"status": "error", "message": "Missing QR data or invigilator hall."}), 400

    try:
        decrypted_payload_str = decrypt_message_with_key(encrypted_qr_data, AES_KEY)
        qr_data = json.loads(decrypted_payload_str) 

        student_uid = qr_data.get('uid')
        student_name = qr_data.get('name', 'N/A')
        student_roll_no = qr_data.get('student_id', 'N/A')
        student_assigned_hall_from_qr = qr_data.get('assigned_exam_hall')
        
        current_date_str = time.strftime("%Y-%m-%d")
        validation_key = (student_uid, invigilator_selected_hall, current_date_str)
        
        if validation_key in VALIDATED_TODAY:
            return jsonify({
                "status": "info", 
                "message": f"Student {student_name} ({student_roll_no}) has ALREADY BEEN VALIDATED for {invigilator_selected_hall} today.",
                "details": qr_data
            })

        if student_assigned_hall_from_qr == invigilator_selected_hall:
            VALIDATED_TODAY[validation_key] = time.time() 
            return jsonify({
                "status": "success", 
                "message": f"ATTENDANCE VALIDATED for {student_name} ({student_roll_no}). Student is in the correct hall ({student_assigned_hall_from_qr}). You may proceed.",
                "details": qr_data
            })
        else:
            return jsonify({
                "status": "error", 
                "message": f"HALL MISMATCH for {student_name} ({student_roll_no}). Student assigned to '{student_assigned_hall_from_qr}' (as per QR), but this is '{invigilator_selected_hall}'. Please check classroom.",
                "details": qr_data
            })

    except ValueError as e: 
        app.logger.error(f"QR Validation Error: {e}. Input was: {encrypted_qr_data[:100]}...") 
        return jsonify({"status": "error", "message": f"Invalid QR Code or Decryption Failed: {str(e)}"}), 400
    except Exception as e:
        app.logger.error(f"Unexpected QR Validation Error: {e}")
        return jsonify({"status": "error", "message": "An unexpected error occurred during QR validation."}), 500

# --- Student Routes --- (student_dashboard_route - remains the same)
@app.route('/student/dashboard')
@login_required(role='student')
def student_dashboard_route():
    student_uid = session.get('username') 
    students_data = load_students_data()
    student_info = students_data.get(student_uid)

    if not student_info:
        flask.flash("Could not retrieve your details. Please log out and try again.", "error")
        return redirect(url_for('logout_route'))
        
    return render_template('student_dashboard.html', 
                           username=student_info.get('name', session.get('username')), 
                           student=student_info)


if __name__ == '__main__':
    print("Starting Flask Attendance System with Roles, Pinata & Redirector Flow...")

    # Check important config and warn if missing
    if not PINATA_API_KEY or not PINATA_SECRET_API_KEY:
        print("CRITICAL WARNING: PINATA API KEYS are not configured. QR upload to IPFS will fail unless you set PINATA_API_KEY and PINATA_SECRET_API_KEY environment variables.")
    if REDIRECTOR_APP_BASE_URL == 'https://your-redirector-app.example.com':
        print("WARNING: REDIRECTOR_APP_BASE_URL is using the default placeholder. Update the environment variable for NFC links to function correctly.")

    # Clear daily validation map and run app
    VALIDATED_TODAY.clear()

    debug_mode = (os.environ.get('FLASK_DEBUG', 'False') == 'True')
    port = int(os.environ.get('PORT', 5001))
    app.run(debug=debug_mode, port=port)

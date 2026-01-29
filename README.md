# Secure Attendance System (Flask)

🔧 **Short description**
A lightweight Flask-based attendance validation system for exams that uses encrypted QR codes, IPFS (via Pinata), and NFC redirector links. This repository is prepared for professional use with environment-driven configuration, tests, and CI.

## Features ✅
- Role-based access (admin, invigilator, student)
- Encrypted QR payloads (AES-CBC)
- IPFS upload/unpin via Pinata
- Invigilator QR scanner (browser camera)
- Configurable via environment variables for secure deployment

## Quick start 🚀
1. Create and activate a virtual environment (recommended):
   python -m venv .venv
   .venv\Scripts\activate   # Windows

2. Install dependencies:
   pip install -r requirements.txt

3. Copy environment template and edit:
   cp .env.example .env
   # Edit .env and add your PINATA keys, AES key (hex), and secret key.

4. Run tests:
   pytest

5. Run the app (dev):
   set FLASK_DEBUG=True
   python app.py

## Environment variables (important) 🔒
- PINATA_API_KEY - Pinata API key
- PINATA_SECRET_API_KEY - Pinata secret key
- REDIRECTOR_APP_BASE_URL - Hosted redirector page base URL
- FLASK_SECRET_KEY - Flask session secret key
- AES_KEY_HEX - AES encryption key (hex string, 16/24/32 bytes)
- FLASK_DEBUG - set to True for debug mode during development
- PORT - port to run the Flask app
- SESSION_COOKIE_SECURE - set to True in production when serving over HTTPS

> Note: Do NOT store secrets in the repository. Use environment variables or a secrets manager.

## Tests & CI ✅
- Tests are implemented using pytest in `tests/`.
- GitHub Actions workflow is included at `.github/workflows/ci.yml` to run tests on push and pull requests.

## Security notes ⚠️
- Replace the demo AES key by setting `AES_KEY_HEX` before deploying.
- Rotate Pinata keys if they were previously leaked.
- Consider adding CSRF protection and HTTPS session cookie enforcement for production.

## License
MIT — see `LICENSE`.

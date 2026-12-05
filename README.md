# Smart Campus Event Management System

A Flask + MySQL college event management starter application.

## Included features
- Student and faculty registration/login
- Admin, faculty and student role-based access
- Faculty event proposals and admin approval
- Approved event listing and student registration
- Duplicate-registration prevention and participant limits
- Unique QR passes and organizer QR scanning
- Attendance recording
- PDF participation certificates for verified attendees
- Student feedback
- In-app notifications
- Admin summary reports

## 1. Requirements
- Python 3.10+
- MySQL 8+
- VS Code or PyCharm

## 2. Setup database
1. Open MySQL Workbench.
2. Open `schema.sql`.
3. Execute the complete script.

## 3. Setup Python
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## 4. Configure environment
Copy `.env.example` to `.env` and update your MySQL password and secret key.

## 5. Create an admin account
First register a normal account through the website. Then run this SQL in MySQL Workbench, replacing the email:
```sql
UPDATE users SET role='admin' WHERE email='your-admin-email@example.com';
```
Do not provide public admin registration.

## 6. Run
```bash
python app.py
```
Open `http://127.0.0.1:5000`.

## Important notes
- This is an educational starter project. Test it locally before demonstration.
- The QR scanner requires camera permission and usually works on localhost or HTTPS.
- The scanner page currently allows faculty/admin users to scan any valid registration token. For production, add event-to-organizer assignment checks and event-specific scan authorization.
- Add CSRF protection (for example Flask-WTF), rate limiting, email verification and secure deployment configuration before production use.
- Keep `.env` private and never commit it to GitHub.
- Use a strong random `SECRET_KEY`; disable Flask debug mode when deploying.
- The certificate is generated only after attendance is marked present.

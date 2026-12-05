import os, secrets
from datetime import date
from functools import wraps
from io import BytesIO

import mysql.connector
import qrcode
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file, abort
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from reportlab.pdfgen import canvas

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-development-key")

def db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "smart_campus")
    )

def query(sql, params=(), one=False, commit=False):
    conn = db()
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params)
    result = cur.fetchone() if one else cur.fetchall()
    if commit:
        conn.commit()
    cur.close()
    conn.close()
    return result

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def roles(*allowed):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if session.get("role") not in allowed:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator

def notify(user_id, message):
    query("INSERT INTO notifications(user_id,message) VALUES(%s,%s)", (user_id, message), commit=True)

@app.route("/")
def home():
    events = query("""SELECT * FROM events WHERE status='approved'
                      AND event_date >= CURDATE() ORDER BY event_date LIMIT 6""")
    return render_template("home.html", events=events)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        role = request.form.get("role", "student")
        department_id = request.form.get("department_id") or None
        usn = request.form.get("usn") or None
        if role not in ("student", "faculty"):
            flash("Invalid account role.", "danger")
            return redirect(url_for("register"))
        try:
            query("""INSERT INTO users(name,email,password_hash,role,department_id,usn)
                     VALUES(%s,%s,%s,%s,%s,%s)""",
                  (name,email,generate_password_hash(password),role,department_id,usn), commit=True)
            flash("Account created. Please log in.", "success")
            return redirect(url_for("login"))
        except mysql.connector.IntegrityError:
            flash("Email or USN already exists.", "danger")
    departments = query("SELECT * FROM departments ORDER BY department_name")
    return render_template("register.html", departments=departments)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = query("SELECT * FROM users WHERE email=%s", (request.form["email"].lower(),), one=True)
        if user and check_password_hash(user["password_hash"], request.form["password"]):
            session.clear()
            session.update(user_id=user["user_id"], name=user["name"], role=user["role"])
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    role = session["role"]
    if role == "admin":
        stats = {
            "events": query("SELECT COUNT(*) n FROM events", one=True)["n"],
            "registrations": query("SELECT COUNT(*) n FROM registrations WHERE status='registered'", one=True)["n"],
            "students": query("SELECT COUNT(*) n FROM users WHERE role='student'", one=True)["n"],
            "pending": query("SELECT COUNT(*) n FROM events WHERE status='pending'", one=True)["n"]
        }
        events = query("SELECT e.*,u.name creator FROM events e JOIN users u ON e.created_by=u.user_id ORDER BY e.created_at DESC")
    elif role == "faculty":
        events = query("SELECT * FROM events WHERE created_by=%s ORDER BY created_at DESC", (session["user_id"],))
        stats = {"events": len(events)}
    else:
        events = query("""SELECT e.* FROM events e JOIN registrations r ON e.event_id=r.event_id
                          WHERE r.student_id=%s AND r.status='registered' ORDER BY e.event_date""",
                       (session["user_id"],))
        stats = {"registered": len(events)}
    notifications = query("SELECT * FROM notifications WHERE user_id=%s ORDER BY created_at DESC LIMIT 8",
                          (session["user_id"],))
    return render_template("dashboard.html", role=role, events=events, stats=stats, notifications=notifications)

@app.route("/events")
def events():
    items = query("""SELECT e.*,u.name creator FROM events e JOIN users u ON e.created_by=u.user_id
                     WHERE e.status='approved' ORDER BY e.event_date""")
    return render_template("events.html", events=items)

@app.route("/events/create", methods=["GET", "POST"])
@roles("faculty", "admin")
def create_event():
    if request.method == "POST":
        f = request.form
        query("""INSERT INTO events(title,description,event_date,start_time,venue,max_participants,
                 registration_deadline,created_by,status)
                 VALUES(%s,%s,%s,%s,%s,%s,%s,%s,'pending')""",
              (f["title"],f["description"],f["event_date"],f.get("start_time") or None,
               f["venue"],int(f["max_participants"]),f["registration_deadline"],session["user_id"]),
              commit=True)
        flash("Event proposal submitted for admin approval.", "success")
        return redirect(url_for("dashboard"))
    return render_template("create_event.html")

@app.route("/events/<int:event_id>")
def event_detail(event_id):
    event = query("SELECT * FROM events WHERE event_id=%s", (event_id,), one=True)
    if not event or (event["status"] != "approved" and session.get("role") != "admin"):
        abort(404)
    registered = False
    if session.get("user_id"):
        registered = bool(query("""SELECT registration_id FROM registrations
                                  WHERE student_id=%s AND event_id=%s AND status='registered'""",
                                (session["user_id"],event_id), one=True))
    count = query("SELECT COUNT(*) n FROM registrations WHERE event_id=%s AND status='registered'",
                  (event_id,), one=True)["n"]
    return render_template("event_detail.html", event=event, registered=registered, count=count)

@app.route("/events/<int:event_id>/register", methods=["POST"])
@roles("student")
def register_event(event_id):
    event = query("SELECT * FROM events WHERE event_id=%s AND status='approved'", (event_id,), one=True)
    if not event:
        abort(404)
    if event["event_date"] < date.today() or event["registration_deadline"] < date.today():
        flash("Registration deadline has passed.", "danger")
        return redirect(url_for("event_detail", event_id=event_id))
    count = query("SELECT COUNT(*) n FROM registrations WHERE event_id=%s AND status='registered'",
                  (event_id,), one=True)["n"]
    if count >= event["max_participants"]:
        flash("This event is full.", "danger")
        return redirect(url_for("event_detail", event_id=event_id))
    token = secrets.token_urlsafe(32)
    try:
        query("""INSERT INTO registrations(student_id,event_id,qr_token)
                 VALUES(%s,%s,%s)""", (session["user_id"],event_id,token), commit=True)
        notify(session["user_id"], f"Registration confirmed for {event['title']}.")
        flash("Registration successful. Your QR pass is ready.", "success")
    except mysql.connector.IntegrityError:
        flash("You are already registered for this event.", "warning")
    return redirect(url_for("my_registrations"))

@app.route("/my-registrations")
@roles("student")
def my_registrations():
    items = query("""SELECT r.*,e.title,e.event_date,e.venue FROM registrations r
                     JOIN events e ON r.event_id=e.event_id
                     WHERE r.student_id=%s ORDER BY e.event_date""", (session["user_id"],))
    return render_template("my_registrations.html", registrations=items)

@app.route("/qr/<int:registration_id>.png")
@roles("student")
def qr_image(registration_id):
    reg = query("""SELECT * FROM registrations WHERE registration_id=%s AND student_id=%s
                   AND status='registered'""", (registration_id,session["user_id"]), one=True)
    if not reg: abort(404)
    img = qrcode.make(reg["qr_token"])
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")

@app.route("/attendance")
@roles("faculty", "admin")
def attendance_page():
    return render_template("attendance.html")

@app.route("/attendance/scan", methods=["POST"])
@roles("faculty", "admin")
def attendance_scan():
    token = request.form.get("token", "").strip()
    reg = query("""SELECT r.registration_id,r.event_id,u.name,e.title FROM registrations r
                   JOIN users u ON r.student_id=u.user_id JOIN events e ON r.event_id=e.event_id
                   WHERE r.qr_token=%s AND r.status='registered'""", (token,), one=True)
    if not reg:
        return {"ok": False, "message": "Invalid registration QR."}, 404
    existing = query("SELECT attendance_id FROM attendance WHERE registration_id=%s",
                     (reg["registration_id"],), one=True)
    if existing:
        return {"ok": False, "message": "Attendance already recorded."}, 409
    query("INSERT INTO attendance(registration_id,attendance_status) VALUES(%s,'present')",
          (reg["registration_id"],), commit=True)
    return {"ok": True, "message": f"Attendance marked for {reg['name']} – {reg['title']}."}

@app.route("/certificates/<int:registration_id>.pdf")
@roles("student")
def certificate(registration_id):
    reg = query("""SELECT r.registration_id,u.name,e.title,e.event_date
                   FROM registrations r JOIN users u ON r.student_id=u.user_id
                   JOIN events e ON r.event_id=e.event_id
                   JOIN attendance a ON a.registration_id=r.registration_id
                   WHERE r.registration_id=%s AND r.student_id=%s AND a.attendance_status='present'""",
                (registration_id,session["user_id"]), one=True)
    if not reg: abort(403)
    buf = BytesIO()
    pdf = canvas.Canvas(buf, pagesize=(800, 560))
    pdf.setTitle("Participation Certificate")
    pdf.setFont("Helvetica-Bold", 28)
    pdf.drawCentredString(400, 440, "CERTIFICATE OF PARTICIPATION")
    pdf.setFont("Helvetica", 17)
    pdf.drawCentredString(400, 350, "This certificate is proudly presented to")
    pdf.setFont("Helvetica-Bold", 25)
    pdf.drawCentredString(400, 295, reg["name"])
    pdf.setFont("Helvetica", 16)
    pdf.drawCentredString(400, 235, f"For participating in {reg['title']}")
    pdf.drawCentredString(400, 200, f"Event date: {reg['event_date']}")
    pdf.setFont("Helvetica-Oblique", 12)
    pdf.drawCentredString(400, 90, "Smart Campus Event Management System")
    pdf.save()
    buf.seek(0)
    return send_file(buf, mimetype="application/pdf", as_attachment=True,
                     download_name="participation_certificate.pdf")

@app.route("/feedback/<int:event_id>", methods=["GET", "POST"])
@roles("student")
def feedback(event_id):
    attended = query("""SELECT a.attendance_id FROM attendance a JOIN registrations r
                        ON a.registration_id=r.registration_id
                        WHERE r.event_id=%s AND r.student_id=%s AND a.attendance_status='present'""",
                     (event_id,session["user_id"]), one=True)
    if not attended: abort(403)
    if request.method == "POST":
        query("""INSERT INTO feedback(student_id,event_id,rating,comments)
                 VALUES(%s,%s,%s,%s) ON DUPLICATE KEY UPDATE rating=VALUES(rating),comments=VALUES(comments)""",
              (session["user_id"],event_id,int(request.form["rating"]),request.form.get("comments","")),
              commit=True)
        flash("Thank you for your feedback.", "success")
        return redirect(url_for("dashboard"))
    event = query("SELECT * FROM events WHERE event_id=%s", (event_id,), one=True)
    return render_template("feedback.html", event=event)

@app.route("/admin/events")
@roles("admin")
def admin_events():
    items = query("""SELECT e.*,u.name creator FROM events e JOIN users u ON e.created_by=u.user_id
                     ORDER BY e.created_at DESC""")
    return render_template("admin_events.html", events=items)

@app.route("/admin/events/<int:event_id>/<action>", methods=["POST"])
@roles("admin")
def event_decision(event_id, action):
    if action not in ("approve", "reject"): abort(404)
    status = "approved" if action == "approve" else "rejected"
    event = query("SELECT * FROM events WHERE event_id=%s", (event_id,), one=True)
    if not event: abort(404)
    query("UPDATE events SET status=%s WHERE event_id=%s", (status,event_id), commit=True)
    notify(event["created_by"], f"Your event '{event['title']}' was {status}.")
    flash(f"Event {status}.", "success")
    return redirect(url_for("admin_events"))

@app.route("/admin/reports")
@roles("admin")
def reports():
    stats = {
        "events": query("SELECT COUNT(*) n FROM events", one=True)["n"],
        "approved": query("SELECT COUNT(*) n FROM events WHERE status='approved'", one=True)["n"],
        "students": query("SELECT COUNT(*) n FROM users WHERE role='student'", one=True)["n"],
        "registrations": query("SELECT COUNT(*) n FROM registrations WHERE status='registered'", one=True)["n"],
        "attendance": query("SELECT COUNT(*) n FROM attendance WHERE attendance_status='present'", one=True)["n"]
    }
    popular = query("""SELECT e.title,COUNT(r.registration_id) total FROM events e
                        LEFT JOIN registrations r ON e.event_id=r.event_id AND r.status='registered'
                        GROUP BY e.event_id ORDER BY total DESC LIMIT 10""")
    return render_template("reports.html", stats=stats, popular=popular)

@app.errorhandler(403)
def forbidden(_): return render_template("error.html", code=403, message="You do not have permission to access this page."), 403
@app.errorhandler(404)
def not_found(_): return render_template("error.html", code=404, message="The requested page was not found."), 404

if __name__ == "__main__":
    app.run(debug=True)

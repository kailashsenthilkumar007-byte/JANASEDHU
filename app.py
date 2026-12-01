import os
import sqlite3
import secrets
import click

from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, g, abort
)

from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename


# -----------------------------------------
# APPLICATION CONFIGURATION
# -----------------------------------------

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", secrets.token_hex(32)
)

app.config["DATABASE"] = os.path.join(
    app.root_path, "instance", "janasetu.db"
)

app.config["UPLOAD_FOLDER"] = os.path.join(
    app.root_path, "static", "uploads"
)

app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

ROLES = {
    "citizen", "student", "volunteer",
    "organisation", "moderator", "admin"
}

os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)


# -----------------------------------------
# DATABASE CONNECTION
# -----------------------------------------

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)

    if db is not None:
        db.close()


# -----------------------------------------
# DATABASE INITIALIZATION
# -----------------------------------------

def init_db():
    db = get_db()

    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'citizen',
            district TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            district TEXT NOT NULL,
            locality TEXT DEFAULT '',
            urgency TEXT DEFAULT 'Normal',
            status TEXT DEFAULT 'Submitted',
            image TEXT DEFAULT '',
            is_hidden INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(report_id) REFERENCES reports(id),
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS volunteer_offers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            message TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            UNIQUE(report_id, user_id),
            FOREIGN KEY(report_id) REFERENCES reports(id),
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            link TEXT DEFAULT '',
            is_read INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS ai_analyses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id INTEGER NOT NULL UNIQUE,
            detected_category TEXT,
            detected_priority TEXT,
            confidence REAL,
            ai_summary TEXT,
            recommended_action TEXT,
            model_name TEXT,
            verification_status TEXT DEFAULT 'Pending',
            verified_by INTEGER,
            verified_at TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(report_id) REFERENCES reports(id),
            FOREIGN KEY(verified_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS ai_audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            performed_by INTEGER,
            details TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(report_id) REFERENCES reports(id),
            FOREIGN KEY(performed_by) REFERENCES users(id)
        );
    """)

    db.commit()


# -----------------------------------------
# SECURITY HELPERS
# -----------------------------------------

def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):

        if not session.get("user_id"):
            flash("Please login to continue.", "warning")
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


def role_required(*allowed_roles):

    def decorator(function):

        @wraps(function)
        @login_required
        def wrapper(*args, **kwargs):

            db = get_db()

            user = db.execute(
                "SELECT role FROM users WHERE id = ?",
                (session["user_id"],)
            ).fetchone()

            if not user or user["role"] not in allowed_roles:
                abort(403)

            return function(*args, **kwargs)

        return wrapper

    return decorator


def csrf_protect():

    token = session.get("csrf_token")
    submitted = request.form.get("csrf_token")

    if not token or not submitted or not secrets.compare_digest(
        token, submitted
    ):
        abort(400, description="Invalid security token.")


@app.before_request
def prepare_request():

    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)


@app.context_processor
def inject_global_values():

    return {
        "current_user": get_current_user(),
        "csrf_token": session.get("csrf_token")
    }


def get_current_user():

    user_id = session.get("user_id")

    if not user_id:
        return None

    return get_db().execute(
        """
        SELECT id, name, email, role, district
        FROM users
        WHERE id = ?
        """,
        (user_id,)
    ).fetchone()


def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# -----------------------------------------
# NOTIFICATIONS
# -----------------------------------------

def create_notification(user_id, message, link=""):

    db = get_db()

    db.execute("""
        INSERT INTO notifications
        (user_id, message, link, created_at)
        VALUES (?, ?, ?, ?)
    """, (
        user_id,
        message,
        link,
        datetime.now().isoformat()
    ))

    db.commit()


# -----------------------------------------
# HOME PAGE
# -----------------------------------------

@app.route("/")
def index():

    db = get_db()

    reports = db.execute("""
        SELECT reports.*, users.name
        FROM reports
        JOIN users ON reports.user_id = users.id
        WHERE reports.is_hidden = 0
        ORDER BY reports.id DESC
        LIMIT 6
    """).fetchall()

    stats = {
        "reports": db.execute(
            "SELECT COUNT(*) FROM reports WHERE is_hidden = 0"
        ).fetchone()[0],

        "resolved": db.execute(
            """
            SELECT COUNT(*) FROM reports
            WHERE status = 'Resolved' AND is_hidden = 0
            """
        ).fetchone()[0],

        "volunteers": db.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'volunteer'"
        ).fetchone()[0],

        "members": db.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]
    }

    return render_template(
        "index.html",
        reports=reports,
        stats=stats
    )


# -----------------------------------------
# REGISTER
# -----------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        csrf_protect()

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "citizen")
        district = request.form.get("district", "").strip()

        if not name or not email or len(password) < 8:

            flash(
                "Enter valid details. Password must have at least 8 characters.",
                "danger"
            )

            return redirect(url_for("register"))

        if role not in {
            "citizen", "student", "volunteer", "organisation"
        }:

            flash("Invalid account type.", "danger")
            return redirect(url_for("register"))

        db = get_db()

        try:

            db.execute("""
                INSERT INTO users
                (name, email, password, role, district, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                name,
                email,
                generate_password_hash(password),
                role,
                district,
                datetime.now().isoformat()
            ))

            db.commit()

            flash(
                "Account created successfully. Please login.",
                "success"
            )

            return redirect(url_for("login"))

        except sqlite3.IntegrityError:

            flash(
                "This email is already registered.",
                "danger"
            )

    return render_template("register.html")


# -----------------------------------------
# LOGIN
# -----------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        csrf_protect()

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()

        user = db.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        if user and check_password_hash(user["password"], password):

            session.clear()

            session["user_id"] = user["id"]
            session["csrf_token"] = secrets.token_hex(32)

            flash(
                "Welcome back, " + user["name"] + "!",
                "success"
            )

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


# -----------------------------------------
# LOGOUT
# -----------------------------------------

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    csrf_protect()

    session.clear()

    flash("You have logged out.", "success")

    return redirect(url_for("index"))


# -----------------------------------------
# DASHBOARD
# -----------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    user_id = session["user_id"]
    user = get_current_user()

    # Personal reports remain available to the signed-in user.
    reports = db.execute("""
        SELECT * FROM reports
        WHERE user_id = ?
        ORDER BY id DESC
    """, (user_id,)).fetchall()

    # Community feed excludes reports hidden by moderators.
    recent_reports = db.execute("""
        SELECT reports.*, users.name
        FROM reports
        JOIN users ON users.id = reports.user_id
        WHERE reports.is_hidden = 0
        ORDER BY reports.id DESC
        LIMIT 6
    """).fetchall()

    total_reports = db.execute(
        "SELECT COUNT(*) FROM reports WHERE is_hidden = 0"
    ).fetchone()[0]
    pending_reports = db.execute("""
        SELECT COUNT(*) FROM reports
        WHERE status IN ('Submitted', 'Under Review', 'In Progress')
          AND is_hidden = 0
    """).fetchone()[0]
    resolved_reports = db.execute("""
        SELECT COUNT(*) FROM reports
        WHERE status = 'Resolved' AND is_hidden = 0
    """).fetchone()[0]

    notifications = db.execute("""
        SELECT * FROM notifications
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 5
    """, (user_id,)).fetchall()

    unread_count = db.execute("""
        SELECT COUNT(*) FROM notifications
        WHERE user_id = ? AND is_read = 0
    """, (user_id,)).fetchone()[0]

    return render_template(
        "dashboard.html",
        user=user,
        reports=reports,
        recent_reports=recent_reports,
        total_reports=total_reports,
        pending_reports=pending_reports,
        resolved_reports=resolved_reports,
        notifications=notifications,
        unread_count=unread_count
    )# -----------------------------------------
# CREATE COMMUNITY REPORT
# -----------------------------------------

@app.route("/reports/new", methods=["GET", "POST"])
@login_required
def create_report():

    if request.method == "POST":

        csrf_protect()

        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "Other").strip()
        district = request.form.get("district", "").strip()

        allowed_categories = {
            "Roads", "Water", "Electricity", "Sanitation",
            "Waste Management", "Public Safety", "Environment",
            "Healthcare", "Education", "Transport", "Other"
        }
        if category not in allowed_categories:
            category = "Other"

        # Support both locality and location form field names.
        locality = (
            request.form.get("locality")
            or request.form.get("location", "")
        ).strip()

        if not title or not description or not district:

            flash(
                "Please complete all required fields.",
                "danger"
            )

            return redirect(url_for("create_report"))

        urgency = request.form.get("priority", "Normal").strip()

        allowed_urgencies = {"Low", "Normal", "Medium", "High", "Critical"}

        if urgency not in allowed_urgencies:
            urgency = "Normal"

        # Basic keyword-based assistance.
        # This is not a trained AI model.
        urgent_words = [
            "emergency", "danger", "accident",
            "fire", "flood", "injured", "unsafe"
        ]

        text_to_check = (title + " " + description).lower()

        if any(word in text_to_check for word in urgent_words):
            urgency = "High"

        image_name = ""

        uploaded_file = request.files.get("image")

        if uploaded_file and uploaded_file.filename:

            if not allowed_file(uploaded_file.filename):

                flash(
                    "Only PNG, JPG, JPEG and WEBP images are allowed.",
                    "danger"
                )

                return redirect(url_for("create_report"))

            extension = secure_filename(
                uploaded_file.filename
            ).rsplit(".", 1)[1].lower()

            image_name = secrets.token_hex(16) + "." + extension

            uploaded_file.save(
                os.path.join(
                    app.config["UPLOAD_FOLDER"],
                    image_name
                )
            )

        db = get_db()

        cursor = db.execute("""
            INSERT INTO reports
            (
                user_id, title, description, category,
                district, locality, urgency, status,
                image, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'Submitted', ?, ?)
        """, (
            session["user_id"],
            title,
            description,
            category,
            district,
            locality,
            urgency,
            image_name,
            datetime.now().isoformat()
        ))

        report_id = cursor.lastrowid

        db.commit()

        flash(
            "Your community report has been submitted.",
            "success"
        )

        return redirect(
            url_for("report_detail", report_id=report_id)
        )

    return render_template("create_report.html")


# -----------------------------------------
# VIEW REPORT
# -----------------------------------------

@app.route("/reports/<int:report_id>")
def report_detail(report_id):

    db = get_db()

    report = db.execute("""
        SELECT reports.*, users.name
        FROM reports
        JOIN users ON reports.user_id = users.id
        WHERE reports.id = ? AND reports.is_hidden = 0
    """, (report_id,)).fetchone()

    if not report:
        abort(404)

    comments = db.execute("""
        SELECT comments.*, users.name
        FROM comments
        JOIN users ON comments.user_id = users.id
        WHERE comments.report_id = ?
        ORDER BY comments.id ASC
    """, (report_id,)).fetchall()

    # Fetch AI analysis if available.
    ai_analysis = db.execute("""
        SELECT *
        FROM ai_analyses
        WHERE report_id = ?
    """, (report_id,)).fetchone()

    return render_template(
        "report_detail.html",
        report=report,
        comments=comments,
        ai_analysis=ai_analysis
    )


# -----------------------------------------
# REPORT DISCUSSION
# -----------------------------------------

@app.route(
    "/reports/<int:report_id>/comment",
    methods=["POST"]
)
@login_required
def add_comment(report_id):

    csrf_protect()

    message = request.form.get("message", "").strip()

    if not message or len(message) > 1000:

        flash(
            "Enter a valid comment (maximum 1000 characters).",
            "danger"
        )

        return redirect(
            url_for("report_detail", report_id=report_id)
        )

    db = get_db()

    report = db.execute("""
        SELECT user_id
        FROM reports
        WHERE id = ? AND is_hidden = 0
    """, (report_id,)).fetchone()

    if not report:
        abort(404)

    db.execute("""
        INSERT INTO comments
        (report_id, user_id, message, created_at)
        VALUES (?, ?, ?, ?)
    """, (
        report_id,
        session["user_id"],
        message,
        datetime.now().isoformat()
    ))

    db.commit()

    if report["user_id"] != session["user_id"]:

        create_notification(
            report["user_id"],
            "Someone commented on your report.",
            url_for("report_detail", report_id=report_id)
        )

    flash("Comment added.", "success")

    return redirect(
        url_for("report_detail", report_id=report_id)
    )


# -----------------------------------------
# VOLUNTEER SUPPORT
# -----------------------------------------

@app.route(
    "/reports/<int:report_id>/volunteer",
    methods=["POST"]
)
@login_required
def volunteer(report_id):

    csrf_protect()

    db = get_db()

    report = db.execute("""
        SELECT user_id
        FROM reports
        WHERE id = ? AND is_hidden = 0
    """, (report_id,)).fetchone()

    if not report:
        abort(404)

    message = request.form.get("message", "").strip()

    try:

        db.execute("""
            INSERT INTO volunteer_offers
            (report_id, user_id, message, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            report_id,
            session["user_id"],
            message[:500],
            datetime.now().isoformat()
        ))

        db.commit()

        if report["user_id"] != session["user_id"]:

            create_notification(
                report["user_id"],
                "Someone has offered to volunteer for your report.",
                url_for("report_detail", report_id=report_id)
            )

        flash(
            "Your volunteer offer has been submitted.",
            "success"
        )

    except sqlite3.IntegrityError:

        flash(
            "You have already offered help for this report.",
            "warning"
        )

    return redirect(
        url_for("report_detail", report_id=report_id)
    )


# -----------------------------------------
# NOTIFICATIONS
# -----------------------------------------

@app.route("/notifications")
@login_required
def notifications():

    db = get_db()

    items = db.execute("""
        SELECT *
        FROM notifications
        WHERE user_id = ?
        ORDER BY id DESC
    """, (session["user_id"],)).fetchall()

    return render_template(
        "notifications.html",
        notifications=items
    )


@app.route(
    "/notifications/read",
    methods=["POST"]
)
@login_required
def mark_notifications_read():

    csrf_protect()

    db = get_db()

    db.execute("""
        UPDATE notifications
        SET is_read = 1
        WHERE user_id = ?
    """, (session["user_id"],))

    db.commit()

    flash(
        "Notifications marked as read.",
        "success"
    )

    return redirect(url_for("notifications"))


# -----------------------------------------
# LIVE NOTIFICATION API
# -----------------------------------------

@app.route("/api/notifications")
@login_required
def notification_api():

    db = get_db()

    items = db.execute("""
        SELECT id, message, link, is_read, created_at
        FROM notifications
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 10
    """, (session["user_id"],)).fetchall()

    return {
        "notifications": [
            {
                "id": item["id"],
                "message": item["message"],
                "link": item["link"],
                "is_read": bool(item["is_read"]),
                "created_at": item["created_at"]
            }
            for item in items
        ],
        "unread_count": get_db().execute(
            "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0",
            (session["user_id"],)
        ).fetchone()[0]
    }
# -----------------------------------------
# ADMIN DASHBOARD
# -----------------------------------------

@app.route("/admin")
@role_required("admin", "moderator")
def admin():

    db = get_db()

    reports = db.execute("""
        SELECT reports.*, users.name
        FROM reports
        JOIN users ON reports.user_id = users.id
        ORDER BY reports.id DESC
    """).fetchall()

    users = db.execute("""
        SELECT id, name, email, role, district, created_at
        FROM users
        ORDER BY id DESC
    """).fetchall()

    ai_analyses = db.execute("""
        SELECT
            ai_analyses.*,
            reports.title AS report_title
        FROM ai_analyses
        JOIN reports ON ai_analyses.report_id = reports.id
        ORDER BY ai_analyses.id DESC
    """).fetchall()

    stats = {
        "total_reports": db.execute(
            "SELECT COUNT(*) FROM reports"
        ).fetchone()[0],

        "pending_reports": db.execute(
            """
            SELECT COUNT(*) FROM reports
            WHERE status IN ('Submitted', 'Under Review', 'In Progress')
            """
        ).fetchone()[0],

        "resolved_reports": db.execute(
            "SELECT COUNT(*) FROM reports WHERE status = 'Resolved'"
        ).fetchone()[0],

        "total_users": db.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]
    }

    return render_template(
        "admin.html",
        reports=reports,
        users=users,
        ai_analyses=ai_analyses,
        stats=stats
    )


# -----------------------------------------
# ADMIN: UPDATE REPORT STATUS
# -----------------------------------------

@app.route(
    "/admin/report/<int:report_id>/status",
    methods=["POST"]
)
@role_required("admin", "moderator")
def update_report_status(report_id):

    csrf_protect()

    status = request.form.get("status")

    allowed_statuses = {
        "Submitted",
        "Under Review",
        "In Progress",
        "Resolved",
        "Rejected"
    }

    if status not in allowed_statuses:
        abort(400)

    db = get_db()

    report = db.execute(
        "SELECT user_id FROM reports WHERE id = ?",
        (report_id,)
    ).fetchone()

    if not report:
        abort(404)

    db.execute(
        "UPDATE reports SET status = ? WHERE id = ?",
        (status, report_id)
    )

    db.commit()

    create_notification(
        report["user_id"],
        "Your report status changed to: " + status,
        url_for("report_detail", report_id=report_id)
    )

    flash("Report status updated.", "success")

    return redirect(url_for("admin"))


# -----------------------------------------
# ADMIN: HIDE / UNHIDE REPORT
# -----------------------------------------

@app.route(
    "/admin/report/<int:report_id>/visibility",
    methods=["POST"]
)
@role_required("admin", "moderator")
def toggle_visibility(report_id):

    csrf_protect()

    db = get_db()

    report = db.execute(
        "SELECT is_hidden FROM reports WHERE id = ?",
        (report_id,)
    ).fetchone()

    if not report:
        abort(404)

    new_value = 0 if report["is_hidden"] else 1

    db.execute(
        "UPDATE reports SET is_hidden = ? WHERE id = ?",
        (new_value, report_id)
    )

    db.commit()

    flash("Report visibility updated.", "success")

    return redirect(url_for("admin"))


# -----------------------------------------
# AI ANALYSIS: SAVE RESULT
# -----------------------------------------

@app.route(
    "/admin/report/<int:report_id>/ai-analysis",
    methods=["POST"]
)
@role_required("admin", "moderator")
def save_ai_analysis(report_id):

    csrf_protect()

    db = get_db()

    report = db.execute(
        "SELECT id FROM reports WHERE id = ?",
        (report_id,)
    ).fetchone()

    if not report:
        abort(404)

    detected_category = request.form.get(
        "detected_category", ""
    ).strip()

    detected_priority = request.form.get(
        "detected_priority", ""
    ).strip()

    ai_summary = request.form.get(
        "ai_summary", ""
    ).strip()

    recommended_action = request.form.get(
        "recommended_action", ""
    ).strip()

    model_name = request.form.get(
        "model_name", "LM Studio local model"
    ).strip()

    confidence_text = request.form.get(
        "confidence", ""
    ).strip()

    if not detected_category or not detected_priority:

        flash(
            "AI category and priority are required.",
            "danger"
        )

        return redirect(url_for("admin"))

    try:
        confidence = float(confidence_text) if confidence_text else None

        if confidence is not None and not 0 <= confidence <= 1:
            raise ValueError

    except ValueError:

        flash(
            "Confidence must be a number between 0 and 1.",
            "danger"
        )

        return redirect(url_for("admin"))

    now = datetime.now().isoformat()

    db.execute("""
        INSERT INTO ai_analyses (
            report_id,
            detected_category,
            detected_priority,
            confidence,
            ai_summary,
            recommended_action,
            model_name,
            verification_status,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', ?)

        ON CONFLICT(report_id) DO UPDATE SET
            detected_category = excluded.detected_category,
            detected_priority = excluded.detected_priority,
            confidence = excluded.confidence,
            ai_summary = excluded.ai_summary,
            recommended_action = excluded.recommended_action,
            model_name = excluded.model_name,
            verification_status = 'Pending',
            verified_by = NULL,
            verified_at = NULL,
            created_at = excluded.created_at
    """, (
        report_id,
        detected_category,
        detected_priority,
        confidence,
        ai_summary,
        recommended_action,
        model_name,
        now
    ))

    db.execute("""
        INSERT INTO ai_audit_logs (
            report_id,
            action,
            performed_by,
            details,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        report_id,
        "AI_ANALYSIS_SAVED",
        session["user_id"],
        "AI analysis saved. Awaiting human verification.",
        now
    ))

    db.commit()

    flash(
        "AI analysis saved for human verification.",
        "success"
    )

    return redirect(url_for("admin"))


# -----------------------------------------
# AI ANALYSIS: HUMAN VERIFICATION
# -----------------------------------------

@app.route(
    "/admin/report/<int:report_id>/ai-verify",
    methods=["POST"]
)
@role_required("admin", "moderator")
def verify_ai_analysis(report_id):

    csrf_protect()

    db = get_db()

    analysis = db.execute("""
        SELECT id
        FROM ai_analyses
        WHERE report_id = ?
    """, (report_id,)).fetchone()

    if not analysis:
        abort(404)

    verification_status = request.form.get(
        "verification_status", ""
    ).strip()

    allowed_values = {
        "Verified",
        "Rejected",
        "Needs Review"
    }

    if verification_status not in allowed_values:
        abort(400)

    now = datetime.now().isoformat()

    db.execute("""
        UPDATE ai_analyses
        SET
            verification_status = ?,
            verified_by = ?,
            verified_at = ?
        WHERE report_id = ?
    """, (
        verification_status,
        session["user_id"],
        now,
        report_id
    ))

    db.execute("""
        INSERT INTO ai_audit_logs (
            report_id,
            action,
            performed_by,
            details,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        report_id,
        "AI_ANALYSIS_" + verification_status.upper().replace(" ", "_"),
        session["user_id"],
        "Human reviewer updated AI verification status.",
        now
    ))

    db.commit()

    flash(
        "AI analysis verification status updated.",
        "success"
    )

    return redirect(url_for("admin"))


# -----------------------------------------
# USER PROFILE
# -----------------------------------------

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    db = get_db()
    user_id = session["user_id"]

    if request.method == "POST":
        csrf_protect()
        name = request.form.get("name", "").strip()
        district = request.form.get("district", "").strip()

        if not name or len(name) > 100 or len(district) > 100:
            flash("Enter a valid name and district.", "danger")
            return redirect(url_for("profile"))

        db.execute(
            "UPDATE users SET name = ?, district = ? WHERE id = ?",
            (name, district, user_id)
        )
        db.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("profile"))

    user = db.execute("""
        SELECT id, name, email, role, district, created_at
        FROM users WHERE id = ?
    """, (user_id,)).fetchone()

    report_count = db.execute(
        "SELECT COUNT(*) FROM reports WHERE user_id = ?", (user_id,)
    ).fetchone()[0]

    return render_template(
        "profile.html", user=user, report_count=report_count
    )


# -----------------------------------------
# ABOUT PAGE
# -----------------------------------------

@app.route("/about")
def about():
    return render_template("about.html")


# -----------------------------------------
# ERROR HANDLERS
# -----------------------------------------

@app.errorhandler(403)
def forbidden(error):

    return render_template(
        "error.html",
        code=403,
        message="You do not have permission to access this page."
    ), 403


@app.errorhandler(404)
def not_found(error):

    return render_template(
        "error.html",
        code=404,
        message="The page or report you are looking for was not found."
    ), 404


@app.errorhandler(413)
def file_too_large(error):

    return (
        "Image is too large. Maximum upload size is 3 MB.",
        413
    )


# -----------------------------------------
# SECURE ADMIN ACCOUNT CREATION
# -----------------------------------------

@app.cli.command("create-admin")
def create_admin():

    """Create an administrator account securely."""

    name = click.prompt("Admin name").strip()
    email = click.prompt("Admin email").strip().lower()

    password = click.prompt(
        "Admin password",
        hide_input=True,
        confirmation_prompt=True
    )

    if not name or not email:
        raise click.ClickException(
            "Name and email are required."
        )

    if len(password) < 12:
        raise click.ClickException(
            "Admin password must contain at least 12 characters."
        )

    with app.app_context():

        db = get_db()

        try:

            db.execute("""
                INSERT INTO users (
                    name,
                    email,
                    password,
                    role,
                    district,
                    created_at
                )
                VALUES (?, ?, ?, 'admin', ?, ?)
            """, (
                name,
                email,
                generate_password_hash(password),
                "Tamil Nadu",
                datetime.now().isoformat()
            ))

            db.commit()

        except sqlite3.IntegrityError:

            raise click.ClickException(
                "This email is already registered."
            )

    click.echo("JANASETU administrator account created.")


# -----------------------------------------
# APPLICATION START
# -----------------------------------------

with app.app_context():
    init_db()


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=os.environ.get("FLASK_DEBUG") == "1"
    )
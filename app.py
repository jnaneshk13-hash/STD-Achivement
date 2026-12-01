"""Student Achievement Vault - Flask application (Phase 1)."""
from datetime import date, datetime
from pathlib import Path

import pymysql
from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   send_from_directory, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from utils.db import close_db, execute, query_all, query_one, transaction
from utils.security import (csrf_token, home_for, is_safe_next, login_required,
                            login_user, logout_user, verify_csrf)
from utils.uploads import UploadError, delete_stored_file, save_certificate
from utils.validators import (EMAIL_RE, check_password, clean,
                              validate_achievement, validate_profile,
                              validate_registration)

app = Flask(__name__)
app.config.from_object(Config)
app.teardown_appcontext(close_db)

LEVELS = app.config["LEVELS"]
DEPARTMENTS = app.config["DEPARTMENTS"]
SUBCATEGORIES = app.config["SUBCATEGORIES"]
STATUSES = ["Pending", "Approved", "Rejected"]
SORTS = {
    "newest": "achievement_date DESC, achievement_id DESC",
    "oldest": "achievement_date ASC, achievement_id ASC",
    "title": "title ASC",
}


# ===================================================================
#  Request hooks, template helpers, error handling
# ===================================================================
@app.before_request
def _protect():
    verify_csrf()


@app.after_request
def _security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "SAMEORIGIN"
    resp.headers["Referrer-Policy"] = "same-origin"
    if request.endpoint not in ("certificate_view", "certificate_download"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.context_processor
def _inject():
    return {"csrf_token": csrf_token, "current_user": g.get("user"),
            "LEVELS": LEVELS, "DEPARTMENTS": DEPARTMENTS, "SUBCATEGORIES": SUBCATEGORIES,
            "this_year": date.today().year, "today_iso": date.today().isoformat()}


@app.template_filter("fmt_date")
def fmt_date(value):
    return value.strftime("%d %b %Y") if value else "-"


@app.template_filter("fmt_datetime")
def fmt_datetime(value):
    return value.strftime("%d %b %Y, %H:%M") if value else "-"


@app.template_filter("filesize")
def filesize(value):
    value = float(value or 0)
    if value >= 1024 * 1024:
        return f"{value / (1024 * 1024):.1f} MB"
    return f"{max(value / 1024, 0.1):.0f} KB"


@app.template_filter("initials")
def initials(name):
    parts = (name or "?").split()
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()


def render_error(code, title, message):
    return render_template("error.html", code=code, title=title, message=message), code


@app.errorhandler(400)
def _400(e):
    return render_error(400, "Request rejected", getattr(e, "description", "Bad request."))


@app.errorhandler(403)
def _403(_e):
    return render_error(403, "Access denied", "You do not have permission to view this page.")


@app.errorhandler(404)
def _404(_e):
    return render_error(404, "Not found", "The page or record you are looking for does not exist.")


@app.errorhandler(413)
def _413(_e):
    flash("That file is too large. Certificates can be up to 5 MB.", "error")
    return redirect(request.path)


@app.errorhandler(pymysql.MySQLError)
def _db_error(e):
    app.logger.exception("Database error: %s", e)
    return render_error(500, "Database unavailable",
                        "The database could not complete the request. Check that MySQL is running "
                        "and the credentials in config.py / .env are correct.")


@app.errorhandler(500)
def _500(_e):
    return render_error(500, "Something went wrong", "An unexpected error occurred. Please try again.")


def active_categories():
    return query_all("SELECT category_id, name FROM categories WHERE is_active = 1 ORDER BY name")


def apply_filters(args, where, params):
    """Add search / category / subcategory / year / status filters (all parameterised)."""
    q = clean(args.get("q"), 100)
    if q:
        where.append("(title LIKE %s OR COALESCE(subcategory, '') LIKE %s OR organization LIKE %s)")
        params.extend([f"%{q}%", f"%{q}%", f"%{q}%"])
    cat = args.get("category", type=int)
    if cat:
        where.append("category_id = %s")
        params.append(cat)
    sub = clean(args.get("subcategory"), 80)
    if sub:
        where.append("subcategory = %s")
        params.append(sub)
    year = args.get("year", type=int)
    if year:
        where.append("achievement_year = %s")
        params.append(year)
    status = args.get("status")
    if status in STATUSES:
        where.append("status = %s")
        params.append(status)
    return {"q": q, "category": cat or "", "subcategory": sub, "year": year or "",
            "status": status or "",
            "sort": args.get("sort") if args.get("sort") in SORTS else "newest"}


def available_subcategories(cat_id=None, student_id=None):
    """Return sorted distinct subcategories for filter dropdowns."""
    if cat_id:
        row = query_one("SELECT name FROM categories WHERE category_id = %s", (cat_id,))
        if row and row["name"] in SUBCATEGORIES:
            base = list(SUBCATEGORIES[row["name"]])
            extra_sql = "SELECT DISTINCT subcategory FROM achievements WHERE category_id = %s AND subcategory IS NOT NULL"
            extra_params = [cat_id]
            if student_id:
                extra_sql += " AND student_id = %s"
                extra_params.append(student_id)
            for r in query_all(extra_sql, extra_params):
                if r["subcategory"] and r["subcategory"] not in base:
                    base.append(r["subcategory"])
            return base
    sql = "SELECT DISTINCT subcategory FROM achievements WHERE subcategory IS NOT NULL AND subcategory <> ''"
    params = []
    if student_id:
        sql += " AND student_id = %s"
        params.append(student_id)
    sql += " ORDER BY subcategory"
    existing = [r["subcategory"] for r in query_all(sql, params)]
    all_known = sorted({s for subs in SUBCATEGORIES.values() for s in subs} | set(existing))
    return all_known


# ===================================================================
#  Public pages + authentication
# ===================================================================
@app.route("/")
def index():
    stats = query_one(
        "SELECT (SELECT COUNT(*) FROM students) AS students, "
        "(SELECT COUNT(*) FROM achievements) AS achievements, "
        "(SELECT COUNT(*) FROM achievements WHERE status = 'Approved') AS approved, "
        "(SELECT COUNT(*) FROM certificates) AS certificates"
    )
    return render_template("index.html", stats=stats)


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("role"):
        return redirect(url_for(home_for(session["role"])))
    values, errors = {}, {}
    if request.method == "POST":
        values, password, errors = validate_registration(request.form, DEPARTMENTS)
        if not errors:
            try:
                sid, _ = execute(
                    "INSERT INTO students (usn, full_name, email, password_hash, department, year_of_study) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (values["usn"], values["full_name"], values["email"],
                     generate_password_hash(password), values["department"], int(values["year_of_study"])),
                )
                login_user("student", sid, values["full_name"])
                flash("Welcome to your vault! Start by adding your first achievement.", "success")
                return redirect(url_for("student_dashboard"))
            except pymysql.err.IntegrityError as exc:
                msg = str(exc).lower()
                if "usn" in msg:
                    errors["usn"] = "This USN is already registered."
                else:
                    errors["email"] = "This email is already registered."
    return render_template("register.html", values=values, errors=errors)


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("role"):
        return redirect(url_for(home_for(session["role"])))
    role = request.form.get("role", request.args.get("role", "student"))
    if role not in ("student", "faculty", "admin"):
        role = "student"
    error, email = None, ""
    if request.method == "POST":
        email = clean(request.form.get("email"), 120).lower()
        password = request.form.get("password") or ""
        sql = {
            "student": "SELECT student_id AS id, full_name, password_hash, is_active FROM students WHERE email = %s",
            "faculty": "SELECT faculty_id AS id, full_name, password_hash, is_active FROM faculty WHERE email = %s",
            "admin": "SELECT admin_id AS id, full_name, password_hash, 1 AS is_active FROM admins WHERE email = %s",
        }[role]
        user = query_one(sql, (email,)) if EMAIL_RE.match(email) else None
        if user and check_password_hash(user["password_hash"], password):
            if not user["is_active"]:
                error = "This account has been deactivated. Contact the administrator."
            else:
                login_user(role, user["id"], user["full_name"])
                nxt = request.args.get("next")
                if is_safe_next(nxt):
                    return redirect(nxt)
                return redirect(url_for(home_for(role)))
        else:
            error = "Incorrect email or password."
    return render_template("login.html", role=role, error=error, email=email)


@app.route("/logout", methods=["POST"])
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("index"))


# ===================================================================
#  STUDENT
# ===================================================================
@app.route("/dashboard")
@login_required("student")
def student_dashboard():
    sid = g.user["id"]
    stats = query_one(
        "SELECT COUNT(*) AS total, "
        "COUNT(CASE WHEN status = 'Approved' THEN 1 END) AS approved, "
        "COUNT(CASE WHEN status = 'Pending' THEN 1 END) AS pending, "
        "COUNT(CASE WHEN status = 'Rejected' THEN 1 END) AS rejected "
        "FROM achievements WHERE student_id = %s", (sid,))
    categories = query_all(
        "SELECT c.name, COUNT(a.achievement_id) AS total "
        "FROM achievements a INNER JOIN categories c ON c.category_id = a.category_id "
        "WHERE a.student_id = %s GROUP BY c.category_id, c.name ORDER BY total DESC, c.name", (sid,))
    recent = query_all(
        "SELECT achievement_id, title, category_name, subcategory, status, achievement_date, created_at, "
        "verified_at, verified_by, remarks FROM vw_achievement_details "
        "WHERE student_id = %s ORDER BY COALESCE(verified_at, created_at) DESC LIMIT 6", (sid,))
    return render_template("student_dashboard.html", stats=stats, categories=categories, recent=recent)


@app.route("/achievements")
@login_required("student")
def achievements():
    where, params = ["student_id = %s"], [g.user["id"]]
    filters = apply_filters(request.args, where, params)
    rows = query_all(
        "SELECT * FROM vw_achievement_details WHERE " + " AND ".join(where) +
        " ORDER BY " + SORTS[filters["sort"]], params)
    years = query_all("SELECT DISTINCT YEAR(achievement_date) AS y FROM achievements "
                      "WHERE student_id = %s ORDER BY y DESC", (g.user["id"],))
    return render_template("achievements.html", rows=rows, filters=filters,
                           categories=query_all("SELECT category_id, name FROM categories ORDER BY name"),
                           subcategories=available_subcategories(filters["category"] or None, g.user["id"]),
                           years=[r["y"] for r in years], statuses=STATUSES)


def _save_new_achievement(sid, values, cert):
    with transaction() as cur:
        cur.execute(
            "INSERT INTO achievements (student_id, category_id, subcategory, title, description, "
            "organization, level, achievement_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (sid, int(values["category_id"]), values["subcategory"] or None, values["title"],
             values["description"] or None, values["organization"], values["level"], values["achievement_date"]))
        aid = cur.lastrowid
        cur.execute(
            "INSERT INTO certificates (achievement_id, original_filename, stored_filename, file_path, file_size, mime_type) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (aid, cert["original_filename"], cert["stored_filename"], cert["file_path"],
             cert["file_size"], cert["mime_type"]))
    return aid


@app.route("/achievements/add", methods=["GET", "POST"])
@login_required("student")
def add_achievement():
    categories = active_categories()
    cat_map = {c["category_id"]: c["name"] for c in categories}
    values, errors = {}, {}
    if request.method == "POST":
        values, errors = validate_achievement(request.form, cat_map, SUBCATEGORIES, LEVELS)
        cert = None
        try:
            cert = save_certificate(request.files.get("certificate"))
        except UploadError as exc:
            errors["certificate"] = str(exc)
        if not errors:
            try:
                _save_new_achievement(g.user["id"], values, cert)
                flash("Achievement submitted for faculty verification.", "success")
                return redirect(url_for("achievements"))
            except Exception:
                delete_stored_file(cert["stored_filename"])
                raise
        elif cert:  # form invalid but file was stored -> clean it up
            delete_stored_file(cert["stored_filename"])
    return render_template("add_achievement.html", categories=categories, values=values,
                           errors=errors, editing=None)


def _own_pending_or_abort(aid):
    row = query_one("SELECT a.*, c.certificate_id, c.stored_filename, c.original_filename, c.file_size "
                    "FROM achievements a LEFT JOIN certificates c ON c.achievement_id = a.achievement_id "
                    "WHERE a.achievement_id = %s AND a.student_id = %s", (aid, g.user["id"]))
    if not row:
        abort(404)  # also hides other students' records
    return row


@app.route("/achievements/<int:aid>/edit", methods=["GET", "POST"])
@login_required("student")
def edit_achievement(aid):
    row = _own_pending_or_abort(aid)
    if row["status"] != "Pending":
        flash("Verified achievements are locked and can no longer be edited.", "error")
        return redirect(url_for("achievements"))
    categories = active_categories()
    categories = categories if row["category_id"] in {c["category_id"] for c in categories} else \
        categories + query_all("SELECT category_id, name FROM categories WHERE category_id = %s", (row["category_id"],))
    cat_map = {c["category_id"]: c["name"] for c in categories}
    values = {**row, "category_id": str(row["category_id"]),
              "subcategory": row.get("subcategory") or "",
              "achievement_date": row["achievement_date"].strftime("%Y-%m-%d"),
              "description": row["description"] or ""}
    errors = {}
    if request.method == "POST":
        values, errors = validate_achievement(
            request.form, cat_map, SUBCATEGORIES, LEVELS,
            existing_cat_id=str(row["category_id"]), existing_sub=row.get("subcategory"),
        )
        new_cert = None
        upload = request.files.get("certificate")
        if upload and upload.filename:
            try:
                new_cert = save_certificate(upload)
            except UploadError as exc:
                errors["certificate"] = str(exc)
        if not errors:
            try:
                with transaction() as cur:
                    cur.execute(
                        "UPDATE achievements SET category_id=%s, subcategory=%s, title=%s, description=%s, "
                        "organization=%s, level=%s, achievement_date=%s "
                        "WHERE achievement_id=%s AND student_id=%s AND status='Pending'",
                        (int(values["category_id"]), values["subcategory"] or None, values["title"],
                         values["description"] or None, values["organization"], values["level"],
                         values["achievement_date"], aid, g.user["id"]))
                    if new_cert:
                        if row["certificate_id"]:
                            cur.execute(
                                "UPDATE certificates SET original_filename=%s, stored_filename=%s, file_path=%s, "
                                "file_size=%s, mime_type=%s, uploaded_at=NOW() WHERE achievement_id=%s",
                                (new_cert["original_filename"], new_cert["stored_filename"], new_cert["file_path"],
                                 new_cert["file_size"], new_cert["mime_type"], aid))
                        else:
                            cur.execute(
                                "INSERT INTO certificates (achievement_id, original_filename, stored_filename, "
                                "file_path, file_size, mime_type) VALUES (%s,%s,%s,%s,%s,%s)",
                                (aid, new_cert["original_filename"], new_cert["stored_filename"],
                                 new_cert["file_path"], new_cert["file_size"], new_cert["mime_type"]))
                if new_cert and row["stored_filename"]:
                    delete_stored_file(row["stored_filename"])
                flash("Achievement updated.", "success")
                return redirect(url_for("achievements"))
            except Exception:
                if new_cert:
                    delete_stored_file(new_cert["stored_filename"])
                raise
        elif new_cert:
            delete_stored_file(new_cert["stored_filename"])
    return render_template("add_achievement.html", categories=categories, values=values,
                           errors=errors, editing=row)


@app.route("/achievements/<int:aid>/delete", methods=["POST"])
@login_required("student")
def delete_achievement(aid):
    row = _own_pending_or_abort(aid)
    if row["status"] != "Pending":
        flash("Verified achievements are locked and cannot be deleted.", "error")
        return redirect(url_for("achievements"))
    try:
        execute("DELETE FROM achievements WHERE achievement_id = %s AND student_id = %s", (aid, g.user["id"]))
    except pymysql.err.OperationalError:       # raised by trigger trg_lock_verified_achievement
        flash("Verified achievements are locked and cannot be deleted.", "error")
        return redirect(url_for("achievements"))
    delete_stored_file(row["stored_filename"])
    flash("Achievement deleted.", "success")
    return redirect(url_for("achievements"))


@app.route("/vault")
@login_required("student")
def certificate_vault():
    where, params = ["student_id = %s", "certificate_id IS NOT NULL"], [g.user["id"]]
    filters = apply_filters(request.args, where, params)
    rows = query_all("SELECT * FROM vw_achievement_details WHERE " + " AND ".join(where) +
                     " ORDER BY " + SORTS[filters["sort"]], params)
    summary = query_one(
        "SELECT COUNT(*) AS files, COALESCE(SUM(c.file_size), 0) AS bytes "
        "FROM certificates c INNER JOIN achievements a ON a.achievement_id = c.achievement_id "
        "WHERE a.student_id = %s", (g.user["id"],))
    return render_template("certificate_vault.html", rows=rows, filters=filters, summary=summary,
                           categories=query_all("SELECT category_id, name FROM categories ORDER BY name"),
                           subcategories=available_subcategories(filters["category"] or None, g.user["id"]),
                           statuses=STATUSES)


@app.route("/profile", methods=["GET", "POST"])
@login_required("student")
def profile():
    student = query_one("SELECT * FROM students WHERE student_id = %s", (g.user["id"],))
    values, errors = dict(student), {}
    if request.method == "POST":
        action = request.form.get("action")
        if action == "password":
            current = request.form.get("current_password") or ""
            new = request.form.get("new_password") or ""
            if not check_password_hash(student["password_hash"], current):
                errors["current_password"] = "Current password is incorrect."
            elif check_password(new):
                errors["new_password"] = check_password(new)
            elif new != request.form.get("confirm_password"):
                errors["confirm_password"] = "Passwords do not match."
            else:
                execute("UPDATE students SET password_hash = %s WHERE student_id = %s",
                        (generate_password_hash(new), g.user["id"]))
                flash("Password changed successfully.", "success")
                return redirect(url_for("profile"))
        else:
            values, errors = validate_profile(request.form, DEPARTMENTS)
            if not errors:
                execute("UPDATE students SET full_name=%s, department=%s, year_of_study=%s, phone=%s, bio=%s "
                        "WHERE student_id=%s",
                        (values["full_name"], values["department"], int(values["year_of_study"]),
                         values["phone"] or None, values["bio"] or None, g.user["id"]))
                session["name"] = values["full_name"]
                flash("Profile updated.", "success")
                return redirect(url_for("profile"))
            values = {**student, **values}
    stats = query_one("SELECT COUNT(*) AS total, COUNT(CASE WHEN status='Approved' THEN 1 END) AS approved "
                      "FROM achievements WHERE student_id = %s", (g.user["id"],))
    return render_template("profile.html", student=student, values=values, errors=errors, stats=stats)


# ===================================================================
#  CERTIFICATE FILES (authorised access only)
# ===================================================================
def _authorised_certificate(cid):
    row = query_one(
        "SELECT c.*, a.student_id FROM certificates c "
        "INNER JOIN achievements a ON a.achievement_id = c.achievement_id WHERE c.certificate_id = %s", (cid,))
    if not row:
        abort(404)
    role = session.get("role")
    if role == "student" and row["student_id"] != g.user["id"]:
        abort(404)                      # never reveal other students' files
    return row


def _send_certificate(cid, as_attachment):
    row = _authorised_certificate(cid)
    folder = Path(app.config["UPLOAD_FOLDER"])
    name = Path(row["stored_filename"]).name
    if not (folder / name).exists():
        abort(404)
    return send_from_directory(folder, name, mimetype=row["mime_type"], as_attachment=as_attachment,
                               download_name=row["original_filename"], max_age=0)


@app.route("/certificate/<int:cid>/view")
@login_required("student", "faculty", "admin")
def certificate_view(cid):
    return _send_certificate(cid, False)


@app.route("/certificate/<int:cid>/download")
@login_required("student", "faculty", "admin")
def certificate_download(cid):
    return _send_certificate(cid, True)


# ===================================================================
#  FACULTY
# ===================================================================
@app.route("/faculty")
@login_required("faculty")
def faculty_dashboard():
    fid = g.user["id"]
    stats = query_one(
        "SELECT (SELECT COUNT(*) FROM achievements WHERE status='Pending') AS pending, "
        "(SELECT COUNT(*) FROM verifications WHERE faculty_id=%s AND decision='Approved') AS approved, "
        "(SELECT COUNT(*) FROM verifications WHERE faculty_id=%s AND decision='Rejected') AS rejected, "
        "(SELECT COUNT(*) FROM achievements) AS total", (fid, fid))
    args = request.args.copy()
    if "status" not in args:
        args["status"] = "Pending"          # queue defaults to pending items
    if args.get("status") == "All":
        args.pop("status")
    where, params = ["1 = 1"], []
    filters = apply_filters(args, where, params)
    if request.args.get("status") == "All":
        filters["status"] = "All"
    rows = query_all("SELECT * FROM vw_achievement_details WHERE " + " AND ".join(where) +
                     " ORDER BY (status = 'Pending') DESC, created_at ASC LIMIT 300", params)
    years = query_all("SELECT DISTINCT YEAR(achievement_date) AS y FROM achievements ORDER BY y DESC")
    return render_template("faculty_dashboard.html", rows=rows, filters=filters, stats=stats,
                           categories=query_all("SELECT category_id, name FROM categories ORDER BY name"),
                           subcategories=available_subcategories(filters["category"] or None),
                           years=[r["y"] for r in years], statuses=STATUSES)


@app.route("/faculty/verify/<int:aid>")
@login_required("faculty")
def verification(aid):
    row = query_one("SELECT * FROM vw_achievement_details WHERE achievement_id = %s", (aid,))
    if not row:
        abort(404)
    history = query_all(
        "SELECT achievement_id, title, status, achievement_date FROM achievements "
        "WHERE student_id = %s AND achievement_id <> %s ORDER BY achievement_date DESC LIMIT 5",
        (row["student_id"], aid))
    return render_template("verification.html", a=row, history=history)


@app.route("/faculty/verify/<int:aid>/decide", methods=["POST"])
@login_required("faculty")
def decide(aid):
    decision = request.form.get("decision")
    remarks = clean(request.form.get("remarks"), 500)
    back = request.form.get("next")
    target = back if is_safe_next(back) else url_for("faculty_dashboard")
    row = query_one("SELECT achievement_id, status FROM achievements WHERE achievement_id = %s", (aid,))
    if not row:
        abort(404)
    if decision not in ("Approved", "Rejected"):
        flash("Invalid decision.", "error")
        return redirect(target)
    if decision == "Rejected" and len(remarks) < 5:
        flash("Please add remarks (at least 5 characters) explaining the rejection.", "error")
        return redirect(url_for("verification", aid=aid))
    if row["status"] != "Pending":
        flash("This achievement has already been verified.", "error")
        return redirect(target)
    try:
        # Only the INSERT is issued here: trigger trg_verification_sync_status
        # updates achievements.status inside MySQL.
        execute("INSERT INTO verifications (achievement_id, faculty_id, decision, remarks) VALUES (%s, %s, %s, %s)",
                (aid, g.user["id"], decision, remarks or None))
    except pymysql.err.IntegrityError:           # UNIQUE(achievement_id) -> double submit / race
        flash("This achievement has already been verified.", "error")
        return redirect(target)
    flash(f"Achievement {decision.lower()}.", "success")
    return redirect(target)


@app.route("/faculty/students")
@app.route("/faculty/students/<int:sid>")
@login_required("faculty")
def faculty_students(sid=None):
    q = clean(request.args.get("q"), 100)
    where, params = "1 = 1", []
    if q:
        where = "(full_name LIKE %s OR usn LIKE %s OR department LIKE %s)"
        params = [f"%{q}%"] * 3
    students = query_all("SELECT * FROM vw_student_summary WHERE " + where + " ORDER BY full_name LIMIT 200", params)
    selected, records = None, []
    if sid:
        selected = query_one("SELECT * FROM vw_student_summary WHERE student_id = %s", (sid,))
        if not selected:
            abort(404)
        records = query_all("SELECT * FROM vw_achievement_details WHERE student_id = %s "
                            "ORDER BY achievement_date DESC", (sid,))
    return render_template("faculty_students.html", students=students, selected=selected, records=records, q=q)


# ===================================================================
#  ADMIN
# ===================================================================
@app.route("/admin")
@login_required("admin")
def admin_dashboard():
    totals = query_one(
        "SELECT (SELECT COUNT(*) FROM students) AS students, (SELECT COUNT(*) FROM faculty) AS faculty, "
        "(SELECT COUNT(*) FROM achievements) AS achievements, "
        "(SELECT COUNT(*) FROM achievements WHERE status='Pending') AS pending, "
        "(SELECT COUNT(*) FROM achievements WHERE status='Approved') AS approved, "
        "(SELECT COUNT(*) FROM achievements WHERE status='Rejected') AS rejected, "
        "(SELECT COUNT(*) FROM certificates) AS certificates, "
        "(SELECT COALESCE(SUM(file_size), 0) FROM certificates) AS storage")
    cat_stats = query_all("SELECT * FROM vw_category_stats ORDER BY total DESC, name")
    levels = query_all("SELECT level, COUNT(*) AS total FROM achievements GROUP BY level ORDER BY total DESC")
    pending = query_all("SELECT achievement_id, title, student_name, usn, category_name, subcategory, level, created_at "
                        "FROM vw_achievement_details WHERE status = 'Pending' ORDER BY created_at ASC LIMIT 25")
    q = clean(request.args.get("q"), 100)
    where, params = "1 = 1", []
    if q:
        where, params = "(full_name LIKE %s OR usn LIKE %s OR email LIKE %s)", [f"%{q}%"] * 3
    students = query_all("SELECT * FROM vw_student_summary WHERE " + where + " ORDER BY full_name LIMIT 300", params)
    faculty = query_all(
        "SELECT f.faculty_id, f.full_name, f.email, f.department, f.designation, f.is_active, "
        "COUNT(v.verification_id) AS reviewed FROM faculty f "
        "LEFT JOIN verifications v ON v.faculty_id = f.faculty_id "
        "GROUP BY f.faculty_id, f.full_name, f.email, f.department, f.designation, f.is_active "
        "ORDER BY f.full_name")
    return render_template("admin_dashboard.html", totals=totals, cat_stats=cat_stats, levels=levels,
                           pending=pending, students=students, faculty=faculty, q=q, errors={}, values={})


def _admin_back(section):
    return redirect(url_for("admin_dashboard", _anchor=section))


@app.route("/admin/students/<int:sid>/toggle", methods=["POST"])
@login_required("admin")
def admin_toggle_student(sid):
    _, n = execute("UPDATE students SET is_active = 1 - is_active WHERE student_id = %s", (sid,))
    flash("Student status updated." if n else "Student not found.", "success" if n else "error")
    return _admin_back("students")


@app.route("/admin/students/<int:sid>/delete", methods=["POST"])
@login_required("admin")
def admin_delete_student(sid):
    files = query_all("SELECT c.stored_filename FROM certificates c "
                      "INNER JOIN achievements a ON a.achievement_id = c.achievement_id "
                      "WHERE a.student_id = %s", (sid,))
    _, n = execute("DELETE FROM students WHERE student_id = %s", (sid,))   # cascades to all records
    if n:
        for f in files:
            delete_stored_file(f["stored_filename"])
        flash("Student and all related records were removed.", "success")
    else:
        flash("Student not found.", "error")
    return _admin_back("students")


@app.route("/admin/faculty/add", methods=["POST"])
@login_required("admin")
def admin_add_faculty():
    name = clean(request.form.get("full_name"), 100)
    email = clean(request.form.get("email"), 120).lower()
    dept = clean(request.form.get("department"), 80)
    desig = clean(request.form.get("designation"), 80) or "Assistant Professor"
    password = request.form.get("password") or ""
    problem = None
    if len(name) < 3:
        problem = "Enter the faculty member's full name."
    elif not EMAIL_RE.match(email):
        problem = "Enter a valid email address."
    elif dept not in DEPARTMENTS:
        problem = "Choose a department."
    else:
        problem = check_password(password)
    if problem:
        flash(problem, "error")
        return _admin_back("faculty")
    try:
        execute("INSERT INTO faculty (full_name, email, password_hash, department, designation) "
                "VALUES (%s, %s, %s, %s, %s)", (name, email, generate_password_hash(password), dept, desig))
        flash(f"Faculty account created for {name}.", "success")
    except pymysql.err.IntegrityError:
        flash("A faculty account with that email already exists.", "error")
    return _admin_back("faculty")


@app.route("/admin/faculty/<int:fid>/toggle", methods=["POST"])
@login_required("admin")
def admin_toggle_faculty(fid):
    _, n = execute("UPDATE faculty SET is_active = 1 - is_active WHERE faculty_id = %s", (fid,))
    flash("Faculty status updated." if n else "Faculty member not found.", "success" if n else "error")
    return _admin_back("faculty")


@app.route("/admin/faculty/<int:fid>/delete", methods=["POST"])
@login_required("admin")
def admin_delete_faculty(fid):
    try:
        _, n = execute("DELETE FROM faculty WHERE faculty_id = %s", (fid,))
        flash("Faculty account deleted." if n else "Faculty member not found.", "success" if n else "error")
    except pymysql.err.IntegrityError:        # FK RESTRICT: they have verification history
        flash("This faculty member has verification history. Deactivate the account instead.", "error")
    return _admin_back("faculty")


@app.route("/admin/categories/add", methods=["POST"])
@login_required("admin")
def admin_add_category():
    name, desc = clean(request.form.get("name"), 60), clean(request.form.get("description"), 200)
    if len(name) < 2:
        flash("Category name must be at least 2 characters.", "error")
    else:
        try:
            execute("INSERT INTO categories (name, description) VALUES (%s, %s)", (name, desc or None))
            flash(f"Category '{name}' added.", "success")
        except pymysql.err.IntegrityError:
            flash("That category already exists.", "error")
    return _admin_back("categories")


@app.route("/admin/categories/<int:cid>/update", methods=["POST"])
@login_required("admin")
def admin_update_category(cid):
    name, desc = clean(request.form.get("name"), 60), clean(request.form.get("description"), 200)
    if len(name) < 2:
        flash("Category name must be at least 2 characters.", "error")
    else:
        try:
            execute("UPDATE categories SET name = %s, description = %s WHERE category_id = %s",
                    (name, desc or None, cid))
            flash("Category updated.", "success")
        except pymysql.err.IntegrityError:
            flash("Another category already uses that name.", "error")
    return _admin_back("categories")


@app.route("/admin/categories/<int:cid>/toggle", methods=["POST"])
@login_required("admin")
def admin_toggle_category(cid):
    execute("UPDATE categories SET is_active = 1 - is_active WHERE category_id = %s", (cid,))
    flash("Category visibility updated.", "success")
    return _admin_back("categories")


@app.route("/admin/categories/<int:cid>/delete", methods=["POST"])
@login_required("admin")
def admin_delete_category(cid):
    try:
        _, n = execute("DELETE FROM categories WHERE category_id = %s", (cid,))
        flash("Category deleted." if n else "Category not found.", "success" if n else "error")
    except pymysql.err.IntegrityError:        # FK RESTRICT: achievements use it
        flash("This category is used by existing achievements. Hide it instead of deleting.", "error")
    return _admin_back("categories")


if __name__ == "__main__":
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    app.run(debug=True)

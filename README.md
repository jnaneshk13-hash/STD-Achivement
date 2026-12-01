# Student Achievement Vault

A premium DBMS mini project: students log achievements and upload certificates, faculty verify them, admins manage the archive.
**Stack:** Flask · MySQL (PyMySQL) · HTML/CSS/vanilla JS · local file storage.

## 1. Setup

```bash
# 1. Python environment (Python 3.10+)
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 2. MySQL database (MySQL 8.0.16+ recommended so CHECK constraints are enforced)
mysql -u root -p < schema.sql

# If upgrading an existing database without losing data:
python migrate.py

# 3. Configuration
cp .env.example .env              # then set DB_PASSWORD and SECRET_KEY

# 4. First accounts (add --demo for Jnanesh K's real certificates + demo accounts)
python seed.py --demo

# 5. Run
python app.py                     # open http://127.0.0.1:5000
```

Icons and fonts load from CDNs (unpkg / Google Fonts), so the first load needs internet.

## 2. Accounts created by `seed.py`

| Role    | Email                  | Password     |
|---------|------------------------|--------------|
| Admin   | admin@vault.edu        | Admin@123    |
| Faculty | faculty@vault.edu      | Faculty@123  |
| Student | student@vault.edu      | Student@123  (demo account with `--demo`) |
| Student | jnaneshk13@gmail.com   | Student@123  (Jnanesh K demo account with `--demo`) |

Students self-register at `/register`. Faculty accounts are created by the admin (Control Center → Faculty). **Change the seeded passwords before any real use.**

## 3. Database design

`students`, `faculty`, `admins`, `categories`, `achievements`, `certificates`, `verifications`.

- students 1—N achievements; categories 1—N achievements (RESTRICT)
- achievements 1—0..1 certificates (UNIQUE FK, file path only, never binary)
- achievements 1—0..1 verifications (UNIQUE FK = a record can be verified once); faculty 1—N verifications
- **Views:** `vw_achievement_details` (INNER + LEFT JOINs), `vw_student_summary` (LEFT JOIN + GROUP BY), `vw_category_stats`
- **Triggers:** `trg_verification_sync_status` (AFTER INSERT on verifications updates achievement status), `trg_lock_verified_achievement` (BEFORE DELETE blocks deleting verified records)
- Also demonstrated: INSERT/UPDATE/DELETE/SELECT, GROUP BY, ORDER BY, COUNT/SUM aggregates, FK cascades, UNIQUE/CHECK/ENUM constraints, indexes, transactions.

## 4. Project structure

```
app.py  config.py  seed.py  schema.sql  requirements.txt
templates/   base, index, login, register, student_dashboard, add_achievement,
             achievements, certificate_vault, profile, faculty_dashboard,
             verification, faculty_students, admin_dashboard, error
static/css/style.css   static/js/main.js
uploads/certificates/  (uploaded files, UUID names)
utils/       db.py  security.py  uploads.py  validators.py
```

## 5. Security notes
Werkzeug password hashing · parameterised SQL everywhere · CSRF token on every POST · role-based route guards · students can only reach their own records and certificates (others return 404) · uploads checked by extension, magic bytes and size (5 MB), stored under random UUID names · HttpOnly/SameSite session cookies · security headers.

## 6. Testing checklist
- [ ] Register a student; duplicate email/USN shows a clear error; weak password rejected
- [ ] Login/logout for all three roles; wrong role tab fails; `/admin` as student → 403
- [ ] Add achievement with PDF/JPG/PNG; `.exe` or >5 MB file rejected (client and server)
- [ ] Dashboard counts and charts match the data
- [ ] Search by title; filter by category, year, status
- [ ] Edit/delete a Pending achievement; verified ones show "Locked"
- [ ] Faculty: approve, reject (remarks required), double verification blocked
- [ ] Student sees the new status and remarks; vault view/download works
- [ ] Student A cannot open `/certificate/<B's id>/view` (404)
- [ ] Admin: add/disable/delete faculty, disable/delete student, add/rename/hide/delete category
- [ ] In MySQL: `SELECT * FROM vw_student_summary;` and check the trigger changed `achievements.status`

## 7. Troubleshooting
- *Database unavailable page*: check MySQL is running and `.env` credentials.
- *Access denied for caching_sha2_password*: `cryptography` is in requirements; reinstall.
- *DELIMITER error*: run schema with the `mysql` CLI (`< schema.sql`), not a client that ignores DELIMITER.

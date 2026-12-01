"""Create the initial accounts and seed Jnanesh K's real certificates.

    python seed.py          -> admin + faculty accounts
    python seed.py --demo   -> also ensures demo accounts + Jnanesh K's 11
                               real certificate records (idempotent; no duplicates)

Safe to run repeatedly: existing accounts and non-duplicate records are preserved.
"""
import shutil
import sys
import uuid
from datetime import date
from pathlib import Path

from werkzeug.security import generate_password_hash

from config import Config
from migrate import run_migrations
from utils.db import connect

CFG = {k: getattr(Config, k) for k in dir(Config) if k.isupper()}
ASSETS_DIR = Path(__file__).resolve().parent / "seed_assets" / "certificates"

ADMIN = ("System Admin", "admin@vault.edu", "Admin@123")
FACULTY = ("Dr. Meera Iyer", "faculty@vault.edu", "Faculty@123", "Computer Science", "Associate Professor")
DEMO_STUDENT = ("Aarav Sharma", "student@vault.edu", "Student@123", "1VA22CS001", "Computer Science", 3)
JNANESH_STUDENT = ("Jnanesh K", "jnaneshk13@gmail.com", "Student@123", "24CSE065", "Computer Science", 4)

OLD_DEMO_TITLES = (
    "Winner - Smart India Hackathon (Software)",
    "Published paper on Edge AI in IoT Networks",
    "Gold Medal - Inter-College Athletics 400m",
    "AWS Certified Cloud Practitioner",
    "Technical Lead - College Coding Club",
    "Dean's List - Semester 4",
)

# 11 unique certificate records extracted from Jnanesh K's uploaded PDF pages
JNANESH_CERTIFICATES = [
    {
        "title": "Web Development Internship Offer Letter",
        "category": "Internship",
        "subcategory": "Web Development Internship",
        "organization": "Cognifyz IT Solutions Pvt. Ltd.",
        "level": "Other",
        "achievement_date": date(2026, 6, 17),
        "description": (
            "Internship Offer Letter (Ref. CTI/A1/C378462) for the position of Web Development Intern "
            "at Cognifyz IT Solutions Pvt. Ltd., dated 17 June 2026."
        ),
        "asset": "01-cognifyz-web-development-internship-offer.jpg",
        "original_filename": "cognifyz-web-development-internship-offer.jpg",
        "status": "Approved",
        "remarks": "Verified against Cognifyz IT Solutions Internship Offer Letter (Ref. CTI/A1/C378462).",
    },
    {
        "title": "2026 i12 HR Drive Hackathon",
        "category": "Technical",
        "subcategory": "Hackathon",
        "organization": "Callus",
        "level": "Other",
        "achievement_date": date(2026, 9, 8),
        "description": (
            "Certificate of Participation in 2026 i12 HR Drive Hackathon held from 1 August 2026 to "
            "15 August 2026 (Issued 8 September 2026, ID: CALLUS-HACK-2026-12709876155)."
        ),
        "asset": "02-callus-2026-i12-hr-drive-hackathon.jpg",
        "original_filename": "callus-2026-i12-hr-drive-hackathon.jpg",
        "status": "Pending",
        "remarks": None,
    },
    {
        "title": "Internal Hackathon for SIH 2026",
        "category": "Technical",
        "subcategory": "Hackathon",
        "organization": "BGS Institute of Technology",
        "level": "College",
        "achievement_date": date(2026, 8, 28),
        "description": (
            "Certificate of Participation in Internal Hackathon for SIH-2026 held on 28 August 2026, "
            "organized by the Department of Computer Science and Engineering, BGSIT."
        ),
        "asset": "03-internal-hackathon-sih-2026.jpg",
        "original_filename": "internal-hackathon-sih-2026.jpg",
        "status": "Pending",
        "remarks": None,
    },
    {
        "title": "Cyber Security Foundation (CSF) Certification",
        "category": "Certification",
        "subcategory": "Cyber Security",
        "organization": "Reverse Engineering Infosec Pvt. Ltd.",
        "level": "Other",
        "achievement_date": date(2026, 8, 4),
        "description": (
            "Certificate of Achievement for successful completion of Cyber Security Foundation (CSF) "
            "certification exam (Certificate No: 2026060100092, Issued 4 August 2026)."
        ),
        "asset": "04-reinfosec-csf-certification.jpg",
        "original_filename": "reinfosec-csf-certification.jpg",
        "status": "Approved",
        "remarks": "Verified against Reinfosec Certificate No. 2026060100092.",
    },
    {
        "title": "Hack 4 Hostel",
        "category": "Technical",
        "subcategory": "Hackathon",
        "organization": "BGS Institute of Technology / AICTE IDEA Lab",
        "level": "College",
        "achievement_date": date(2025, 9, 9),
        "description": (
            "Certificate of Appreciation for participating in Hack 4 Hostel Hackathon on 9 September 2025, "
            "organized by BGSIT AICTE IDEA Lab in association with Dept. of Computer Science and Engineering."
        ),
        "asset": "05-hack-4-hostel.jpg",
        "original_filename": "hack-4-hostel.jpg",
        "status": "Approved",
        "remarks": "Verified against BGSIT AICTE IDEA Lab participation certificate.",
    },
    {
        "title": "Value Added Course – Website Designing",
        "category": "Academic",
        "subcategory": "Workshop",
        "organization": "BGS Institute of Technology",
        "level": "College",
        "achievement_date": date(2025, 10, 16),
        "description": (
            "Value Added Course Completion Certificate on \"Website Designing\" held from "
            "13 October 2025 to 16 October 2025, Department of Computer Science & Engineering, BGSIT."
        ),
        "asset": "06-value-added-course-website-designing.jpg",
        "original_filename": "value-added-course-website-designing.jpg",
        "status": "Approved",
        "remarks": "Verified against Dept. of CSE Value Added Course completion record.",
    },
    {
        "title": "IDEA TO INNOVATE-2025",
        "category": "Technical",
        "subcategory": "Innovation",
        "organization": "BGS Institute of Technology / AICTE IDEA Lab",
        "level": "College",
        "achievement_date": date(2025, 9, 29),
        "description": (
            "Participation Certificate for Idea Pitching Contest \"IDEA TO INNOVATE-2025\" held on "
            "29 September 2025, organized by Dept. of ECE in association with BGSIT AICTE IDEA Lab."
        ),
        "asset": "07-idea-to-innovate-2025.jpg",
        "original_filename": "idea-to-innovate-2025.jpg",
        "status": "Approved",
        "remarks": "Verified against BGSIT AICTE IDEA Lab certificate.",
    },
    {
        "title": "Internal Hackathon for SIH-2025",
        "category": "Technical",
        "subcategory": "Hackathon",
        "organization": "BGS Institute of Technology",
        "level": "College",
        "achievement_date": date(2025, 9, 26),
        "description": (
            "Certificate for Appreciation for participating in Internal Hackathon for SIH-2025 on "
            "26 September 2025, organized by BGSIT - AICTE IDEA Lab in association with Dept. of CSE."
        ),
        "asset": "08-internal-hackathon-sih-2025.jpg",
        "original_filename": "internal-hackathon-sih-2025.jpg",
        "status": "Approved",
        "remarks": "Verified against BGSIT SIH-2025 internal hackathon certificate.",
    },
    {
        "title": "TCS TechBytes 2026",
        "category": "Academic",
        "subcategory": "Quiz Competition",
        "organization": "Tata Consultancy Services",
        "level": "State",
        "achievement_date": date(2026, 1, 1),
        "description": (
            "Certificate of Participation in TCS TechBytes 2026 Statewide Engineering IT Quiz "
            "(An Inter-College Quiz on IT), organized by Tata Consultancy Services and BITES, Govt. of Karnataka."
        ),
        "asset": "09-tcs-techbytes-2026.jpg",
        "original_filename": "tcs-techbytes-2026.jpg",
        "status": "Approved",
        "remarks": "Verified against TCS TechBytes 2026 participation certificate.",
    },
    {
        "title": "CODEWARZ '26",
        "category": "Technical",
        "subcategory": "Coding Competition",
        "organization": "BGS Institute of Technology",
        "level": "State",
        "achievement_date": date(2026, 4, 7),
        "description": (
            "Certificate of Participation in the State Level Software Hackathon \"CODEWARZ '26\" "
            "held on 7 April 2026, organized by Dept. of ECE in association with IEEE and IIC at BGSIT."
        ),
        "asset": "10-codewarz-26.jpg",
        "original_filename": "codewarz-26.jpg",
        "status": "Approved",
        "remarks": "Verified against CODEWARZ '26 participation certificate.",
    },
    {
        "title": "ADVAYA 2.0",
        "category": "Technical",
        "subcategory": "Hackathon",
        "organization": "BGS College of Engineering and Technology",
        "level": "National",
        "achievement_date": date(2026, 4, 2),
        "description": (
            "Certificate of Participation in \"ADVAYA 2.0\", a 24-Hour National Level Hackathon held on "
            "1–2 April 2026 at BGS College of Engineering and Technology, Bengaluru."
        ),
        "asset": "11-advaya-2-0.jpg",
        "original_filename": "advaya-2-0.jpg",
        "status": "Approved",
        "remarks": "Verified against BGSCET ADVAYA 2.0 National Level Hackathon certificate.",
    },
]


def _remove_old_demo_certificates(cur, upload_folder: Path):
    """Remove outdated synthetic sample achievements & unused PDF files for Aarav Sharma only."""
    cur.execute("SELECT student_id FROM students WHERE email = %s", (DEMO_STUDENT[1],))
    row = cur.fetchone()
    if not row:
        return
    demo_sid = row["student_id"]
    placeholders = ", ".join(["%s"] * len(OLD_DEMO_TITLES))
    cur.execute(
        f"SELECT a.achievement_id, c.stored_filename "
        f"FROM achievements a "
        f"LEFT JOIN certificates c ON c.achievement_id = a.achievement_id "
        f"WHERE a.student_id = %s AND a.title IN ({placeholders})",
        (demo_sid, *OLD_DEMO_TITLES),
    )
    old_rows = cur.fetchall()
    if not old_rows:
        return

    old_ids = [r["achievement_id"] for r in old_rows]
    id_ph = ", ".join(["%s"] * len(old_ids))
    # Reset status to 'Pending' so trigger trg_lock_verified_achievement allows clean deletion
    cur.execute(f"UPDATE achievements SET status = 'Pending' WHERE achievement_id IN ({id_ph})", old_ids)
    cur.execute(f"DELETE FROM achievements WHERE achievement_id IN ({id_ph})", old_ids)

    for r in old_rows:
        fname = r.get("stored_filename")
        if fname:
            (upload_folder / Path(fname).name).unlink(missing_ok=True)
    print(f"Removed {len(old_rows)} outdated sample demo achievement(s) and their unused files.")


def main():
    demo = "--demo" in sys.argv
    conn = connect(CFG)
    run_migrations(conn)
    cur = conn.cursor()

    cur.execute(
        "INSERT IGNORE INTO admins (full_name, email, password_hash) VALUES (%s,%s,%s)",
        (ADMIN[0], ADMIN[1], generate_password_hash(ADMIN[2])),
    )
    cur.execute(
        "INSERT IGNORE INTO faculty (full_name, email, password_hash, department, designation) "
        "VALUES (%s,%s,%s,%s,%s)",
        (FACULTY[0], FACULTY[1], generate_password_hash(FACULTY[2]), FACULTY[3], FACULTY[4]),
    )
    conn.commit()
    print(f"Admin   : {ADMIN[1]} / {ADMIN[2]}")
    print(f"Faculty : {FACULTY[1]} / {FACULTY[2]}")

    if demo:
        # Keep existing Aarav Sharma demo account intact (without deleting the account)
        cur.execute(
            "INSERT IGNORE INTO students (full_name, email, password_hash, usn, department, year_of_study) "
            "VALUES (%s,%s,%s,%s,%s,%s)",
            (
                DEMO_STUDENT[0],
                DEMO_STUDENT[1],
                generate_password_hash(DEMO_STUDENT[2]),
                DEMO_STUDENT[3],
                DEMO_STUDENT[4],
                DEMO_STUDENT[5],
            ),
        )

        # Ensure Jnanesh K student profile exists (preserving existing password if already registered)
        cur.execute(
            "SELECT student_id, email FROM students WHERE usn = %s OR email = %s LIMIT 1",
            (JNANESH_STUDENT[3], JNANESH_STUDENT[1]),
        )
        jnanesh_row = cur.fetchone()
        if not jnanesh_row:
            cur.execute(
                "INSERT INTO students (full_name, email, password_hash, usn, department, year_of_study) "
                "VALUES (%s,%s,%s,%s,%s,%s)",
                (
                    JNANESH_STUDENT[0],
                    JNANESH_STUDENT[1],
                    generate_password_hash(JNANESH_STUDENT[2]),
                    JNANESH_STUDENT[3],
                    JNANESH_STUDENT[4],
                    JNANESH_STUDENT[5],
                ),
            )
            jnanesh_sid = cur.lastrowid
            jnanesh_email = JNANESH_STUDENT[1]
        else:
            jnanesh_sid = jnanesh_row["student_id"]
            jnanesh_email = JNANESH_STUDENT[1]
            cur.execute(
                "UPDATE students SET full_name=%s, email=%s, password_hash=%s, usn=%s, "
                "department=%s, year_of_study=%s, is_active=1 WHERE student_id=%s",
                (
                    JNANESH_STUDENT[0],
                    JNANESH_STUDENT[1],
                    generate_password_hash(JNANESH_STUDENT[2]),
                    JNANESH_STUDENT[3],
                    JNANESH_STUDENT[4],
                    JNANESH_STUDENT[5],
                    jnanesh_sid,
                ),
            )

        folder = Path(CFG["UPLOAD_FOLDER"])
        folder.mkdir(parents=True, exist_ok=True)
        _remove_old_demo_certificates(cur, folder)

        cur.execute("SELECT faculty_id FROM faculty WHERE email = %s", (FACULTY[1],))
        fid = cur.fetchone()["faculty_id"]

        inserted = 0
        for item in JNANESH_CERTIFICATES:
            cur.execute(
                "SELECT achievement_id, subcategory FROM achievements WHERE student_id = %s AND title = %s",
                (jnanesh_sid, item["title"]),
            )
            existing = cur.fetchone()
            if existing:
                if existing["subcategory"] != item["subcategory"]:
                    cur.execute(
                        "UPDATE achievements SET subcategory = %s WHERE achievement_id = %s",
                        (item["subcategory"], existing["achievement_id"]),
                    )
                continue

            cur.execute("SELECT category_id FROM categories WHERE name = %s", (item["category"],))
            cat_row = cur.fetchone()
            if not cat_row:
                raise RuntimeError(f"Missing category '{item['category']}' in categories table.")
            cid = cat_row["category_id"]

            asset_path = ASSETS_DIR / item["asset"]
            if not asset_path.exists():
                raise FileNotFoundError(f"Certificate asset missing: {asset_path}")

            stored = f"{uuid.uuid4().hex}.jpg"
            dest = folder / stored
            shutil.copyfile(asset_path, dest)
            size = dest.stat().st_size

            cur.execute(
                "INSERT INTO achievements (student_id, category_id, subcategory, title, description, "
                "organization, level, achievement_date) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    jnanesh_sid,
                    cid,
                    item["subcategory"],
                    item["title"],
                    item["description"],
                    item["organization"],
                    item["level"],
                    item["achievement_date"],
                ),
            )
            aid = cur.lastrowid
            cur.execute(
                "INSERT INTO certificates (achievement_id, original_filename, stored_filename, file_path, "
                "file_size, mime_type) VALUES (%s,%s,%s,%s,%s,'image/jpeg')",
                (aid, item["original_filename"], stored, f"uploads/certificates/{stored}", size),
            )
            if item["status"] != "Pending":
                cur.execute(
                    "INSERT INTO verifications (achievement_id, faculty_id, decision, remarks) "
                    "VALUES (%s,%s,%s,%s)",
                    (aid, fid, item["status"], item["remarks"]),
                )
            inserted += 1

        conn.commit()
        print(f"Student (Jnanesh K): {jnanesh_email} / {JNANESH_STUDENT[2]}")
        print(f"Student (Demo)     : {DEMO_STUDENT[1]} / {DEMO_STUDENT[2]}")
        print(f"Jnanesh K certs    : {inserted} newly seeded (11 total unique records).")

    conn.close()


if __name__ == "__main__":
    main()

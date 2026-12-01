"""Safe, idempotent database migration for Student Achievement Vault.

Adds the `subcategory` column (and index) to `achievements` if missing,
and updates `vw_achievement_details` to expose `subcategory` without
dropping or recreating any existing tables or records.

Usage:
    python migrate.py
"""
from config import Config
from utils.db import connect

CFG = {k: getattr(Config, k) for k in dir(Config) if k.isupper()}

VIEW_SQL = """
CREATE OR REPLACE VIEW vw_achievement_details AS
SELECT  a.achievement_id,
        a.student_id,
        s.full_name       AS student_name,
        s.usn,
        s.department,
        s.email           AS student_email,
        a.category_id,
        c.name            AS category_name,
        a.subcategory,
        a.title,
        a.description,
        a.organization,
        a.level,
        a.achievement_date,
        YEAR(a.achievement_date) AS achievement_year,
        a.status,
        a.created_at,
        cert.certificate_id,
        cert.original_filename,
        cert.file_size,
        cert.mime_type,
        v.verification_id,
        v.faculty_id,
        f.full_name       AS verified_by,
        v.remarks,
        v.verified_at
FROM achievements a
INNER JOIN students   s    ON s.student_id  = a.student_id
INNER JOIN categories c    ON c.category_id = a.category_id
LEFT  JOIN certificates cert ON cert.achievement_id = a.achievement_id
LEFT  JOIN verifications v   ON v.achievement_id    = a.achievement_id
LEFT  JOIN faculty f         ON f.faculty_id        = v.faculty_id
"""


def run_migrations(conn=None):
    """Apply safe schema migrations on an open connection or create one."""
    owns_conn = conn is None
    if owns_conn:
        conn = connect(CFG)
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'achievements' AND COLUMN_NAME = 'subcategory'",
            (CFG["DB_NAME"],),
        )
        if cur.fetchone()["cnt"] == 0:
            cur.execute(
                "ALTER TABLE achievements "
                "ADD COLUMN subcategory VARCHAR(80) NULL AFTER category_id"
            )
            print("Added column: achievements.subcategory")
        else:
            print("Column achievements.subcategory already exists.")

        cur.execute(
            "SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.STATISTICS "
            "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'achievements' AND INDEX_NAME = 'idx_ach_subcategory'",
            (CFG["DB_NAME"],),
        )
        if cur.fetchone()["cnt"] == 0:
            cur.execute("ALTER TABLE achievements ADD INDEX idx_ach_subcategory (subcategory)")
            print("Added index: idx_ach_subcategory")

        cur.execute(VIEW_SQL)
        conn.commit()
        print("Updated view: vw_achievement_details")
    finally:
        if owns_conn:
            conn.close()


if __name__ == "__main__":
    run_migrations()


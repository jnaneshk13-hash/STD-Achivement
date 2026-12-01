-- ============================================================
--  STUDENT ACHIEVEMENT VAULT  |  MySQL 8.x schema
--  Run:  mysql -u root -p < schema.sql
--  Safe to re-run: tables use IF NOT EXISTS, views/triggers are re-created.
-- ============================================================

CREATE DATABASE IF NOT EXISTS achievement_vault
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE achievement_vault;

-- ------------------------------------------------------------
-- 1. STUDENTS
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS students (
    student_id     INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    usn            VARCHAR(20)   NOT NULL,
    full_name      VARCHAR(100)  NOT NULL,
    email          VARCHAR(120)  NOT NULL,
    password_hash  VARCHAR(255)  NOT NULL,
    department     VARCHAR(80)   NOT NULL,
    year_of_study  TINYINT UNSIGNED NOT NULL DEFAULT 1,
    phone          VARCHAR(20)   NULL,
    bio            VARCHAR(300)  NULL,
    is_active      TINYINT(1)    NOT NULL DEFAULT 1,
    created_at     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id),
    UNIQUE KEY uq_students_email (email),
    UNIQUE KEY uq_students_usn (usn),
    KEY idx_students_department (department),
    CONSTRAINT chk_students_year CHECK (year_of_study BETWEEN 1 AND 6)
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- 2. FACULTY
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS faculty (
    faculty_id     INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    full_name      VARCHAR(100)  NOT NULL,
    email          VARCHAR(120)  NOT NULL,
    password_hash  VARCHAR(255)  NOT NULL,
    department     VARCHAR(80)   NOT NULL,
    designation    VARCHAR(80)   NOT NULL DEFAULT 'Assistant Professor',
    is_active      TINYINT(1)    NOT NULL DEFAULT 1,
    created_at     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (faculty_id),
    UNIQUE KEY uq_faculty_email (email)
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- 3. ADMINS
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS admins (
    admin_id       INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    full_name      VARCHAR(100)  NOT NULL,
    email          VARCHAR(120)  NOT NULL,
    password_hash  VARCHAR(255)  NOT NULL,
    created_at     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (admin_id),
    UNIQUE KEY uq_admins_email (email)
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- 4. CATEGORIES
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS categories (
    category_id    INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    name           VARCHAR(60)   NOT NULL,
    description    VARCHAR(200)  NULL,
    is_active      TINYINT(1)    NOT NULL DEFAULT 1,
    created_at     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (category_id),
    UNIQUE KEY uq_categories_name (name)
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- 5. ACHIEVEMENTS
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS achievements (
    achievement_id    INT UNSIGNED NOT NULL AUTO_INCREMENT,
    student_id        INT UNSIGNED NOT NULL,
    category_id       INT UNSIGNED NOT NULL,
    subcategory       VARCHAR(80)  NULL,
    title             VARCHAR(150) NOT NULL,
    description       TEXT         NULL,
    organization      VARCHAR(120) NOT NULL,
    level             ENUM('College','State','National','International','Other') NOT NULL DEFAULT 'College',
    achievement_date  DATE         NOT NULL,
    status            ENUM('Pending','Approved','Rejected') NOT NULL DEFAULT 'Pending',
    created_at        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (achievement_id),
    KEY idx_ach_student (student_id),
    KEY idx_ach_category (category_id),
    KEY idx_ach_subcategory (subcategory),
    KEY idx_ach_status (status),
    KEY idx_ach_date (achievement_date),
    KEY idx_ach_title (title),
    CONSTRAINT fk_ach_student  FOREIGN KEY (student_id)  REFERENCES students(student_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_ach_category FOREIGN KEY (category_id) REFERENCES categories(category_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- 6. CERTIFICATES  (metadata + path only; binary lives on disk)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS certificates (
    certificate_id    INT UNSIGNED NOT NULL AUTO_INCREMENT,
    achievement_id    INT UNSIGNED NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename   VARCHAR(100) NOT NULL,
    file_path         VARCHAR(255) NOT NULL,
    file_size         INT UNSIGNED NOT NULL,
    mime_type         VARCHAR(60)  NOT NULL,
    uploaded_at       TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (certificate_id),
    UNIQUE KEY uq_cert_achievement (achievement_id),
    UNIQUE KEY uq_cert_stored (stored_filename),
    CONSTRAINT fk_cert_achievement FOREIGN KEY (achievement_id) REFERENCES achievements(achievement_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT chk_cert_size CHECK (file_size > 0)
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- 7. VERIFICATIONS  (one decision per achievement -> UNIQUE)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS verifications (
    verification_id   INT UNSIGNED NOT NULL AUTO_INCREMENT,
    achievement_id    INT UNSIGNED NOT NULL,
    faculty_id        INT UNSIGNED NOT NULL,
    decision          ENUM('Approved','Rejected') NOT NULL,
    remarks           VARCHAR(500) NULL,
    verified_at       TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (verification_id),
    UNIQUE KEY uq_verif_achievement (achievement_id),
    KEY idx_verif_faculty (faculty_id),
    CONSTRAINT fk_verif_achievement FOREIGN KEY (achievement_id) REFERENCES achievements(achievement_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_verif_faculty FOREIGN KEY (faculty_id) REFERENCES faculty(faculty_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ------------------------------------------------------------
-- DEFAULT CATEGORIES
-- ------------------------------------------------------------
INSERT IGNORE INTO categories (name, description) VALUES
    ('Academic',        'Rankings, scholarships and academic excellence'),
    ('Technical',       'Hackathons, coding contests and engineering projects'),
    ('Research',        'Papers, patents and publications'),
    ('Sports',          'Athletics and inter-college competitions'),
    ('Cultural',        'Arts, music, dance and literary events'),
    ('Internship',      'Industry internships and work experience'),
    ('Certification',   'Professional and online course certifications'),
    ('Leadership',      'Clubs, volunteering and community service');

-- ============================================================
--  SQL VIEWS
-- ============================================================

-- VIEW 1: full achievement record (INNER + LEFT JOINs) used by every list page
DROP VIEW IF EXISTS vw_achievement_details;
CREATE VIEW vw_achievement_details AS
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
LEFT  JOIN faculty f         ON f.faculty_id        = v.faculty_id;

-- VIEW 2: per-student summary (LEFT JOIN + GROUP BY + aggregates)
DROP VIEW IF EXISTS vw_student_summary;
CREATE VIEW vw_student_summary AS
SELECT  s.student_id,
        s.usn,
        s.full_name,
        s.email,
        s.department,
        s.year_of_study,
        s.is_active,
        s.created_at,
        COUNT(a.achievement_id)                               AS total_achievements,
        COUNT(CASE WHEN a.status = 'Approved' THEN 1 END)     AS approved_count,
        COUNT(CASE WHEN a.status = 'Pending'  THEN 1 END)     AS pending_count,
        COUNT(CASE WHEN a.status = 'Rejected' THEN 1 END)     AS rejected_count
FROM students s
LEFT JOIN achievements a ON a.student_id = s.student_id
GROUP BY s.student_id, s.usn, s.full_name, s.email, s.department,
         s.year_of_study, s.is_active, s.created_at;

-- VIEW 3: category analytics
DROP VIEW IF EXISTS vw_category_stats;
CREATE VIEW vw_category_stats AS
SELECT  c.category_id,
        c.name,
        c.description,
        c.is_active,
        COUNT(a.achievement_id)                           AS total,
        COUNT(CASE WHEN a.status = 'Approved' THEN 1 END) AS approved,
        COUNT(CASE WHEN a.status = 'Pending'  THEN 1 END) AS pending,
        COUNT(CASE WHEN a.status = 'Rejected' THEN 1 END) AS rejected
FROM categories c
LEFT JOIN achievements a ON a.category_id = c.category_id
GROUP BY c.category_id, c.name, c.description, c.is_active;

-- ============================================================
--  TRIGGERS
-- ============================================================
DELIMITER $$

-- TRIGGER 1: when faculty records a verification, the achievement status
-- is updated automatically by the database (single source of truth).
DROP TRIGGER IF EXISTS trg_verification_sync_status$$
CREATE TRIGGER trg_verification_sync_status
AFTER INSERT ON verifications
FOR EACH ROW
BEGIN
    UPDATE achievements
       SET status = NEW.decision
     WHERE achievement_id = NEW.achievement_id;
END$$

-- TRIGGER 2: a verified (Approved/Rejected) achievement is a locked record
-- and can never be deleted directly.
DROP TRIGGER IF EXISTS trg_lock_verified_achievement$$
CREATE TRIGGER trg_lock_verified_achievement
BEFORE DELETE ON achievements
FOR EACH ROW
BEGIN
    IF OLD.status <> 'Pending' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Verified achievements are locked and cannot be deleted.';
    END IF;
END$$

DELIMITER ;

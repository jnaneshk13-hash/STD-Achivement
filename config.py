"""Application configuration. Secrets come from environment variables / .env,
never from frontend code."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

try:  # optional: load a local .env file if python-dotenv is installed
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
except ImportError:
    pass


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deploying")

    # --- MySQL ---
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_NAME = os.environ.get("DB_NAME", "achievement_vault")

    # --- Uploads ---
    UPLOAD_FOLDER = BASE_DIR / "uploads" / "certificates"
    MAX_FILE_SIZE = 5 * 1024 * 1024               # 5 MB per certificate
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024          # request body cap (file + form)
    ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}

    # --- Session / cookie hardening ---
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8       # 8 hours

    # --- Domain constants ---
    LEVELS = ["College", "State", "National", "International", "Other"]
    SUBCATEGORIES = {
        "Academic": [
            "Paper Presentation",
            "Project Presentation",
            "Quiz Competition",
            "Academic Excellence",
            "Seminar",
            "Workshop",
            "Symposium",
        ],
        "Certification": [
            "Programming Certification",
            "Cloud Computing",
            "Cyber Security",
            "Artificial Intelligence",
            "Data Science",
            "Web Development",
            "Database Management",
        ],
        "Cultural": [
            "Dance",
            "Singing",
            "Music",
            "Drama",
            "Drawing",
            "Painting",
            "Photography",
            "Cultural Fest",
            "Other Cultural Activities",
        ],
        "Internship": [
            "Web Development Internship",
            "Python Development Internship",
            "Java Development Internship",
            "AI/ML Internship",
            "Cyber Security Internship",
            "Data Science Internship",
            "Other Internship",
        ],
        "Leadership": [
            "Student Coordinator",
            "Club Leadership",
            "Event Organizer",
            "Team Leader",
            "Student Representative",
            "Volunteer Leadership",
        ],
        "Research": [
            "Research Paper",
            "Journal Publication",
            "Patent",
            "Technical Research",
            "Innovation",
            "Research Project",
        ],
        "Sports": [
            "Cricket",
            "Football",
            "Basketball",
            "Volleyball",
            "Badminton",
            "Athletics",
            "Kabaddi",
            "Chess",
            "Other Sports",
        ],
        "Technical": [
            "Hackathon",
            "Coding Competition",
            "Code Debugging",
            "Technical Quiz",
            "Website Development",
            "App Development",
            "AI Project",
            "Robotics",
            "Project Exhibition",
        ],
    }
    DEPARTMENTS = [
        "Computer Science", "Information Science", "Electronics & Communication",
        "Electrical Engineering", "Mechanical Engineering", "Civil Engineering",
        "Artificial Intelligence & ML", "Business Administration", "Other",
    ]

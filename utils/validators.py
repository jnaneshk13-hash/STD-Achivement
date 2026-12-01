"""Server-side input validation. Each function returns (clean_values, errors)."""
import re
from datetime import date, datetime

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
USN_RE = re.compile(r"^[A-Za-z0-9]{6,20}$")
PHONE_RE = re.compile(r"^[0-9+\-\s]{7,20}$")


def clean(value, limit=None):
    value = (value or "").strip()
    return value[:limit] if limit else value


def check_password(pw):
    if len(pw) < 8:
        return "Password must be at least 8 characters."
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        return "Password must contain at least one letter and one number."
    if len(pw) > 128:
        return "Password is too long."
    return None


def validate_registration(form, departments):
    v = {
        "full_name": clean(form.get("full_name"), 100),
        "usn": clean(form.get("usn"), 20).upper(),
        "email": clean(form.get("email"), 120).lower(),
        "department": clean(form.get("department"), 80),
        "year_of_study": clean(form.get("year_of_study"), 2),
    }
    password = form.get("password") or ""
    confirm = form.get("confirm_password") or ""
    e = {}
    if len(v["full_name"]) < 3:
        e["full_name"] = "Enter your full name (at least 3 characters)."
    if not USN_RE.match(v["usn"]):
        e["usn"] = "USN must be 6-20 letters or digits."
    if not EMAIL_RE.match(v["email"]):
        e["email"] = "Enter a valid email address."
    if v["department"] not in departments:
        e["department"] = "Choose your department."
    if not v["year_of_study"].isdigit() or not 1 <= int(v["year_of_study"]) <= 6:
        e["year_of_study"] = "Choose a year between 1 and 6."
    msg = check_password(password)
    if msg:
        e["password"] = msg
    elif password != confirm:
        e["confirm_password"] = "Passwords do not match."
    return v, password, e


def validate_achievement(form, category_map, subcategory_map, levels,
                         existing_cat_id=None, existing_sub=None):
    """Validate achievement creation/edit form including category->subcategory integrity."""
    v = {
        "title": clean(form.get("title"), 150),
        "description": clean(form.get("description"), 1000),
        "category_id": clean(form.get("category_id"), 10),
        "subcategory": clean(form.get("subcategory"), 80),
        "organization": clean(form.get("organization"), 120),
        "level": clean(form.get("level"), 20),
        "achievement_date": clean(form.get("achievement_date"), 10),
    }
    e = {}
    if len(v["title"]) < 3:
        e["title"] = "Title must be at least 3 characters."
    if not v["category_id"].isdigit() or int(v["category_id"]) not in category_map:
        e["category_id"] = "Choose a valid category."
        v["subcategory"] = ""
    else:
        cat_name = category_map[int(v["category_id"])]
        allowed_subs = subcategory_map.get(cat_name, [])
        if allowed_subs:
            same_legacy = (
                existing_cat_id is not None
                and str(existing_cat_id) == v["category_id"]
                and existing_sub
                and v["subcategory"] == existing_sub
            )
            if not v["subcategory"]:
                e["subcategory"] = f"Choose a subcategory for {cat_name}."
            elif v["subcategory"] not in allowed_subs and not same_legacy:
                e["subcategory"] = f"Choose a valid subcategory for {cat_name}."
    if len(v["organization"]) < 2:
        e["organization"] = "Enter the organization that issued the achievement."
    if v["level"] not in levels:
        e["level"] = "Choose an achievement level."
    try:
        d = datetime.strptime(v["achievement_date"], "%Y-%m-%d").date()
        if d > date.today():
            e["achievement_date"] = "Achievement date cannot be in the future."
        elif d.year < 2000:
            e["achievement_date"] = "Enter a date after the year 2000."
    except ValueError:
        e["achievement_date"] = "Enter a valid date."
    return v, e


def validate_profile(form, departments):
    v = {
        "full_name": clean(form.get("full_name"), 100),
        "department": clean(form.get("department"), 80),
        "year_of_study": clean(form.get("year_of_study"), 2),
        "phone": clean(form.get("phone"), 20),
        "bio": clean(form.get("bio"), 300),
    }
    e = {}
    if len(v["full_name"]) < 3:
        e["full_name"] = "Enter your full name (at least 3 characters)."
    if v["department"] not in departments:
        e["department"] = "Choose your department."
    if not v["year_of_study"].isdigit() or not 1 <= int(v["year_of_study"]) <= 6:
        e["year_of_study"] = "Choose a year between 1 and 6."
    if v["phone"] and not PHONE_RE.match(v["phone"]):
        e["phone"] = "Enter a valid phone number."
    return v, e

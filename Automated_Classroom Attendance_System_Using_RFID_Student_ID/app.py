from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from pathlib import Path
from datetime import datetime, date, time, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
import hmac
import json
import os
import secrets

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR

def load_secret_key():
    
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    key_file = BASE_DIR / ".secret_key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
    return key_file.read_text().strip()

app = Flask(__name__)
app.secret_key = load_secret_key()
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "0") == "1"

# Admin login. set ADMIN_ID / ADMIN_PASSWORD environment variables.
ADMIN_ID = os.environ.get("ADMIN_ID", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

def read_json(filename, default):
    path = DATA_DIR / filename
    if not path.exists():
        write_json(filename, default)
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return default

def write_json(filename, data):
    with (DATA_DIR / filename).open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def seed_files():
    defaults = {
        "students.json": [
            {"student_id": "S101", "name": "Rahim Ahmed", "rfid_id": "RFID101"},
            {"student_id": "S102", "name": "Karim Hasan", "rfid_id": "RFID102"},
            {"student_id": "S103", "name": "Nusrat Jahan", "rfid_id": "RFID103"}
        ],
        "teachers.json": [
            {"teacher_id": "T101", "name": "Mr. Hasan", "rfid_id": "TEACHER101"}
        ],
        "classes.json": [],
        "attendance.json": [],
        "settings.json": {"simulated_time": ""}
    }
    for filename, default in defaults.items():
        if not (DATA_DIR / filename).exists():
            write_json(filename, default)

def get_simulated_datetime():
    settings = read_json("settings.json", {"simulated_time": ""})
    value = settings.get("simulated_time", "")
    if value:
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    return datetime.now().replace(second=0, microsecond=0)

def set_simulated_datetime(value):
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return False
    settings = read_json("settings.json", {"simulated_time": ""})
    settings["simulated_time"] = parsed.isoformat(timespec="minutes")
    write_json("settings.json", settings)
    return True

def active_class():
    classes = read_json("classes.json", [])
    for item in reversed(classes):
        if item.get("status") == "active":
            return item
    return None

def class_attendance_records(class_id):
    return [a for a in read_json("attendance.json", []) if a.get("class_id") == class_id]


ADMIN, TEACHER, STUDENT = "admin", "teacher", "student"


ACCESS = {
    "index": {ADMIN, TEACHER, STUDENT},
    "logout": {ADMIN, TEACHER, STUDENT},
    "simulator": {ADMIN, TEACHER, STUDENT},
    "reports": {ADMIN, TEACHER, STUDENT},
    "classes": {ADMIN, TEACHER},
    "start_class": {ADMIN, TEACHER},
    "students": {ADMIN},
    "teachers": {ADMIN},
    "reset_demo": {ADMIN},
}

def same(a, b):
    return hmac.compare_digest(str(a).encode("utf-8"), str(b).encode("utf-8"))

def password_ok(person, id_key, password):
    stored = person.get("password_hash")
    if stored:
        try:
            return check_password_hash(stored, password)
        except (TypeError, ValueError):
            return False
    # No password was set for this person yet: the default password is their own ID.
    return same(password, person.get(id_key, ""))

@app.before_request
def check_access():
    if request.endpoint in (None, "static", "login"):
        return None
    role = session.get("role")
    if role not in (ADMIN, TEACHER, STUDENT):
        session.clear()
        return redirect(url_for("login"))
    if role not in ACCESS.get(request.endpoint, set()):
        flash("You do not have permission to open that page.", "error")
        return redirect(url_for("index"))
    return None

@app.context_processor
def inject_user():
    return {"role": session.get("role"), "user_name": session.get("name")}

@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("role"):
        return redirect(url_for("index"))
    if request.method == "POST":
        role = request.form.get("role", "")
        user_id = request.form.get("user_id", "").strip()
        password = request.form.get("password", "")
        user = None
        if role == ADMIN:
            if same(user_id.lower(), ADMIN_ID.lower()) and same(password, ADMIN_PASSWORD):
                user = {"id": ADMIN_ID, "name": "Administrator", "rfid_id": ""}
        elif role in (TEACHER, STUDENT):
            id_key = "teacher_id" if role == TEACHER else "student_id"
            people = read_json("teachers.json" if role == TEACHER else "students.json", [])
            person = next((p for p in people if str(p.get(id_key, "")).lower() == user_id.lower()), None)
            if person and password_ok(person, id_key, password):
                user = {
                    "id": person[id_key],
                    "name": person.get("name", person[id_key]),
                    "rfid_id": person.get("rfid_id", ""),
                }
        if user:
            session.clear()
            session.update(role=role, user_id=user["id"], name=user["name"], rfid_id=user["rfid_id"])
            return redirect(url_for("index"))
        flash("Wrong role, ID or password.", "error")
    return render_template("login.html")

@app.post("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))

def visible_classes():
    # Teachers only see their own classes.
    classes = read_json("classes.json", [])
    if session.get("role") == TEACHER:
        return [c for c in classes if c.get("teacher_id") == session.get("user_id")]
    return classes


def active_class_for_user():
    # Do not expose another teacher's active class to a teacher account.
    current_class = active_class()
    if session.get("role") == TEACHER and current_class:
        if current_class.get("teacher_id") != session.get("user_id"):
            return None
    return current_class


def scope_records(records):
    role = session.get("role")
    if role == STUDENT:
        return [r for r in records if r.get("student_id") == session.get("user_id")]
    if role == TEACHER:
        mine = {c.get("class_id") for c in visible_classes()}
        return [r for r in records if r.get("class_id") in mine]
    return records

@app.route("/")
def index():
    students = read_json("students.json", [])
    teachers = read_json("teachers.json", [])
    classes = visible_classes()
    current_class = active_class_for_user()
    all_user_records = scope_records(read_json("attendance.json", []))
    records = scope_records(class_attendance_records(current_class["class_id"])) if current_class else []
    present_count = sum(1 for item in records if item.get("status") == "Present")
    attended_class_count = len({item.get("class_id") for item in all_user_records})
    latest_attendance = max(all_user_records, key=lambda item: item.get("punch_time", ""), default=None)

    # Keep totals role-scoped: teachers and students never receive global directory counts.
    student_count = len(students) if session.get("role") == ADMIN else 0
    teacher_count = len(teachers) if session.get("role") == ADMIN else 0
    class_count = len(classes)
    attendance_count = present_count if session.get("role") == ADMIN else len(all_user_records)

    return render_template(
        "index.html",
        student_count=student_count,
        teacher_count=teacher_count,
        class_count=class_count,
        attendance_count=attendance_count,
        present_count=present_count,
        attended_class_count=attended_class_count,
        latest_attendance=latest_attendance,
        current_class=current_class,
        now=get_simulated_datetime(),
    )

@app.route("/students", methods=["GET", "POST"])
def students():
    data = read_json("students.json", [])
    if request.method == "POST":
        student_id = request.form.get("student_id", "").strip()
        name = request.form.get("name", "").strip()
        rfid_id = request.form.get("rfid_id", "").strip()
        if not all([student_id, name, rfid_id]):
            flash("Fill in all the boxes.", "error")
        elif any(s["student_id"].lower() == student_id.lower() or s["rfid_id"].lower() == rfid_id.lower() for s in data):
            flash("Student ID or RFID ID already exists.", "error")
        else:
            new_student = {"student_id": student_id, "name": name, "rfid_id": rfid_id}
            password = request.form.get("password", "")
            if password:
                new_student["password_hash"] = generate_password_hash(password)
            data.append(new_student)
            write_json("students.json", data)
            flash("Student information has been saved.", "success")
            return redirect(url_for("students"))
    return render_template("students.html", students=data)

@app.route("/teachers", methods=["GET", "POST"])
def teachers():
    data = read_json("teachers.json", [])
    if request.method == "POST":
        teacher_id = request.form.get("teacher_id", "").strip()
        name = request.form.get("name", "").strip()
        rfid_id = request.form.get("rfid_id", "").strip()
        if not all([teacher_id, name, rfid_id]):
            flash("Fill in all the boxes.", "error")
        elif any(t["teacher_id"].lower() == teacher_id.lower() or t["rfid_id"].lower() == rfid_id.lower() for t in data):
            flash("Teacher ID or RFID ID already exists.", "error")
        else:
            new_teacher = {"teacher_id": teacher_id, "name": name, "rfid_id": rfid_id}
            password = request.form.get("password", "")
            if password:
                new_teacher["password_hash"] = generate_password_hash(password)
            data.append(new_teacher)
            write_json("teachers.json", data)
            flash("Teacher information has been saved.", "success")
            return redirect(url_for("teachers"))
    return render_template("teachers.html", teachers=data)

@app.route("/classes", methods=["GET", "POST"])
def classes():
    data = read_json("classes.json", [])
    teachers_data = read_json("teachers.json", [])
    if session["role"] == TEACHER:
        # A teacher can only create classes for themselves.
        teachers_data = [t for t in teachers_data if t["teacher_id"] == session["user_id"]]
    if request.method == "POST":
        class_id = request.form.get("class_id", "").strip()
        title = request.form.get("title", "").strip()
        teacher_id = request.form.get("teacher_id", "").strip()
        start_time = request.form.get("start_time", "").strip()
        class_date = request.form.get("class_date", "").strip()
        if not all([class_id, title, teacher_id, start_time, class_date]):
            flash("Fill in all the boxes.", "error")
        elif any(c["class_id"].lower() == class_id.lower() for c in data):
            flash("This Class ID already exists.", "error")
        elif not any(t["teacher_id"] == teacher_id for t in teachers_data):
            flash("Choose the right teacher.", "error")
        else:
            data.append({
                "class_id": class_id, "title": title, "teacher_id": teacher_id,
                "class_date": class_date, "start_time": start_time, "status": "scheduled",
                "teacher_punched": False, "teacher_punch_time": ""
            })
            write_json("classes.json", data)
            flash("The class has been created. Now press Start Class.", "success")
            return redirect(url_for("classes"))
    return render_template("classes.html", classes=visible_classes(), teachers=teachers_data)

@app.post("/classes/<class_id>/start")
def start_class(class_id):
    classes_data = read_json("classes.json", [])
    target_class = next((item for item in classes_data if item.get("class_id") == class_id), None)

    if not target_class:
        flash("Class not found.", "error")
        return redirect(url_for("classes"))

    if session.get("role") == TEACHER:
        if target_class.get("teacher_id") != session.get("user_id"):
            flash("You can only start your own classes.", "error")
            return redirect(url_for("classes"))

        another_teachers_class_is_active = any(
            item.get("status") == "active"
            and item.get("class_id") != class_id
            and item.get("teacher_id") != session.get("user_id")
            for item in classes_data
        )
        if another_teachers_class_is_active:
            flash("Another teacher's class is active. Ask the administrator to change the active session.", "error")
            return redirect(url_for("classes"))

    # Only one class is active in this simple simulator. Teachers may only
    # change the status of their own classes; administrators can manage all.
    for other in classes_data:
        can_manage = session.get("role") == ADMIN or other.get("teacher_id") == session.get("user_id")
        if can_manage and other.get("status") == "active":
            other["status"] = "finished"

    target_class["status"] = "active"
    target_class["teacher_punched"] = False
    target_class["teacher_punch_time"] = ""
    write_json("classes.json", classes_data)
    flash("The class session has started. Now the teacher has to punch the RFID first.", "success")
    return redirect(url_for("classes"))

@app.route("/simulator", methods=["GET", "POST"])
def simulator():
    result = None
    current_class = active_class_for_user()
    now = get_simulated_datetime()
    if request.method == "POST":
        action = request.form.get("action", "punch")
        if action == "set_time":
            if session["role"] == STUDENT:
                flash("Students cannot change the simulated time.", "error")
                return redirect(url_for("simulator"))
            value = request.form.get("simulated_time", "")
            if set_simulated_datetime(value):
                flash("Simulated time has been updated.", "success")
            else:
                flash("Give the correct date and time.", "error")
            return redirect(url_for("simulator"))
        rfid_id = request.form.get("rfid_id", "").strip()
        now = get_simulated_datetime()
        current_class = active_class_for_user()
        if not current_class:
            result = {"kind": "error", "title": "There is no active class", "message": "First, start a class from the Classes page."}
        elif not rfid_id:
            result = {"kind": "error", "title": "RFID ID required", "message": "Enter the RFID ID and try again."}
        elif session["role"] != ADMIN and rfid_id.lower() != session["rfid_id"].lower():
            result = {"kind": "error", "title": "Not your card", "message": "You can only punch your own RFID card."}
        else:
            teachers_data = read_json("teachers.json", [])
            students_data = read_json("students.json", [])
            teacher = next((t for t in teachers_data if t["rfid_id"].lower() == rfid_id.lower()), None)
            student = next((s for s in students_data if s["rfid_id"].lower() == rfid_id.lower()), None)
            teacher_for_class = next((t for t in teachers_data if t["teacher_id"] == current_class["teacher_id"]), None)
            records = read_json("attendance.json", [])
            if teacher:
                if teacher["teacher_id"] != current_class["teacher_id"]:
                    result = {"kind": "error", "title": "Wrong teacher", "message": "There is no designated teacher for this class."}
                else:
                    current_class["teacher_punched"] = True
                    current_class["teacher_punch_time"] = now.isoformat(timespec="minutes")
                    # Update the saved class record explicitly.
                    all_classes = read_json("classes.json", [])
                    for c in all_classes:
                        if c["class_id"] == current_class["class_id"]:
                            c["teacher_punched"] = True
                            c["teacher_punch_time"] = now.isoformat(timespec="minutes")
                    write_json("classes.json", all_classes)
                    result = {"kind": "success", "title": "Teacher verification completed", "message": f"{teacher['name']} punched. Now students can punch."}
            elif not student:
                result = {"kind": "error", "title": "Unknown RFID ID", "message": "This RFID ID does not belong to any registered teacher or student."}
            elif not current_class.get("teacher_punched"):
                result = {"kind": "error", "title": "The teacher didn't punch first.", "message": "Attendance will not be counted without the teacher's punch."}
            else:
                try:
                    starts = datetime.strptime(current_class["class_date"] + " " + current_class["start_time"], "%Y-%m-%d %H:%M")
                except ValueError:
                    starts = now
                deadline = starts + timedelta(minutes=20)
                if now < starts:
                    result = {"kind": "error", "title": "Class hasn't started yet", "message": "Attendance will not be accepted before the start of class."}
                elif now > deadline:
                    result = {"kind": "error", "title": "Time is up", "message": "The 20-minute time limit for the start of class has expired."}
                elif any(a["class_id"] == current_class["class_id"] and a["student_id"] == student["student_id"] and a["status"] == "Present" for a in records):
                    result = {"kind": "error", "title": "Duplicate Attendance", "message": "This student's attendance has already been calculated."}
                else:
                    records.append({
                        "class_id": current_class["class_id"], "class_title": current_class["title"],
                        "student_id": student["student_id"], "student_name": student["name"],
                        "rfid_id": student["rfid_id"], "punch_time": now.isoformat(timespec="minutes"),
                        "status": "Present", "reason": ""
                    })
                    write_json("attendance.json", records)
                    result = {"kind": "success", "title": "Attendance has been counted successfully", "message": f"{student['name']} — Present"}
        now = get_simulated_datetime()
        current_class = active_class_for_user()
    records = scope_records(class_attendance_records(current_class["class_id"])) if current_class else []
    teachers_list = read_json("teachers.json", [])
    students_list = read_json("students.json", [])
    if session["role"] == TEACHER:
        # Teachers get their own card only.
        teachers_list = [t for t in teachers_list if t["teacher_id"] == session["user_id"]]
        students_list = []
    elif session["role"] == STUDENT:
        # Students get their own card only.
        teachers_list = []
        students_list = [s for s in students_list if s["student_id"] == session["user_id"]]
    return render_template("simulator.html", current_class=current_class, now=now,
                           result=result, records=records,
                           teachers=teachers_list, students=students_list)

@app.route("/reports")
def reports():
    records = scope_records(read_json("attendance.json", []))
    classes_data = visible_classes()
    if session["role"] == STUDENT:
        seen = {r["class_id"] for r in records}
        classes_data = [c for c in classes_data if c["class_id"] in seen]
    selected_class = request.args.get("class_id", "").strip()
    if selected_class:
        records = [a for a in records if a["class_id"] == selected_class]
    return render_template("reports.html", records=records, classes=classes_data, selected_class=selected_class)

@app.post("/reset-demo")
def reset_demo():
    write_json("attendance.json", [])
    classes_data = read_json("classes.json", [])
    for c in classes_data:
        c["status"] = "scheduled"
        c["teacher_punched"] = False
        c["teacher_punch_time"] = ""
    write_json("classes.json", classes_data)
    write_json("settings.json", {"simulated_time": ""})
    flash("Demo attendance and class session have been reset. Students/Teachers have been retained.", "success")
    return redirect(url_for("index"))

if __name__ == "__main__":
    seed_files()
    app.run(debug=True)
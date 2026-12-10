[Uploading README.md…]()
# Automated Classroom Attendance System Using RFID Student ID

## Run the project

1. Install the dependency with `pip install -r requirements.txt`.
2. Run `python app.py`.
3. Open `http://127.0.0.1:5000` in your browser.

## Role access

| Role | Available sections and actions |
| --- | --- |
| Administrator | Dashboard, student management, teacher management, all classes, all RFID cards, all attendance reports, and demo reset. |
| Teacher | Teacher dashboard, create and start their own classes, use their own teacher RFID card, and view attendance for their own classes. |
| Student | Student dashboard, use their own student RFID card, and view only their own attendance records. |

Access is checked on the server for every protected route. Hiding a navigation link is not the only permission control.

## Login

- **Administrator:** default ID `admin`, default password `admin123`.
- **Teacher:** use the registered Teacher ID. For existing teacher records without a saved password, the initial password is the same as the Teacher ID.
- **Student:** use the registered Student ID. For existing student records without a saved password, the initial password is the same as the Student ID.

When an administrator adds a teacher or student, the optional **Login password** field can set a custom password. Passwords are stored as hashes. If the field is left blank, that person's ID is used as the initial password.

For deployments, set `ADMIN_ID`, `ADMIN_PASSWORD`, and `SECRET_KEY` as environment variables. When serving over HTTPS, also set `COOKIE_SECURE=1` so the session cookie is sent only over secure connections.

## Data storage

The project continues to use the existing local JSON files (`students.json`, `teachers.json`, `classes.json`, `attendance.json`, and `settings.json`). Existing records are retained.

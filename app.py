import os
import csv
import json
import sqlite3
from flask import Flask, jsonify, abort, request, render_template, g
from werkzeug.utils import secure_filename

app = Flask(__name__)

DATABASE = "tasks.db"
UPLOAD_DIR = "uploads"
ALLOWED_EXTENSIONS = {"txt", "json", "csv"}

os.makedirs(UPLOAD_DIR, exist_ok=True)


def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()

def init_db():
    db = get_db()
    cur = db.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            status TEXT NOT NULL,
            type TEXT NOT NULL
        );
        """
    )
    db.commit()

    cur.execute("SELECT COUNT(*) AS c FROM tasks;")
    if cur.fetchone()["c"] == 0:
        cur.execute(
            "INSERT INTO tasks (title, description, status, type) VALUES (?, ?, ?, ?);",
            ("Купить продукты", "Молоко, хлеб", "new", "type1"),
        )
        cur.execute(
            "INSERT INTO tasks (title, description, status, type) VALUES (?, ?, ?, ?);",
            ("Сделать проект по API", "REST + мини-сайт", "new", "type2"),
        )
        db.commit()

def row_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "status": row["status"],
        "type": row["type"],
    }

def validate_task_payload(payload, partial=False):
    if not isinstance(payload, dict):
        return False, "Тело запроса должно быть JSON-объектом"
    if not partial:
        if "title" not in payload:
            return False, "Поле 'title' обязательно"
        if "type" not in payload:
            return False, "Поле 'type' обязательно (например type1/type2)"

    if "title" in payload and not isinstance(payload["title"], str):
        return False, "Поле 'title' должно быть строкой"
    if "description" in payload and payload.get("description") is not None and not isinstance(payload["description"], str):
        return False, "Поле 'description' должно быть строкой"
    if "status" in payload and not isinstance(payload["status"], str):
        return False, "Поле 'status' должно быть строкой"
    if "type" in payload and not isinstance(payload["type"], str):
        return False, "Поле 'type' должно быть строкой"

    return True, ""


def parse_txt(path):
    tasks = []
    errors = []
    with open(path, encoding="utf-8") as f:
        for idx, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            parts = line.split("|")
            if len(parts) < 1:
                errors.append(f"Строка {idx}: пустая строка")
                continue
            title = parts[0].strip()
            if not title:
                errors.append(f"Строка {idx}: пустой title")
                continue
            description = parts[1].strip() if len(parts) > 1 else ""
            t_type = parts[2].strip() if len(parts) > 2 else "type1"
            status = parts[3].strip() if len(parts) > 3 else "new"
            tasks.append({"title": title, "description": description, "type": t_type, "status": status})
    return tasks, errors

def parse_json_file(path):
    tasks = []
    errors = []
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        errors.append(f"Ошибка чтения JSON: {e}")
        return [], errors

    if not isinstance(data, list):
        errors.append("JSON должен содержать массив объектов")
        return [], errors

    for idx, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            errors.append(f"Элемент {idx}: не объект")
            continue
        title = item.get("title", "")
        if not isinstance(title, str) or not title.strip():
            errors.append(f"Элемент {idx}: пустой или неверный title")
            continue
        tasks.append({
            "title": title.strip(),
            "description": item.get("description", ""),
            "type": item.get("type", "type1"),
            "status": item.get("status", "new"),
        })
    return tasks, errors

def parse_csv_file(path):
    tasks = []
    errors = []
    try:
        with open(path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if "title" not in reader.fieldnames:
                errors.append("В CSV нет столбца 'title'")
                return [], errors
            for idx, row in enumerate(reader, start=2):
                title = (row.get("title") or "").strip()
                if not title:
                    errors.append(f"Строка {idx}: пустой title")
                    continue
                description = row.get("description") or ""
                t_type = row.get("type") or "type1"
                status = row.get("status") or "new"
                tasks.append({
                    "title": title,
                    "description": description,
                    "type": t_type,
                    "status": status,
                })
    except Exception as e:
        errors.append(f"Ошибка чтения CSV: {e}")
    return tasks, errors

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/")
def index():
    return render_template("index.html")

@app.route("/upload", methods=["GET", "POST"])
def upload():
    result = None
    if request.method == "POST":
        if "file" not in request.files:
            result = {"added": 0, "failed": 0, "errors": ["Файл не передан"]}
            return render_template("upload.html", result=result)

        file = request.files["file"]
        if file.filename == "":
            result = {"added": 0, "failed": 0, "errors": ["Имя файла пустое"]}
            return render_template("upload.html", result=result)

        if not allowed_file(file.filename):
            result = {"added": 0, "failed": 0, "errors": ["Недопустимый тип файла (разрешены txt, json, csv)"]}
            return render_template("upload.html", result=result)

        filename = secure_filename(file.filename)
        path = os.path.join(UPLOAD_DIR, filename)
        file.save(path)

        ext = filename.rsplit(".", 1)[1].lower()
        if ext == "txt":
            tasks_data, parse_errors = parse_txt(path)
        elif ext == "json":
            tasks_data, parse_errors = parse_json_file(path)
        elif ext == "csv":
            tasks_data, parse_errors = parse_csv_file(path)
        else:
            tasks_data, parse_errors = [], ["Неизвестное расширение"]

        added = 0
        failed = 0
        other_errors = []

        db = get_db()
        cur = db.cursor()

        for idx, t in enumerate(tasks_data, start=1):
            ok, msg = validate_task_payload(t, partial=False)
            if not ok:
                failed += 1
                other_errors.append(f"Запись {idx}: {msg}")
                continue
            try:
                cur.execute(
                    "INSERT INTO tasks (title, description, status, type) VALUES (?, ?, ?, ?);",
                    (t["title"], t.get("description", ""), t.get("status", "new"), t.get("type", "type1")),
                )
                added += 1
            except Exception as e:
                failed += 1
                other_errors.append(f"Запись {idx}: ошибка БД ({e})")

        db.commit()
        errors_all = parse_errors + other_errors
        result = {"added": added, "failed": failed, "errors": errors_all}

    return render_template("upload.html", result=result)

@app.route("/api/tasks", methods=["GET"])
def api_get_tasks():
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT * FROM tasks;")
    rows = cur.fetchall()
    tasks = [row_to_dict(r) for r in rows]
    return jsonify({"tasks": tasks}), 200

@app.route("/api/tasks/<int:task_id>", methods=["GET"])
def api_get_task(task_id):
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT * FROM tasks WHERE id = ?;", (task_id,))
    row = cur.fetchone()
    if row is None:
        abort(404)
    return jsonify({"task": row_to_dict(row)}), 200

@app.route("/api/tasks", methods=["POST"])
def api_create_task():
    if not request.is_json:
        abort(400, description="Ожидается JSON")
    payload = request.get_json()
    ok, msg = validate_task_payload(payload, partial=False)
    if not ok:
        abort(400, description=msg)

    title = payload["title"]
    description = payload.get("description", "")
    status = payload.get("status", "new")
    t_type = payload.get("type", "type1")

    db = get_db()
    cur = db.cursor()
    cur.execute(
        "INSERT INTO tasks (title, description, status, type) VALUES (?, ?, ?, ?);",
        (title, description, status, t_type),
    )
    db.commit()
    new_id = cur.lastrowid
    cur.execute("SELECT * FROM tasks WHERE id = ?;", (new_id,))
    row = cur.fetchone()
    return jsonify({"task": row_to_dict(row)}), 201

@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
def api_update_task(task_id):
    if not request.is_json:
        abort(400, description="Ожидается JSON")
    payload = request.get_json()
    ok, msg = validate_task_payload(payload, partial=True)
    if not ok:
        abort(400, description=msg)

    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT * FROM tasks WHERE id = ?;", (task_id,))
    row = cur.fetchone()
    if row is None:
        abort(404)

    current = row_to_dict(row)

    title = payload.get("title", current["title"])
    description = payload.get("description", current["description"])
    status = payload.get("status", current["status"])
    t_type = payload.get("type", current["type"])

    cur.execute(
        """
        UPDATE tasks
        SET title = ?, description = ?, status = ?, type = ?
        WHERE id = ?;
        """,
        (title, description, status, t_type, task_id),
    )
    db.commit()

    cur.execute("SELECT * FROM tasks WHERE id = ?;", (task_id,))
    row = cur.fetchone()
    return jsonify({"task": row_to_dict(row)}), 200

@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def api_delete_task(task_id):
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT * FROM tasks WHERE id = ?;", (task_id,))
    row = cur.fetchone()
    if row is None:
        abort(404)

    cur.execute("DELETE FROM tasks WHERE id = ?;", (task_id,))
    db.commit()
    return jsonify({"result": True}), 200

@app.route("/api/tasks/<int:task_id>/next_status", methods=["PUT"])
def api_next_status(task_id):
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT * FROM tasks WHERE id = ?;", (task_id,))
    row = cur.fetchone()
    if row is None:
        abort(404)
    task = row_to_dict(row)

    order = ["new", "processing", "done"]
    try:
        idx = order.index(task["status"])
        new_status = order[(idx + 1) % len(order)]
    except ValueError:
        new_status = "new"

    cur.execute(
        "UPDATE tasks SET status = ? WHERE id = ?;",
        (new_status, task_id),
    )
    db.commit()
    cur.execute("SELECT * FROM tasks WHERE id = ?;", (task_id,))
    row = cur.fetchone()
    return jsonify({"task": row_to_dict(row)}), 200


@app.errorhandler(400)
def bad_request(error):
    return jsonify({
        "error": "Bad Request",
        "message": error.description if hasattr(error, "description") else "Некорректный запрос"
    }), 400

@app.errorhandler(404)
def not_found(error):
    return jsonify({
        "error": "Not Found",
        "message": "Ресурс не найден"
    }), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({
        "error": "Internal Server Error",
        "message": "Внутренняя ошибка сервера"
    }), 500


if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(debug=True)

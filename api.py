import os
import json
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
load_dotenv()

import storage
from coach_agent import explain_answer, generate_task

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret-change-me")
storage.init_db()
storage.seed_db()

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"): return jsonify({"error": "auth_required"}), 401
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper

@app.route("/health")
def health(): return jsonify({"status": "ok"})

@app.route("/")
def index():
    if "user_id" not in session: return redirect(url_for("login"))
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET": return render_template("register.html")
    data = request.get_json(silent=True) or request.form
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or len(password) < 6: return jsonify({"error": "Email and password (min 6) required"}), 400
    uid = storage.create_user(email, generate_password_hash(password))
    if uid is None: return jsonify({"error": "Email already registered"}), 409
    session["user_id"] = uid
    return jsonify({"ok": True})

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET": return render_template("login.html")
    data = request.get_json(silent=True) or request.form
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    user = storage.get_user_by_email(email)
    if not user or not check_password_hash(user["password_hash"], password): return jsonify({"error": "Invalid credentials"}), 401
    session["user_id"] = user["id"]
    return jsonify({"ok": True})

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/api/me")
@login_required
def api_me():
    u = storage.get_user_by_id(session["user_id"])
    return jsonify({"email": u["email"], "total_attempts": storage.get_total_attempts(session["user_id"])})

@app.route("/api/task/new")
@login_required
def api_task_new():
    category = request.args.get("category", "sequences")
    if category not in ("sequences", "analogies", "matrices"):
        return jsonify({"error": "Unknown category"}), 400
    
    user_id = session["user_id"]
    
    # 1. PRVO provjeri aktivnu kalibraciju (najviši prioritet)
    cal = storage.get_calibration(user_id, category)
    if cal:
        difficulty = cal["current_level"]
        print(f"[TASK NEW] Kalibracija aktivna za {category}: Level {difficulty}")
    else:
        # 2. Ako nema kalibracije, koristi request ili adaptivni
        req_diff = request.args.get("difficulty")
        if req_diff:
            try:
                difficulty = max(1, min(10, int(req_diff)))
            except ValueError:
                difficulty = 3
        else:
            difficulty = storage.get_adaptive_difficulty(user_id, category)
        print(f"[TASK NEW] Adaptivni za {category}: Level {difficulty}")
    
    prev = storage.get_last_stem(user_id, category)
    
    try:
        task = storage.get_bank_task(category, difficulty)
        if not task:
            if category == "matrices":
                task = storage.generate_matrix_python(difficulty)
            else:
                task = generate_task(category, difficulty, previous_stem=prev)
    except Exception as e:
        return jsonify({"error": f"Task generation failed: {e}"}), 500
    
    task_id = storage.save_task(user_id, task)
    return jsonify({
        "id": task_id, 
        "category": task["category"], 
        "difficulty": task["difficulty"], 
        "stem": task["stem"], 
        "options": task["options"], 
        "grid": task.get("grid", [])
    })


@app.route("/api/task/answer", methods=["POST"])
@login_required
def api_task_answer():
    data = request.get_json() or {}
    try:
        task_id = int(data.get("task_id"))
        user_index = int(data.get("user_index"))
        time_ms = int(data.get("time_ms", 0))
    except (TypeError, ValueError): return jsonify({"error": "Invalid payload"}), 400
    if not (0 <= user_index <= 3): return jsonify({"error": "user_index out of range"}), 400

    task = storage.get_task_by_id(task_id)
    if not task: return jsonify({"error": "Task not found"}), 404

    is_correct = (user_index == task["correct_index"])
    
    # Za matrice NE koristimo LLM, nego direktno pravilo
    if task["category"] == "matrices":
        if is_correct:
            explanation = f"Correct! {task['rule']}"
        else:
            explanation = f"Not quite. {task['rule']} The correct answer was: {task['options'][task['correct_index']]}."
    else:
        try: explanation = explain_answer(task, user_index)
        except Exception as e: explanation = f"(Unavailable: {e})"

    storage.save_attempt(session["user_id"], task_id, task["category"], task["difficulty"], user_index, task["correct_index"], is_correct, time_ms, explanation)
    
    # Ažuriraj kalibraciju ako je aktivna
    cal_result = storage.update_calibration(session["user_id"], task["category"], task["difficulty"], is_correct)
    
    why_wrong = ""
    if not is_correct: why_wrong = task.get("why_wrong", {}).get(str(user_index), "")

    response = {"is_correct": is_correct, "correct_index": task["correct_index"], "rule": task["rule"], "explanation": explanation, "why_wrong": why_wrong}
    
    if cal_result:
        new_level, calibrated = cal_result
        response["calibration"] = {"next_level": new_level, "calibrated": calibrated}
        print(f"[CALIBRATION RESULT] new_level={new_level}, calibrated={calibrated}")
        
        if calibrated:
            # UVIJEK vrati sve kalibracije
            all_cals = storage.get_all_calibrations(session["user_id"])
            all_done = all(c["calibrated"] for c in all_cals.values())
            
            response["calibration_complete"] = {
                "category": task["category"],
                "level": new_level,
                "all_calibrations": all_cals,
                "all_done": all_done
            }
            print(f"[CALIBRATION COMPLETE] category={task['category']} level={new_level} all_done={all_done}")
            print(f"[CALIBRATION COMPLETE] all_calibrations={all_cals}")
    
    return jsonify(response)

@app.route("/api/progress")
@login_required
def api_progress():
    uid = session["user_id"]
    raw_progress = storage.get_progress(uid)
    progress_dict = {p["category_slug"]: p for p in raw_progress}
    
    categories = ["sequences", "analogies", "matrices"]
    enhanced_progress = []
    for cat in categories:
        lvl = storage.get_adaptive_difficulty(uid, cat)
        if cat in progress_dict:
            p = progress_dict[cat]
            p["level"] = lvl
            enhanced_progress.append(p)
        else:
            enhanced_progress.append({"category_slug": cat, "total": 0, "correct": 0, "avg_time": 0, "level": lvl})
    
    total_attempts = storage.get_total_attempts(uid)
    
    # IQ: None ako nema pokušaja
    if total_attempts == 0:
        overall_iq = None
    else:
        avg_level = sum(p.get("level", 1) for p in enhanced_progress) / len(enhanced_progress)
        level_to_iq = {1: 85, 2: 90, 3: 95, 4: 100, 5: 105, 6: 110, 7: 115, 8: 122, 9: 132, 10: 140}
        base_iq = level_to_iq.get(round(avg_level), 100)
        
        with storage.get_conn() as conn:
            recent = conn.execute("SELECT is_correct FROM pokusaji WHERE user_id = ? ORDER BY id DESC LIMIT 20", (uid,)).fetchall()
        recent_accuracy = sum(1 for r in recent if r["is_correct"]) / len(recent) if recent else 0.5
        overall_iq = round(max(70, min(145, base_iq + (recent_accuracy - 0.5) * 30)))
    
    best_test = storage.get_best_iq_test(uid)
    return jsonify({
        "progress": enhanced_progress,
        "days_practiced": storage.get_days_practiced(uid),
        "total_attempts": total_attempts,
        "overall_iq": overall_iq,
        "official_iq": best_test["estimated_iq"] if best_test else None
    })

@app.route("/api/test/history")
@login_required
def api_test_history():
    return jsonify({"history": storage.get_test_history(session["user_id"])})

@app.route("/api/test/save", methods=["POST"])
@login_required
def api_test_save():
    data = request.get_json() or {}
    storage.save_iq_test(session["user_id"], data.get("score", 0), data.get("total", 45), data.get("time_ms", 0), data.get("estimated_iq", 100), data.get("task_ids", []), data.get("user_answers", []))
    return jsonify({"ok": True})

@app.route("/api/test/details/<int:test_id>")
@login_required
def api_test_details(test_id):
    with storage.get_conn() as c:
        test = c.execute("SELECT task_ids_json, user_answers_json FROM iq_tests WHERE id = ? AND user_id = ?", (test_id, session["user_id"])).fetchone()
    if not test:
        return jsonify({"error": "Not found"}), 404
    task_ids = json.loads(test["task_ids_json"] or "[]")
    user_answers = json.loads(test["user_answers_json"] or "[]")
    tasks = []
    for i, tid in enumerate(task_ids):
        t = storage.get_task_by_id(tid)
        if t:
            t["user_answer"] = user_answers[i] if i < len(user_answers) else None
            tasks.append(t)
    return jsonify({"tasks": tasks})

@app.route("/api/task/chat", methods=["POST"])
@login_required
def api_task_chat():
    data = request.get_json() or {}
    try:
        task_id = int(data.get("task_id"))
        user_index = int(data.get("user_index", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid payload"}), 400
    
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Empty message"}), 400
    if len(message) > 500:
        return jsonify({"error": "Message too long (max 500 chars)"}), 400
    
    history = data.get("history", [])
    if not isinstance(history, list):
        history = []
    history = history[-10:]  # Limit to last 10 messages
    
    task = storage.get_task_by_id(task_id)
    if not task:
        return jsonify({"error": "Task not found"}), 404
    
    is_correct_debug = "Yes" if user_index == task["correct_index"] else "No"
    print(f"[CHAT DEBUG] task_id={task_id} | user_index={user_index} | correct_index={task['correct_index']} | is_correct={is_correct_debug}")
    
    try:
        from coach_agent import chat_about_task
        response = chat_about_task(task, user_index, message, history)
    except Exception as e:
        print(f"Chat error: {e}")
        return jsonify({"error": "Chat service unavailable"}), 500
    
    return jsonify({"response": response})


@app.route("/api/calibration/start", methods=["POST"])
@login_required
def api_calibration_start():
    data = request.get_json() or {}
    category = data.get("category", "sequences")
    starting_level = int(data.get("starting_level", 5))
    starting_level = max(1, min(10, starting_level))
    if category not in ("sequences", "analogies", "matrices"):
        return jsonify({"error": "Invalid category"}), 400
    storage.start_calibration_clean(session["user_id"], category, starting_level)
    return jsonify({"ok": True, "category": category, "starting_level": starting_level})

@app.route("/api/calibration/status")
@login_required
def api_calibration_status():
    cals = storage.get_all_calibrations(session["user_id"])
    all_done = all(c["calibrated"] for c in cals.values())
    return jsonify({"calibrations": cals, "all_done": all_done})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

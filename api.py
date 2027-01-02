import math
import os
import json
import re
import secrets
import sqlite3
import time
import hashlib
import threading
import urllib.request
import urllib.error
from functools import wraps
from urllib.parse import urlparse
from dotenv import load_dotenv
from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, session, url_for
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
load_dotenv()

import storage
import admin_stats
from coach_agent import explain_answer, generate_task
from practice_pages import get_hub as get_practice_hub, get_practice_page, HUB_ORDER as PRACTICE_SLUGS
from numfmt import fmt_numbers, fmt_task

app = Flask(__name__)

_secret_key = os.getenv("SECRET_KEY")
if not _secret_key:
    raise RuntimeError("SECRET_KEY is not set. Add a random SECRET_KEY to your .env file.")
app.secret_key = _secret_key
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
# Set SESSION_COOKIE_SECURE=1 in production (HTTPS only). Keep it 0 for local http testing.
app.config["SESSION_COOKIE_SECURE"] = os.getenv("SESSION_COOKIE_SECURE", "0") == "1"

if os.getenv("TRUST_PROXY", "0") == "1":
    # Render/Railway/Fly salju X-Forwarded-Proto; bez ovoga Flask misli da je veza http
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

storage.init_db()
storage.seed_db()
try:
    _bk = storage.maybe_daily_backup()
    if _bk:
        print(f"[BACKUP] daily snapshot: {_bk}")
except Exception as _e:
    print("[BACKUP] daily snapshot failed:", _e)

# IQ test definition: number of questions, max score, reference mean/SD and time limit.
# The score is the sum of the difficulty levels of correctly answered questions.
# Mean/SD are fitted to the 10-level ladder (L1~85, L4~100, L7~115, L10~140): a simulated taker
# who solves everything below level T and ~50% at T gets quick mean 28 (sd 23) / full mean 54 (sd 47)
# and lands on the same IQ label as T (L4 -> 100, L7 -> 115, L10 -> ~140).
IQ_TEST_MODES = {
    "quick": {"questions": 15, "max_score": 105, "mean": 28.0, "sd": 23.0, "time_limit_ms": 900_000},
    "full": {"questions": 30, "max_score": 210, "mean": 54.0, "sd": 47.0, "time_limit_ms": 1_800_000},
}

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"): return jsonify({"error": "auth_required"}), 401
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


def not_guest(f):
    """Gost (bez racuna) smije samo rjesavati IQ test; ostalo trazi registraciju."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if session.get("guest"):
            return jsonify({"error": "signup_required", "message": "Create a free account to use this feature."}), 403
        return f(*args, **kwargs)
    return wrapper


# ---------- guest quick test (bez registracije) ----------
_guest_hits = {}
_guest_lock = threading.Lock()


def _guest_allowed(ip, limit=12, window=3600):
    """Rate limit za stvaranje gostujucih sesija po IP adresi (sprijecava bottanje)."""
    now = time.time()
    with _guest_lock:
        arr = [t for t in _guest_hits.get(ip, []) if now - t < window]
        if len(arr) >= limit:
            _guest_hits[ip] = arr
            return False
        arr.append(now)
        _guest_hits[ip] = arr
        return True

@app.before_request
def _canonical_www_redirect():
    """www.pallasiq.com -> pallasiq.com (301), da posjeti i refereri ne budu dupli."""
    host = (request.host or "").lower()
    if host.startswith("www."):
        qs = request.query_string.decode("utf-8", "ignore")
        target = "https://" + host[4:] + request.path + (("?" + qs) if qs else "")
        return redirect(target, code=301)
    return None


@app.route("/health")
def health(): return jsonify({"status": "ok"})

def _site_url():
    """Javni base URL za canonical/OG/sitemap (SITE_URL env ili domena zahtjeva)."""
    return (os.getenv("SITE_URL") or request.url_root).rstrip("/")


def _play_url():
    """Google Play link. Prazno = linkovi se ne prikazuju dok aplikacija nije objavljena na Playu."""
    return (os.getenv("PLAY_STORE_URL") or "").strip()


def _admin_emails():
    return {e.strip().lower() for e in (os.getenv("ADMIN_EMAILS") or "").split(",") if e.strip()}


def _is_admin():
    """Admin je samo prijavljeni korisnik ciji je e-mail u ADMIN_EMAILS (prazno = dashboard ugasen)."""
    uid = session.get("user_id")
    if not uid:
        return False
    u = storage.get_user_by_id(uid)
    return bool(u and u["email"].lower() in _admin_emails())


def _int_env(name, default):
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _pro_price():
    return os.getenv("PRO_PRICE_EUR", "2.99")


def _percentile_min_show():
    """Percentil i rang se prikazuju samo ako je percentil >= ovog praga (default 50 = bolji od pola).
    Ispod praga se ne prikazuju nista - da se korisnika ne demotivira."""
    return max(1, min(99, _int_env("IQ_PERCENTILE_MIN_SHOW", 50)))


def _visible_iq_stats(estimated_iq, exclude_test_id=None):
    """Kao storage.get_iq_stats, ali vraca percentile/rank None ako je percentil ispod praga za prikaz."""
    stats = storage.get_iq_stats(estimated_iq, exclude_test_id=exclude_test_id)
    if stats["percentile"] is not None and stats["percentile"] < _percentile_min_show():
        return {"percentile": None, "rank": None, "total": stats["total"]}
    return stats


def _billing_enabled():
    """Naplata (Google Play Billing) je ukljucena tek kad je BILLING_ENABLED=1.
    Dok je iskljucena, nema paywalla ni Pro poruka: sve je otvoreno i besplatno, a /pro samo skuplja interes."""
    return os.getenv("BILLING_ENABLED", "0").strip().lower() in ("1", "true", "yes", "on")


PRO_LIMITS = {"practice_per_day": None, "chat_per_day": None, "tests_per_day": None, "full_test": True, "unlimited": True}


def _free_limits():
    return {
        "practice_per_day": _int_env("FREE_PRACTICE_PER_DAY", 15),
        "chat_per_day": _int_env("FREE_CHAT_PER_DAY", 5),
        "tests_per_day": _int_env("FREE_TESTS_PER_DAY", 1),
        "full_test": False,
        "unlimited": False,
    }


def _plan_info(uid):
    """Plan, limitu i potrosnja korisnika za danas (UTC)."""
    p = storage.get_user_plan(uid)
    billing = _billing_enabled()
    # Dok naplata nije spojena (BILLING_ENABLED != 1), nema paywalla: sve je otvoreno, nema Pro poruka.
    limits = PRO_LIMITS if (p["is_pro"] or not billing) else _free_limits()
    usage = {
        "practice_today": storage.count_today("pokusaji", uid),
        "tests_today": storage.count_today("iq_tests", uid),
        "chat_today": storage.get_usage_today(uid, "chat"),
    }
    return {
        "plan": p["plan"],
        "is_pro": p["is_pro"],
        "pro_expires_at": p.get("pro_expires_at"),
        "billing_enabled": billing,
        "paywall": billing and not p["is_pro"],
        "limits": limits,
        "usage": usage,
        "pro_price_eur": _pro_price(),
        "play_url": _play_url(),
    }


def _plan_blocked(uid, metric):
    """Vrati (error, message, plan) ako je dnevni limit za free korisnika dostignut, inace None."""
    if not _billing_enabled():
        return None
    plan = _plan_info(uid)
    if plan["is_pro"]:
        return None
    lim = plan["limits"].get(metric)
    if lim is None:
        return None
    key = {"practice_per_day": "practice_today", "chat_per_day": "chat_today", "tests_per_day": "tests_today"}.get(metric)
    if key and plan["usage"].get(key, 0) >= lim:
        messages = {
            "practice_per_day": f"You reached today's free practice limit ({lim} tasks per day). PALLAS Pro gives you unlimited practice.",
            "chat_per_day": f"You used all {lim} free AI Coach messages for today. PALLAS Pro gives you unlimited coaching.",
            "tests_per_day": f"You already took today's free IQ test. Come back tomorrow, or go Pro for unlimited tests.",
        }
        codes = {"practice_per_day": "daily_practice_limit", "chat_per_day": "daily_chat_limit", "tests_per_day": "daily_test_limit"}
        return {"error": codes.get(metric, "daily_limit"), "message": messages.get(metric, "Daily free limit reached."), "plan": plan}
    return None


def _adsense_client():
    return (os.getenv("ADSENSE_CLIENT") or "").strip()


def _adsense_slot(name):
    return (os.getenv("ADSENSE_SLOT_" + name.upper()) or "").strip()


def _ads_context():
    """Varijable za predloske (AdSense se ukljucuje samo ako su env varijable postavljene)."""
    client = _adsense_client()
    return {
        "adsense_client": client,
        "adsense_slot_banner": _adsense_slot("banner") if client else "",
        "adsense_slot_inline": _adsense_slot("inline") if client else "",
    }


_BOT_RE = re.compile(r"bot|crawler|crawl|spider|slurp|bingpreview|headless|curl|wget|python-requests|httpx|httpclient|okhttp|go-http-client|node-fetch|axios|undici|facebookexternalhit|facebookexternalua|whatsapp|telegram|chatgpt-user|claude-user|anthropic|openai|perplexity|phantomjs|lighthouse|pagespeed|gtmetrix|pingdom|uptimerobot|statuscake|datadog|feedfetcher|validator|w3c", re.I)


def _is_bot_ua():
    """True za crawlere/botove/link-preview agente (ili prazan UA) - ne smiju stvarati guest racune ni brojati posjete."""
    ua = request.headers.get("User-Agent", "")
    return (not ua) or bool(_BOT_RE.search(ua))


def _log_landing_view():
    """Agregirano pracenje posjeta landingu (bez kolacica) radi funnel izvjestaja."""
    if session.get("_landed"):
        return  # jedna posjeta po sesiji (bez duplog brojanja /test -> / -> landing)
    if _is_bot_ua():
        return
    source = (request.args.get("utm_source") or "").strip()
    if not source:
        ref = request.headers.get("Referer", "")
        host = urlparse(ref).netloc.lower() if ref else ""
        source = host if host and host != request.host.lower() else "direct"
    try:
        storage.log_landing_view(source[:60])
        session["_landed"] = 1
    except Exception as e:
        print("[LANDING VIEW] log failed:", e)


@app.route("/")
def index():
    # Neprijavljeni posjetitelji vide javni landing (SEO/OG + CTA na registraciju)
    if "user_id" not in session:
        _log_landing_view()
        return render_template("landing.html", site_url=_site_url())
    return render_template("index.html", play_url=_play_url(), is_admin=_is_admin(), guest=bool(session.get("guest")), **_ads_context())


@app.route("/test")
def guest_test():
    """Gostuji quick IQ test: bez registracije, rezultat odmah; cuvanje rezultata trazi racun.

    Guest racun se NE stvara ovdje: crawleri/link-preview agenti bez JS-a bi stalno ulazili u
    'gost otvorio /test'. Stvara se tek kad stranica ucita JS i pozove POST /api/guest/start.
    """
    if "user_id" in session:
        return redirect("/")
    if _is_bot_ua():
        return redirect("/")
    # Evidentiraj posjetu odmah (utm_source iz linkova kao /test?utm_source=reddit inace bi se
    # izgubio na redirectu i posjeta bi pala u 'direct'); _landed flag sprecava duplo brojanje na '/'. 
    _log_landing_view()
    return render_template("guest_start.html")


@app.route("/api/guest/start", methods=["POST"])
def api_guest_start():
    """Stvara guest sesiju (zove je JS sa stranice /test) i vraca kamo dalje (redirect)."""
    if "user_id" in session:
        return jsonify({"ok": True, "redirect": "/"})
    if _is_bot_ua():
        return jsonify({"ok": False, "error": "bot", "redirect": "/"}), 403
    ip = (request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or request.remote_addr or "?")
    if not _guest_allowed(ip):
        return jsonify({"ok": False, "error": "rate_limited", "redirect": "/register"}), 429
    email = "guest+%s@%s" % (secrets.token_hex(8), storage.GUEST_EMAIL_DOMAIN)
    uid = storage.create_user(email, generate_password_hash(secrets.token_hex(16)))
    if uid is None:
        return jsonify({"ok": False, "error": "create_failed", "redirect": "/register"}), 500
    session["user_id"] = uid
    session["guest"] = True
    return jsonify({"ok": True, "redirect": "/"})


@app.route("/api/guest/claim", methods=["POST"])
@login_required
def api_guest_claim():
    """Gost upise email + lozinku i njegov (vec rijeseni) test postaje njegov racun."""
    if not session.get("guest"):
        return jsonify({"error": "not_guest"}), 400
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or "@" not in email or len(password) < 6:
        return jsonify({"error": "Email and password (min 6) required"}), 400
    uid = session["user_id"]
    if not storage.upgrade_guest_user(uid, email, generate_password_hash(password)):
        return jsonify({"error": "Email already registered"}), 409
    session.pop("guest", None)
    return jsonify({"ok": True})


@app.route("/get")
def get_app():
    """Link iz videa ("Get PALLAS"): Play gumb kad je listing ziv, inace uputa za instalaciju kao PWA."""
    if "user_id" not in session:
        _log_landing_view()
    return render_template("get.html", site_url=_site_url(), play_url=_play_url(), logged_in=("user_id" in session))


@app.route("/robots.txt")
def robots_txt():
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /api/\n"
        "Disallow: /account\n"
        "\n"
        f"Sitemap: {_site_url()}/sitemap.xml\n"
    )
    return app.response_class(body, mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap_xml():
    base = _site_url()
    pages = [("/", "1.0", "weekly"), ("/practice", "0.8", "monthly")]
    pages += [(f"/practice/{slug}", "0.8", "monthly") for slug in PRACTICE_SLUGS]
    pages += [("/register", "0.6", "monthly"), ("/login", "0.5", "monthly"), ("/privacy", "0.3", "yearly")]
    urls = "".join(
        f"<url><loc>{base}{path}</loc><changefreq>{freq}</changefreq><priority>{prio}</priority></url>"
        for path, prio, freq in pages
    )
    xml = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + "</urlset>"
    return app.response_class(xml, mimetype="application/xml")


@app.route("/llms.txt")
def llms_txt():
    """Kratki sazetak appa za AI asistente / AI pretrage (llmstxt.org)."""
    base = _site_url()
    hub = get_practice_hub()
    lines = [
        "# PALLAS - Adaptive IQ Test & Brain Trainer",
        "",
        "> PALLAS is a free adaptive IQ test and cognitive trainer. It gives an estimated IQ score in a 15-question,",
        "> 15-minute Quick test (or a 30-question Full test) and trains five cognitive skills across 10 difficulty levels.",
        "> Every answer is explained, and an AI Coach can explain mistakes in plain words.",
        "",
        "Key facts:",
        "- Free to start. No account is needed to take the free Quick IQ test: %s/test" % base,
        "- Results are an estimated IQ for entertainment and personal development - not a clinical or certified intelligence test.",
        "- 5 skills: number sequences, verbal analogies, matrix reasoning, working memory, processing speed.",
        "- 1,500+ questions, 10 adaptive levels; difficulty rises after a correct answer and drops after a mistake.",
        "- Optional PALLAS Pro removes ads and daily limits.",
        "- Runs in the browser on phone and desktop; installable as a progressive web app (PWA). A Google Play app is coming soon.",
        "- Language: English.",
        "",
        "## Main pages",
        "- [Free IQ test - start without signup](%s/test): Quick test (15 questions, 15 min) and Full test (30 questions, 30 min). Shows the estimated IQ, score review and a shareable result page." % base,
        "- [Home](%s/): what PALLAS is, how the test works, FAQ." % base,
        "- [Free practice questions](%s/practice): 10 sample questions per skill with answers and explanations, no account needed." % base,
    ]
    for item in hub:
        lines.append("- [%s](%s/practice/%s): %s" % (item["nav"], base, item["slug"], item["description"]))
    lines += [
        "- [Get PALLAS](%s/get): open in browser or add to home screen." % base,
        "- [PALLAS Pro](%s/pro): pricing of the ad-free plan." % base,
        "- [Privacy policy](%s/privacy)" % base,
        "- [Account deletion](%s/account)" % base,
        "",
        "## Optional",
        "- [Full text version](%s/llms-full.txt): complete FAQ and all practice questions with answers and explanations." % base,
        "",
    ]
    return app.response_class("\n".join(lines), mimetype="text/plain")


@app.route("/llms-full.txt")
def llms_full_txt():
    """Puni tekstualni sadrzaj za AI asistente: opis, FAQ i sva practice pitanja s odgovorima i objasnjenjima."""
    base = _site_url()
    out = [
        "# PALLAS - Adaptive IQ Test & Brain Trainer (full text)",
        "",
        "PALLAS is a free adaptive IQ test and cognitive trainer that explains every answer. ",
        "It measures an estimated IQ with an adaptive test and trains the five core skills behind fluid intelligence:",
        "number sequences, verbal analogies, matrix reasoning, working memory and processing speed.",
        "Questions adapt to the user: difficulty rises after a correct answer and drops after a mistake.",
        "There are 1,500+ questions across 10 difficulty levels, and each skill can be mastered by reaching Level 10",
        "and answering three Level 10 questions correctly in a row in free practice.",
        "",
        "Free IQ test (no account needed): %s/test - Quick test: 15 questions, 15 minutes. Full test: 30 questions, 30 minutes." % base,
        "An account is optional; it saves the score, test history and progress.",
        "",
        "PALLAS gives an estimated IQ score for entertainment and personal development. It is not a clinical or certified intelligence test.",
        "",
        "## Frequently asked questions",
        "",
        "Q: Is PALLAS an official IQ test?",
        "A: No. PALLAS gives an estimated IQ score based on an adaptive test. It is a cognitive training and self-assessment tool for entertainment and personal development - not a clinical or certified intelligence test.",
        "",
        "Q: Is it free? Are there ads?",
        "A: The core IQ test and daily practice are free. Free users may see ads; PALLAS Pro removes all ads and daily limits. You can start the free test right away without an account and create one afterwards only if you want to save your score and track progress.",
        "",
        "Q: How long does the test take?",
        "A: The Quick test has 15 questions and a 15-minute time limit. The Full test has 30 questions and 30 minutes.",
        "",
        "Q: How does the AI Coach work?",
        "A: After answering a question you can ask the AI Coach to explain why an answer was wrong, to simplify the explanation or to show a similar example.",
        "",
        "Q: Can I use it on my phone?",
        "A: Yes. PALLAS is a progressive web app - open the site in the phone browser and add it to the home screen. A Google Play app is coming soon.",
        "",
        "Q: How do I delete my account and data?",
        "A: In the app open Account and confirm deletion with your password. Account, answers, progress and test history are deleted permanently.",
        "",
    ]
    for item in get_practice_hub():
        page = get_practice_page(item["slug"])
        if not page:
            continue
        out.append("## %s" % page["cfg"]["h1"])
        out.append("")
        out.append(page["cfg"]["description"])
        out.append("")
        out.append("URL: %s/practice/%s" % (base, item["slug"]))
        out.append("")
        for q in page["questions"]:
            ans = q.get("answer_letter") or ""
            if q.get("answer_text"):
                ans += " (%s)" % q["answer_text"]
            out.append("Q%d (Level %s): %s" % (int(q["n"]), q.get("level"), q.get("stem")))
            out.append("Correct answer: %s" % ans)
            out.append("Explanation: %s" % (q.get("rule") or ""))
            out.append("")
    return app.response_class("\n".join(out), mimetype="text/plain")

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
    if request.method == "GET": return render_template("login.html", reset_done=("reset" in request.args))
    data = request.get_json(silent=True) or request.form
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    user = storage.get_user_by_email(email)
    if not user or not check_password_hash(user["password_hash"], password): return jsonify({"error": "Invalid credentials"}), 401
    session["user_id"] = user["id"]
    return jsonify({"ok": True})


# ---------- password reset (forgot password) ----------
_pw_reset_last = {}
_pw_reset_lock = threading.Lock()

def _pw_max_age():
    try:
        return max(300, int(os.getenv("PW_RESET_MAX_AGE", "3600")))
    except ValueError:
        return 3600

def _pw_serializer():
    return URLSafeTimedSerializer(app.secret_key, salt="pallas-pw-reset")

def _pw_fragment(user):
    return hashlib.sha256((user["password_hash"] or "").encode("utf-8")).hexdigest()[:16]

def _make_reset_token(user):
    return _pw_serializer().dumps({"uid": user["id"], "f": _pw_fragment(user)})

def _check_reset_token(token):
    """Vrati (user, None) ili (None, 'expired'|'invalid'). Token vrijedi nakon promjene lozinke? Ne - fragment hash-a ga ponistava."""
    try:
        data = _pw_serializer().loads(token, max_age=_pw_max_age())
    except SignatureExpired:
        return None, "expired"
    except BadSignature:
        return None, "invalid"
    if not isinstance(data, dict):
        return None, "invalid"
    user = storage.get_user_by_id(data.get("uid"))
    if not user or _pw_fragment(user) != data.get("f"):
        return None, "invalid"
    return user, None

def _pw_reset_allowed(email):
    now = time.time()
    with _pw_reset_lock:
        last = _pw_reset_last.get(email, 0)
        if now - last < 60:
            return False
        _pw_reset_last[email] = now
        return True

def _send_email(to_email, subject, text):
    """Salje e-mail preko Resend API (RESEND_API_KEY) ili SMTP (SMTP_HOST/SMTP_PORT/SMTP_USER/SMTP_PASSWORD/SMTP_FROM).
    Vraca (ok, info). Bez konfiguracije vraca (False, 'not_configured')."""
    key = (os.getenv("RESEND_API_KEY") or "").strip()
    sender = (os.getenv("MAIL_FROM") or "PALLAS <noreply@pallasiq.com>").strip()
    if key:
        try:
            payload = json.dumps({"from": sender, "to": [to_email], "subject": subject, "text": text}).encode("utf-8")
            req = urllib.request.Request(
                "https://api.resend.com/emails", data=payload, method="POST",
                headers={
                    "Authorization": "Bearer " + key,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    # Cloudflare ispred Resendovog API-ja blokira zadani Python-urllib UA (error 1010)
                    "User-Agent": "PALLAS-Mailer/1.0 (+https://pallasiq.com)",
                },
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                print(f"[MAIL] resend to {to_email}: HTTP {resp.status}")
                return True, "resend"
        except urllib.error.HTTPError as e:
            try:
                body = e.read().decode("utf-8", "replace")[:400]
            except Exception:
                body = ""
            print(f"[MAIL] resend failed to {to_email}: HTTP {e.code} {body}")
            return False, f"resend_error:{e.code}:{body}"
        except Exception as e:
            print(f"[MAIL] resend failed to {to_email}: {e}")
            return False, f"resend_error:{e}"
    host = (os.getenv("SMTP_HOST") or "").strip()
    if host:
        try:
            import smtplib
            from email.message import EmailMessage
            from email.utils import parseaddr
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = sender
            msg["To"] = to_email
            msg.set_content(text)
            port = int(os.getenv("SMTP_PORT", "587") or 587)
            from_addr = parseaddr(sender)[1] or sender
            with smtplib.SMTP(host, port, timeout=15) as s:
                if os.getenv("SMTP_STARTTLS", "1") != "0":
                    try:
                        s.starttls()
                    except Exception:
                        pass
                user = os.getenv("SMTP_USER") or ""
                if user:
                    s.login(user, os.getenv("SMTP_PASSWORD") or "")
                s.send_message(msg, from_addr=from_addr, to_addrs=[to_email])
            print(f"[MAIL] smtp to {to_email}")
            return True, "smtp"
        except Exception as e:
            print(f"[MAIL] smtp failed to {to_email}: {e}")
            return False, f"smtp_error:{e}"
    return False, "not_configured"


def _mail_contact():
    return os.getenv("CONTACT_EMAIL", "support@pallasiq.com")


@app.route("/forgot", methods=["GET", "POST"])
def forgot_password():
    generic = "If an account exists for that email, we've sent a password reset link. Check your inbox (and spam)."
    if request.method == "GET":
        return render_template("forgot.html", contact_email=_mail_contact())
    data = request.get_json(silent=True) or request.form
    email = (data.get("email") or "").strip().lower()
    if email:
        user = storage.get_user_by_email(email)
        # rate limit i za postojece i za nepostojece e-mailove (isti odgovor, bez otkrivanja)
        if user and _pw_reset_allowed(email):
            token = _make_reset_token(user)
            link = _site_url() + "/reset/" + token
            text = (
                "Hi,\n\n"
                "We received a request to reset your PALLAS password. Open this link within 1 hour to choose a new one:\n\n"
                f"{link}\n\n"
                "If you didn't request this, you can ignore this email — your password stays unchanged.\n\n"
                "— PALLAS\n"
            )
            ok, info = _send_email(user["email"], "Reset your PALLAS password", text)
            if not ok:
                # bez konfiguriranog slanja: link je u server logu (Render Logs), korisnik onda pise supportu
                print(f"[PASSWORD RESET] mail not sent ({info}); reset link for {email}: {link}")
        elif not user:
            _pw_reset_allowed(email)  # ne otkrivaj postoji li racun
    if request.is_json:
        return jsonify({"ok": True, "message": generic})
    return render_template("forgot.html", message=generic, contact_email=_mail_contact())


@app.route("/reset/<token>", methods=["GET", "POST"])
def reset_password(token):
    user, err = _check_reset_token(token)
    if not user:
        msg = "This reset link is invalid or has expired. Please request a new one."
        if request.is_json:
            return jsonify({"error": "invalid_token", "message": msg}), 400
        return render_template("reset.html", invalid=True, message=msg, contact_email=_mail_contact()), 400
    if request.method == "GET":
        return render_template("reset.html", invalid=False, token=token)
    data = request.get_json(silent=True) or request.form
    pw = data.get("password") or ""
    pw2 = data.get("password2")
    if pw2 is None:
        pw2 = pw
    if len(pw) < 6:
        emsg = "Password must be at least 6 characters."
        if request.is_json:
            return jsonify({"error": emsg}), 400
        return render_template("reset.html", invalid=False, token=token, error=emsg), 400
    if pw != pw2:
        emsg = "Passwords do not match."
        if request.is_json:
            return jsonify({"error": emsg}), 400
        return render_template("reset.html", invalid=False, token=token, error=emsg), 400
    storage.set_password(user["id"], generate_password_hash(pw))
    if request.is_json:
        return jsonify({"ok": True})
    return redirect(url_for("login") + "?reset=1")

@app.route("/logout")
def logout():
    session.clear()
    # odjava vodi na javni landing (za neprijavljene '/' prikazuje landing)
    return redirect(url_for("index"))

@app.route("/api/me")
@login_required
def api_me():
    u = storage.get_user_by_id(session["user_id"])
    return jsonify({"email": u["email"], "total_attempts": storage.get_total_attempts(session["user_id"])})

@app.route("/api/task/new")
@login_required
@not_guest
def api_task_new():
    category = request.args.get("category", "sequences")
    if category not in ("sequences", "analogies", "matrices", "working_memory", "processing_speed"):
        return jsonify({"error": "Unknown category"}), 400
    
    user_id = session["user_id"]
    blocked = _plan_blocked(user_id, "practice_per_day")
    if blocked:
        return jsonify(blocked), 403
    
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
        task = storage.get_bank_task(user_id, category, difficulty)
        if not task:
            if category == "matrices":
                task = storage.generate_matrix_python(difficulty)
            elif category == "working_memory":
                task = storage.generate_working_memory_python(difficulty)
            elif category == "processing_speed":
                task = storage.generate_processing_speed_python(difficulty)
            else:
                task = generate_task(category, difficulty, previous_stem=prev)
    except Exception as e:
        return jsonify({"error": f"Task generation failed: {e}"}), 500
    
    task_id = storage.save_task(user_id, task)
    shown = fmt_task(task)
    payload = {
        "id": task_id, 
        "category": task["category"], 
        "difficulty": task["difficulty"], 
        "stem": shown["stem"], 
        "options": shown["options"], 
        "grid": task.get("grid", [])
    }
    secs = _memory_seconds(task["category"], task["difficulty"])
    if secs:
        payload["memory_seconds"] = secs
    return jsonify(payload)




_SHAPE_WORDS = {"circle": "circle", "square": "square", "triangle": "triangle", "pentagon": "pentagon", "diamond": "diamond", "star": "star", "hexagon": "hexagon", "arrow": "arrow", "drop": "droplet"}


def _pretty_option(token):
    """Pretvori interni token ('star_light', 'triangle_r90_dark') u citljiv tekst."""
    if not isinstance(token, str):
        return str(token)
    parts = token.split("_")
    shape = _SHAPE_WORDS.get(parts[0], parts[0])
    fill = next((p for p in parts[1:] if p in ("light", "dark")), None)
    rotation = next((int(p[1:]) for p in parts[1:] if len(p) > 1 and p.startswith("r") and p[1:].isdigit()), None)
    text = "the " + ((fill + " ") if fill else "") + shape
    if rotation:
        text += f" rotated {rotation}\u00b0"
    return text


def _explain_matrix(task, user_index, is_correct):
    """Generira ljudsko objasnjenje za matrice (bez LLM-a), vjerno pravilu zadatka."""
    rule = task["rule"]
    correct = _pretty_option(task["options"][task["correct_index"]])
    user_choice = _pretty_option(task["options"][user_index])
    grid = task.get("grid")
    if isinstance(grid, list) and grid and isinstance(grid[0], str):
        # Figural series / odd one out: rule vec opisuje pravilo korak po korak
        if is_correct:
            return f"Correct! {rule} The answer is {correct}."
        return f"Not quite. {rule} You chose {user_choice}, but the correct answer is {correct}."

    if "turns its shapes 90" in rule and "Three patterns combine" in rule:
        # L10: tri pravila (Latin + redovi se izmjenjuju + rotacija po redovima)
        if is_correct:
            return (f"Correct! Three rules combine: each shape appears exactly once per row and column, whole rows alternate fill "
                    f"(light, dark, light), and each row rotates its shapes 90 degrees more than the row above (0, 90, 180). The answer is {correct}.")
        return (f"Not quite. Three rules combine: shapes appear once per row and column, whole rows alternate fill (light, dark, light), "
                f"and the rotation grows by 90 degrees from row to row (0, 90, 180). You chose {user_choice}, but the correct answer is {correct}.")
    if "turns its shapes 90" in rule:
        # L9: tri pravila (Latin + sah-ispuna + rotacija po stupcima)
        if is_correct:
            return (f"Correct! Three rules work together: each shape appears exactly once per row and column, the fill alternates like a checkerboard, "
                    f"and each column rotates its shapes 90 degrees more than the previous column (0, 90, 180). The answer is {correct}.")
        return (f"Not quite. Three rules work together: shapes appear once per row and column, the fill alternates like a checkerboard, "
                f"and the rotation grows by 90 degrees from column to column (0, 90, 180). You chose {user_choice}, but the correct answer is {correct}.")
    if "every step to the right or down" in rule:
        # L9: Latin + sah-ispuna + rotacija raste za 90 po redu i po stupcu (0, 90, 180, 270, pa opet 0)
        if is_correct:
            return (f"Correct! Three rules work together: each shape appears exactly once per row and column, the fill alternates like a checkerboard, "
                    f"and every step to the right or down turns the shape 90 degrees clockwise (0, 90, 180, 270, then back to 0). The answer is {correct}.")
        return (f"Not quite. Three rules work together: shapes appear once per row and column, the fill alternates like a checkerboard, "
                f"and every step to the right or down adds 90 degrees of rotation (0, 90, 180, 270, then back to 0). You chose {user_choice}, but the correct answer is {correct}.")
    if "Three patterns combine" in rule and "from one cell to the next (left to right, then top to bottom)" in rule:
        # L10: Latin + cijeli redovi izmjenjuju ispunu + rotacija +90 po celiji u redoslijedu citanja
        if is_correct:
            return (f"Correct! Three rules combine: each shape appears exactly once per row and column, whole rows alternate fill (light, dark, light), "
                    f"and the shape turns 90 degrees clockwise from one cell to the next (left to right, then top to bottom). The answer is {correct}.")
        return (f"Not quite. Three rules combine: shapes appear once per row and column, whole rows alternate fill (light, dark, light), "
                f"and the rotation advances 90 degrees from cell to cell in reading order. You chose {user_choice}, but the correct answer is {correct}.")
    # --- novi tipovi matrica (dodani u banku) ---
    if "Each row has its own shape" in rule:
        if is_correct:
            return (f"Correct! Each row repeats one shape across its three cells, and the fill alternates light and dark like a checkerboard. "
                    f"The missing cell is in the third row, so it takes that row's shape with a light fill: {correct}.")
        return (f"Not quite. Each row repeats one shape across its three cells, and the fill alternates light and dark like a checkerboard. "
                f"You chose {user_choice}, but the cell that fits both rules is {correct}.")
    if "Each column has its own shape" in rule:
        if is_correct:
            return (f"Correct! Each column repeats one shape down its three cells, and the fill alternates light and dark like a checkerboard. "
                    f"The missing cell is in the third column, so it takes that column's shape with a light fill: {correct}.")
        return (f"Not quite. Each column repeats one shape down its three cells, and the fill alternates light and dark like a checkerboard. "
                f"You chose {user_choice}, but the cell that fits both rules is {correct}.")
    if "whole rows alternate fill" in rule:
        if is_correct:
            return (f"Correct! Each shape appears exactly once per row and column, and whole rows alternate fill: light, dark, light. "
                    f"The last row is light, so the answer is {correct}.")
        return (f"Not quite. Each shape appears exactly once per row and column, and whole rows alternate fill: light, dark, light. "
                f"You chose {user_choice}, but the cell that completes both patterns is {correct}.")
    if "whole columns alternate fill" in rule:
        if is_correct:
            return (f"Correct! Each shape appears exactly once per row and column, and whole columns alternate fill: light, dark, light. "
                    f"The third column is light, so the answer is {correct}.")
        return (f"Not quite. Each shape appears exactly once per row and column, and whole columns alternate fill: light, dark, light. "
                f"You chose {user_choice}, but the cell that completes both patterns is {correct}.")
    if "each column turns every shape" in rule:
        if is_correct:
            return (f"Correct! Each shape appears exactly once per row and column, and each column turns every shape 90 degrees more than the column before: "
                    f"0 degrees in the first, 90 in the second and 180 in the third. The answer is {correct}.")
        return (f"Not quite. Shapes must appear once per row and column, and the rotation grows by 90 degrees from column to column (0, 90, 180). "
                f"You chose {user_choice}, but the correct answer is {correct}.")
    if "All cells hold the same shape" in rule:
        if is_correct:
            return (f"Correct! Every cell holds the same shape. It turns 90 degrees clockwise from one cell to the next (left to right, then top to bottom), "
                    f"while the fill alternates in a checkerboard pattern. The answer is {correct}.")
        return (f"Not quite. The shape stays the same in every cell, turns 90 degrees clockwise at each step and the fill alternates like a checkerboard. "
                f"You chose {user_choice}, but the missing cell is {correct}.")
    if "exactly one cell is light" in rule:
        if is_correct:
            return (f"Correct! In each row exactly one cell is light, and it moves one column to the right in every new row. "
                    f"In the third row the light cell is the rightmost one, so the answer is {correct}.")
        return (f"Not quite. In each row exactly one cell is light, moving one column to the right each row (column 1, then 2, then 3). "
                f"You chose {user_choice}, but the answer is {correct}.")
    if "one more dark cell than the row above" in rule:
        if is_correct:
            return (f"Correct! Each row has one more dark cell than the row above, filling from the right: 0 dark cells in the first row, "
                    f"1 in the second row and 2 in the third. The missing cell is dark, so the answer is {correct}.")
        return (f"Not quite. The number of dark cells grows by one per row, filling from the right (0, then 1, then 2). "
                f"You chose {user_choice}, but the correct answer is {correct}.")
    if "Three patterns combine" in rule:
        # Level 9-10: tri nezavisna pravila
        if is_correct:
            return (
                f"Excellent! This matrix uses three independent patterns at once. "
                f"First, each shape (star, triangle, pentagon) appears exactly once in every row and column. "
                f"Second, the rotation angle of each shape follows its own pattern. "
                f"Third, the fill (light or dark) alternates. "
                f"The missing cell must satisfy all three, and the answer is {correct}."
            )
        return (
            f"Not quite. This matrix combines three patterns: "
            f"(1) each shape appears exactly once per row and column, "
            f"(2) each rotation angle follows its own pattern, "
            f"(3) the fill alternates. "
            f"You chose {user_choice} - that fits some of the rules, but not all. "
            f"The correct answer is {correct}, which satisfies all three at once."
        )
    if "Diagonal pattern" in rule or "forming a diagonal" in rule:
        # Level 8: Latin square + dijagonala tamnih polja
        if is_correct:
            return (
                f"Correct! Each shape appears exactly once per row and column. "
                f"In addition, the dark cells line up along a diagonal. "
                f"The missing cell had to complete both patterns, so the answer is {correct}."
            )
        return (
            f"Not quite. This matrix has two patterns: "
            f"first, each shape appears exactly once per row and column; "
            f"second, the dark cells line up along a diagonal. "
            f"You chose {user_choice} - it may match one rule but not both. The correct answer is {correct}."
        )
    if "full column" in rule.lower():
        # Level 7: Latin square + jedan cijeli stupac tamne ispune
        if is_correct:
            return (
                f"Correct! Each shape appears exactly once per row and column. "
                f"Additionally, one whole column has a dark fill across all its cells. "
                f"The answer that satisfies both patterns is {correct}."
            )
        return (
            f"Not quite. Look at two things: each shape appears once per row and column, "
            f"and one whole column has a dark fill. "
            f"You chose {user_choice}, but the cell that fits both patterns is {correct}."
        )
    if "shape stays the same" in rule:
        # Level 5-6: isti oblik, ispuna se izmjenjuje
        if is_correct:
            return (
                f"Correct! Here the shape stays the same in every cell. "
                f"The only thing that changes is the fill, which alternates in a checkerboard pattern. "
                f"So the answer is {correct}."
            )
        return (
            f"Not quite. The shape stays the same throughout this matrix - "
            f"only the fill alternates in a checkerboard pattern (light, dark, light...). "
            f"You chose {user_choice}, but the cell that fits the pattern is {correct}."
        )
    if "keeps the same rotation" in rule:
        # L5: Latin + sah-ispuna + svaki oblik uvijek ima istu rotaciju
        if is_correct:
            return (f"Correct! Each shape appears exactly once per row and column, the fill alternates in a checkerboard pattern, "
                    f"and each shape keeps the same rotation wherever it appears. The answer is {correct}.")
        return (f"Not quite. Shapes appear once per row and column, the fill alternates like a checkerboard, and each shape keeps the same rotation "
                f"wherever it appears. You chose {user_choice}, but the correct answer is {correct}.")
    if "checkerboard" in rule.lower():
        # Level 3-4: Latin square + sachovnica ispune
        if is_correct:
            return (
                f"Correct! This matrix has two rules working together. "
                f"First, each shape (circle, square, triangle, etc.) appears exactly once in every row and every column. "
                f"Second, the fill alternates light and dark in a checkerboard pattern. "
                f"The missing cell must satisfy both, so the answer is {correct}."
            )
        return (
            f"Not quite. Two rules are at play here: "
            f"each shape appears exactly once per row and column, "
            f"and the fill alternates in a checkerboard pattern. "
            f"You chose {user_choice} - it fits part of the pattern, but the cell that completes both is {correct}."
        )
    if "each shape appears exactly once" in rule.lower():
        # Level 1-2: samo oblici (Latin square), ispuna nije dio pravila
        if is_correct:
            return (
                f"Correct! Each shape appears exactly once in every row and every column. "
                f"The missing shape is the one not yet used in its row and column, so the answer is {correct}."
            )
        return (
            f"Not quite. Each shape appears exactly once in every row and every column. "
            f"You chose {user_choice}, but the shape missing from the last row and column is {correct}."
        )
    # Rezerva: vjerno prenesi pravilo zadatka umjesto pogresne pretpostavke
    if is_correct:
        return f"Correct! {rule} The answer is {correct}."
    return f"Not quite. {rule} You chose {user_choice}, but the correct answer is {correct}."


@app.route("/api/task/answer", methods=["POST"])
@login_required
@not_guest
def api_task_answer():
    data = request.get_json() or {}
    try:
        task_id = int(data.get("task_id"))
        user_index = int(data.get("user_index"))
        time_ms = int(data.get("time_ms", 0))
    except (TypeError, ValueError): return jsonify({"error": "Invalid payload"}), 400
    if not (-1 <= user_index <= 3): return jsonify({"error": "user_index out of range"}), 400

    task = storage.get_task_by_id(task_id)
    if not task: return jsonify({"error": "Task not found"}), 404
    if storage.get_active_run_for_task(task_id, session["user_id"]):
        return jsonify({"error": "This task is locked because it is part of an active IQ test."}), 409

    is_correct = (user_index == task["correct_index"]) if user_index >= 0 else False
    is_test = bool(data.get("is_test", False))
    if not is_test:
        blocked = _plan_blocked(session["user_id"], "practice_per_day")
        if blocked:
            return jsonify(blocked), 403
    
    # Za matrice NE koristimo LLM, nego direktno pravilo
    shown = fmt_task(task)
    if user_index == -1:
        explanation = f"Time ran out! The correct answer was: {shown['options'][shown['correct_index']]}. {shown['rule']}"
    elif is_test:
        # U test modu se objasnjenje ne prikazuje (pregled koristi pravilo) -> bez LLM poziva
        explanation = shown["rule"]
    elif task["category"] == "matrices":
        try:
            explanation = _explain_matrix(shown, user_index, is_correct)
        except Exception:
            if is_correct:
                explanation = f"Correct! {shown['rule']}"
            else:
                explanation = f"Not quite. {shown['rule']} The correct answer was: {shown['options'][shown['correct_index']]}."
    elif task["category"] in ("working_memory", "processing_speed"):
        if is_correct:
            explanation = f"Correct! {shown['rule']}"
        else:
            explanation = f"Not quite. {shown['rule']} The correct answer was: {shown['options'][shown['correct_index']]}."
    else:
        try: explanation = fmt_numbers(explain_answer(shown, user_index))
        except Exception as e: explanation = f"(Unavailable: {e})"

    cal_result = None
    
    if not is_test:
        storage.save_attempt(session["user_id"], task_id, task["category"], task["difficulty"], user_index, task["correct_index"], is_correct, time_ms, explanation)
        storage.mark_activity(session["user_id"])
        # Ažuriraj kalibraciju samo za praksu
        cal_result = storage.update_calibration(session["user_id"], task["category"], task["difficulty"], is_correct)
    
    why_wrong = ""
    if not is_correct: why_wrong = shown.get("why_wrong", {}).get(str(user_index), "")

    response = {"is_correct": is_correct, "correct_index": task["correct_index"], "rule": shown["rule"], "explanation": explanation, "why_wrong": why_wrong}
    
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
    
    # MASTERY: 3 correct in a row at Level 10 (free practice only, not tests/calibration)
    if not is_test and cal_result is None and task["difficulty"] == 10 and is_correct:
        mastery = storage.check_and_mark_mastery(session["user_id"], task["category"])
        if mastery:
            response["level_mastered"] = mastery
            print(f"[MASTERY] {task['category']} Level 10 MASTERED!")
    
    return jsonify(response)

@app.route("/api/progress")
@login_required
def api_progress():
    uid = session["user_id"]
    raw_progress = storage.get_progress(uid)
    progress_dict = {p["category_slug"]: p for p in raw_progress}
    
    categories = ["sequences", "analogies", "matrices", "working_memory", "processing_speed"]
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
        level_to_iq = {1: 85, 2: 90, 3: 95, 4: 100, 5: 105, 6: 110, 7: 115, 8: 120, 9: 130, 10: 140}
        base_iq = level_to_iq.get(round(avg_level), 100)
        
        with storage.get_conn() as conn:
            recent = conn.execute("SELECT is_correct FROM pokusaji WHERE user_id = ? ORDER BY id DESC LIMIT 20", (uid,)).fetchall()
        recent_accuracy = sum(1 for r in recent if r["is_correct"]) / len(recent) if recent else 0.5
        overall_iq = round(max(70, min(145, base_iq + (recent_accuracy - 0.5) * 30)))
    
    best_test = storage.get_best_iq_test(uid)
    streak = storage.get_streak(uid)
    goal_target = max(1, _int_env("DAILY_GOAL", 10))
    goal_done = storage.count_today("pokusaji", uid)
    return jsonify({
        "progress": enhanced_progress,
        "days_practiced": storage.get_days_practiced(uid),
        "total_attempts": total_attempts,
        "overall_iq": overall_iq,
        "official_iq": best_test["estimated_iq"] if best_test else None,
        "mastered": storage.get_mastered_levels(uid),
        "daily": {
            "streak": streak["current"],
            "active_today": streak["active_today"],
            "best_streak": streak["best"],
            "goal_target": goal_target,
            "goal_done": goal_done,
            "goal_reached": goal_done >= goal_target,
        },
    })

def _today_utc():
    with storage.get_conn() as c:
        return c.execute("SELECT date('now')").fetchone()[0]


def _daily_payload(uid):
    """Dnevno pitanje za danas + je li korisnik vec odgovorio (odgovor se ne otkriva prije odgovora)."""
    day = _today_utc()
    row = storage.get_daily_question_row(day)
    if not row:
        return None
    opts = json.loads(row["options_json"])
    task = {"category": row["category_slug"], "difficulty": row["difficulty"], "stem": row["stem"],
            "options": opts, "grid": json.loads(row["grid_json"] or "[]")}
    shown = fmt_task(task)
    payload = {
        "day": day,
        "question": {"category": row["category_slug"], "difficulty": row["difficulty"], "stem": shown["stem"],
                     "options": shown["options"], "grid": task["grid"]},
        "answered": None,
    }
    ans = storage.get_daily_answer(uid, day)
    if ans and ans["question_id"] == row["id"]:
        is_corr = bool(ans["is_correct"])
        rule_txt = fmt_numbers(row["rule"])
        payload["answered"] = {
            "user_index": ans["user_index"],
            "is_correct": is_corr,
            "correct_index": row["correct_index"],
            "rule": rule_txt,
            "explanation": (f"Correct! {rule_txt}" if is_corr else f"Not quite. {rule_txt} The correct answer was: {shown['options'][row['correct_index']]}."),
        }
    return payload


@app.route("/api/daily")
@login_required
@not_guest
def api_daily():
    payload = _daily_payload(session["user_id"])
    if not payload:
        return jsonify({"error": "No daily question available"}), 404
    return jsonify(payload)


@app.route("/api/daily/answer", methods=["POST"])
@login_required
@not_guest
def api_daily_answer():
    uid = session["user_id"]
    data = request.get_json(silent=True) or {}
    try:
        user_index = int(data.get("user_index"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid payload"}), 400
    if not (0 <= user_index <= 3):
        return jsonify({"error": "user_index out of range"}), 400
    day = _today_utc()
    row = storage.get_daily_question_row(day)
    if not row:
        return jsonify({"error": "No daily question available"}), 404
    existing = storage.get_daily_answer(uid, day)
    if existing and existing["question_id"] == row["id"]:
        return jsonify({"error": "already_answered", "daily": _daily_payload(uid)}), 409
    is_correct = (user_index == row["correct_index"])
    storage.save_daily_answer(uid, day, row["id"], user_index, is_correct)
    storage.mark_activity(uid)
    payload = _daily_payload(uid)
    payload["streak"] = storage.get_streak(uid)
    return jsonify(payload)


@app.route("/api/test/history")
@login_required
def api_test_history():
    return jsonify({"history": storage.get_test_history(session["user_id"])})

def _generate_and_save_task(user_id, category, difficulty):
    """Generiraj zadatak (banka -> lokalni generator -> LLM) i spremi ga."""
    prev = storage.get_last_stem(user_id, category)
    task = storage.get_bank_task(user_id, category, difficulty)
    if not task:
        if category == "matrices":
            task = storage.generate_matrix_python(difficulty)
        elif category == "working_memory":
            task = storage.generate_working_memory_python(difficulty)
        elif category == "processing_speed":
            task = storage.generate_processing_speed_python(difficulty)
        else:
            task = generate_task(category, difficulty, previous_stem=prev)
    task_id = storage.save_task(user_id, task)
    return task_id, task


def _memory_seconds(category, difficulty):
    """Vrijeme za pamcenje niza u radnoj memoriji (pametno se produzi s razinom)."""
    if category != "working_memory":
        return None
    if difficulty <= 3:
        return 4
    if difficulty <= 7:
        return 5
    if difficulty <= 9:
        return 6
    return 7


def _task_payload(task_id, task, index=None, total=None):
    shown = fmt_task(task)
    payload = {
        "id": task_id,
        "category": task["category"],
        "difficulty": task["difficulty"],
        "stem": shown["stem"],
        "options": shown["options"],
        "grid": task.get("grid", []),
    }
    secs = _memory_seconds(task["category"], task["difficulty"])
    if secs:
        payload["memory_seconds"] = secs
    if index is not None:
        payload["index"] = index
        payload["total"] = total
    return payload


def _get_own_run(run_id):
    run = storage.get_test_run(run_id) if run_id else None
    if not run or run["user_id"] != session.get("user_id"):
        return None
    return run


def _finalize_test_run(run_id):
    """Zatvori aktivni test run i izracunaj rezultat iskljucivo iz odgovora zapisanih na serveru."""
    run = storage.get_test_run(run_id)
    cfg = IQ_TEST_MODES[run["mode"]]
    rows = storage.get_run_tasks(run_id)
    answered = [r for r in rows if r["user_index"] is not None]

    if not storage.finish_test_run(run_id, "completed"):
        raise RuntimeError("Test run is no longer active")

    score = sum(r["difficulty"] for r in answered if r["is_correct"])
    score = max(0, min(cfg["max_score"], score))

    elapsed_ms = min(cfg["time_limit_ms"], storage.get_test_run_elapsed_ms(run_id))
    z = (score - cfg["mean"]) / cfg["sd"]
    iq_raw = max(70.0, min(145.0, 100.0 + z * 15.0))
    estimated_iq = int(math.floor(iq_raw + 0.5))
    if score <= 0:
        estimated_iq = 70  # nista tocno = pod ljestvice (linearna skala bi inace dala ~82)

    task_ids = [r["task_id"] for r in answered]
    user_answers = [r["user_index"] for r in answered]
    test_id = storage.save_iq_test(run["user_id"], score, cfg["max_score"], elapsed_ms, estimated_iq, task_ids, user_answers)
    storage.mark_activity(run["user_id"])
    stats = _visible_iq_stats(estimated_iq, exclude_test_id=test_id)
    # razrada po vjestinama (prikaz na ekranu rezultata)
    by_cat = {}
    for r in answered:
        slug = r.get("category_slug") or "other"
        d = by_cat.setdefault(slug, {"category": slug, "correct": 0, "total": 0})
        d["total"] += 1
        if r.get("is_correct"):
            d["correct"] += 1
    _order = ["sequences", "analogies", "matrices", "working_memory", "processing_speed"]
    by_category = [by_cat[c] for c in _order if c in by_cat] + [v for k, v in by_cat.items() if k not in _order]
    # priblizni raspon pouzdanosti (SEM ~ 8 bodova na ljestvici 15 SD)
    iq_low = max(70, estimated_iq - 8)
    iq_high = min(145, estimated_iq + 8)
    return {"ok": True, "test_id": test_id, "score": score, "total": cfg["max_score"], "estimated_iq": estimated_iq,
            "iq_low": iq_low, "iq_high": iq_high, "by_category": by_category,
            "percentile": stats["percentile"], "rank": stats["rank"], "ranked_total": stats["total"]}


TEST_CATEGORIES = ["sequences", "analogies", "matrices", "working_memory", "processing_speed"]


@app.route("/api/test/start", methods=["POST"])
@login_required
def api_test_start():
    data = request.get_json(silent=True) or {}
    mode = data.get("mode", "quick")
    if mode not in IQ_TEST_MODES:
        return jsonify({"error": "Invalid test mode"}), 400
    uid = session["user_id"]
    cfg = IQ_TEST_MODES[mode]
    # Resume: auto-start (npr. gost nakon reloada) nastavlja postojeci aktivni run umjesto da otvori novi
    # (prije je svaki reload stvarao novi run, a stari ostajao 'abandoned' s 0 odgovora).
    if bool(data.get("resume")):
        run = storage.get_latest_active_test_run(uid, mode)
        if run and run["current_index"] < run["total_questions"]:
            cfg_r = IQ_TEST_MODES.get(run["mode"], cfg)
            remaining = cfg_r["time_limit_ms"] // 1000 - int(run.get("elapsed_s") or 0)
            if remaining > 5:
                return jsonify({
                    "ok": True,
                    "run_id": run["id"],
                    "mode": run["mode"],
                    "total_questions": run["total_questions"],
                    "time_limit_s": remaining,
                    "resumed": True,
                    "answered": run["current_index"],
                })
            storage.finish_test_run(run["id"], "abandoned")
    plan = _plan_info(uid)
    if plan["paywall"]:
        if mode == "full":
            return jsonify({"error": "pro_required", "message": "The Full IQ test is part of PALLAS Pro.", "plan": plan}), 403
        blocked = _plan_blocked(uid, "tests_per_day")
        if blocked:
            return jsonify(blocked), 403
    run_id = storage.create_test_run(uid, mode, cfg["questions"], 3 if mode == "full" else 2)
    return jsonify({
        "ok": True,
        "run_id": run_id,
        "mode": mode,
        "total_questions": cfg["questions"],
        "time_limit_s": cfg["time_limit_ms"] // 1000,
    })


@app.route("/api/test/next")
@login_required
def api_test_next():
    run = _get_own_run(request.args.get("run_id", type=int))
    if not run:
        return jsonify({"error": "Test run not found"}), 404
    if run["status"] != "active":
        return jsonify({"error": "Test run is no longer active"}), 409
    if run["current_index"] >= run["total_questions"]:
        return jsonify({"done": True})

    position = run["current_index"]
    existing = storage.get_run_task_by_position(run["id"], position)
    if existing:
        task = storage.get_task_by_id(existing["task_id"])
        if task:
            return jsonify(_task_payload(existing["task_id"], task, index=position, total=run["total_questions"]))

    category = TEST_CATEGORIES[position % len(TEST_CATEGORIES)]
    try:
        task_id, task = _generate_and_save_task(session["user_id"], category, run["current_difficulty"])
    except Exception as e:
        return jsonify({"error": f"Task generation failed: {e}"}), 500

    storage.add_run_task(run["id"], session["user_id"], task_id, position, task["difficulty"], task["category"])
    return jsonify(_task_payload(task_id, task, index=position, total=run["total_questions"]))


@app.route("/api/test/answer", methods=["POST"])
@login_required
def api_test_answer():
    data = request.get_json(silent=True) or {}
    try:
        run_id = int(data.get("run_id"))
        task_id = int(data.get("task_id"))
        user_index = int(data.get("user_index"))
        time_ms = max(0, int(data.get("time_ms") or 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid payload"}), 400
    if not (-1 <= user_index <= 3):
        return jsonify({"error": "user_index out of range"}), 400

    run = _get_own_run(run_id)
    if not run:
        return jsonify({"error": "Test run not found"}), 404
    if run["status"] != "active":
        return jsonify({"error": "Test run is no longer active"}), 409

    rt = storage.get_run_task_by_position(run["id"], run["current_index"])
    if not rt or rt["task_id"] != task_id or rt["user_index"] is not None:
        return jsonify({"error": "Unexpected task for this test run"}), 409

    task = storage.get_task_by_id(task_id)
    if not task:
        return jsonify({"error": "Task not found"}), 404

    is_correct = user_index >= 0 and user_index == task["correct_index"]
    cfg = IQ_TEST_MODES[run["mode"]]
    next_difficulty = max(1, min(10, run["current_difficulty"] + (1 if is_correct else -1)))
    next_index = run["current_index"] + 1
    storage.apply_run_answer(run["id"], rt["id"], user_index, is_correct, min(time_ms, cfg["time_limit_ms"]), rt["difficulty"], next_index, next_difficulty)

    # Tijekom testa ne otkrivamo tocan odgovor, pravilo ni objasnjenje - samo napredak.
    if next_index >= run["total_questions"]:
        return jsonify({"done": True, "result": _finalize_test_run(run["id"])})
    return jsonify({"done": False, "index": next_index, "total": run["total_questions"]})


@app.route("/api/test/finish", methods=["POST"])
@login_required
def api_test_finish():
    data = request.get_json(silent=True) or {}
    run = _get_own_run(data.get("run_id"))
    if not run:
        return jsonify({"error": "Test run not found"}), 404
    if run["status"] != "active":
        return jsonify({"error": "Test run is no longer active"}), 409
    return jsonify(_finalize_test_run(run["id"]))


@app.route("/api/test/abandon", methods=["POST"])
@login_required
def api_test_abandon():
    data = request.get_json(silent=True) or {}
    run = _get_own_run(data.get("run_id"))
    if not run:
        return jsonify({"error": "Test run not found"}), 404
    if run["status"] == "active":
        storage.finish_test_run(run["id"], "abandoned")
    return jsonify({"ok": True})


@app.route("/api/test/save", methods=["POST"])
@login_required
def api_test_save():
    """Deprecated alias: test se sada zavrsava preko /api/test/finish s run_id."""
    return api_test_finish()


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
            t = fmt_task(t)
            t["user_answer"] = user_answers[i] if i < len(user_answers) else None
            tasks.append(t)
    return jsonify({"tasks": tasks})

@app.route("/api/task/chat", methods=["POST"])
@login_required
@not_guest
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
    if storage.get_active_run_for_task(task_id, session["user_id"]):
        return jsonify({"error": "The coach is locked while this task is part of an active IQ test."}), 409
    
    is_correct_debug = "Yes" if user_index == task["correct_index"] else "No"
    print(f"[CHAT DEBUG] task_id={task_id} | user_index={user_index} | correct_index={task['correct_index']} | is_correct={is_correct_debug}")
    
    blocked = _plan_blocked(session["user_id"], "chat_per_day")
    if blocked:
        return jsonify(blocked), 403

    try:
        from coach_agent import chat_about_task
        response = chat_about_task(fmt_task(task), user_index, message, history)
    except Exception as e:
        print(f"Chat error: {e}")
        return jsonify({"error": "Chat service unavailable"}), 500

    storage.inc_usage(session["user_id"], "chat")
    return jsonify({"response": response, "plan": _plan_info(session["user_id"])})


@app.route("/api/calibration/start", methods=["POST"])
@login_required
@not_guest
def api_calibration_start():
    data = request.get_json() or {}
    category = data.get("category", "sequences")
    starting_level = int(data.get("starting_level", 5))
    starting_level = max(1, min(10, starting_level))
    if category not in storage.ALL_CATEGORIES:
        return jsonify({"error": "Invalid category"}), 400
    storage.start_calibration_clean(session["user_id"], category, starting_level)
    return jsonify({"ok": True, "category": category, "starting_level": starting_level})


@app.route("/api/practice/level", methods=["POST"])
@login_required
@not_guest
def api_practice_level():
    """Rucni odabir razine (Choose Practice Level): vrijedi za svih 5 kategorija."""
    data = request.get_json(silent=True) or {}
    try:
        level = int(data.get("level"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid level"}), 400
    if not (1 <= level <= 10):
        return jsonify({"error": "Level must be 1-10"}), 400
    level = storage.set_level_all(session["user_id"], level)
    return jsonify({"ok": True, "level": level, "levels": {cat: level for cat in storage.ALL_CATEGORIES}})

@app.route("/api/calibration/status")
@login_required
def api_calibration_status():
    cals = storage.get_all_calibrations(session["user_id"])
    all_done = all(c["calibrated"] for c in cals.values())
    return jsonify({"calibrations": cals, "all_done": all_done})

@app.route("/api/plan")
@login_required
def api_plan():
    return jsonify(_plan_info(session["user_id"]))


@app.route("/api/pro/interest", methods=["POST"])
@login_required
@not_guest
def api_pro_interest():
    storage.add_pro_interest(session["user_id"])
    return jsonify({"ok": True, "interested": True})


@app.route("/pro")
def pro_page():
    uid = session.get("user_id")
    return render_template(
        "pro.html",
        site_url=_site_url(),
        price=_pro_price(),
        play_url=_play_url(),
        plan=_plan_info(uid) if uid else None,
        pro_interested=storage.is_pro_interested(uid) if uid else False,
        interested_count=storage.get_pro_interest_count(),
    )


@app.route("/ads.txt")
def ads_txt():
    client = _adsense_client()
    if not client:
        abort(404)
    pub = client[len("ca-"):] if client.startswith("ca-") else client
    return app.response_class(f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n", mimetype="text/plain")


@app.route("/admin")
@login_required
def admin_dashboard():
    if not _is_admin():
        abort(404)
    try:
        storage.maybe_daily_backup()
    except Exception:
        pass
    try:
        days = int(request.args.get("days", 14))
    except (TypeError, ValueError):
        days = 14
    stats = admin_stats.collect(storage.DB_PATH, days)
    return render_template("admin.html", s=stats, site_url=_site_url())


@app.route("/api/admin/mail-status")
@login_required
def api_admin_mail_status():
    """Admin dijagnostika: je li slanje e-mailova konfigurirano."""
    if not _is_admin():
        return jsonify({"error": "Not found"}), 404
    key = (os.getenv("RESEND_API_KEY") or "").strip()
    host = (os.getenv("SMTP_HOST") or "").strip()
    return jsonify({
        "resend_configured": bool(key),
        "resend_key_prefix": (key[:3] + "...") if key else "",
        "smtp_configured": bool(host),
        "mail_from": (os.getenv("MAIL_FROM") or "PALLAS <noreply@pallasiq.com>").strip(),
        "pw_reset_max_age_s": _pw_max_age(),
    })


@app.route("/api/admin/mail-test")
@login_required
def api_admin_mail_test():
    """Admin: posalji probni e-mail (?to=adresa) i vrati rezultat slanja."""
    if not _is_admin():
        return jsonify({"error": "Not found"}), 404
    to = (request.args.get("to") or "").strip().lower()
    if not to or "@" not in to:
        return jsonify({"error": "Pass ?to=email"}), 400
    ok, info = _send_email(to, "PALLAS test email",
                           "This is a test email from your PALLAS server. If you received it, password reset emails work too.")
    return jsonify({"ok": ok, "info": info, "to": to})


@app.route("/api/admin/reset-stats", methods=["POST"])
@login_required
def api_admin_reset_stats():
    """Admin maintenance: obrisi agregirane posjete landinga (landing_views)."""
    if not _is_admin():
        abort(404)
    data = request.get_json(silent=True) or request.form
    confirm = (data.get("confirm") or request.args.get("confirm") or "").strip().upper()
    if confirm != "RESET":
        return jsonify({"error": 'Send {"confirm": "RESET"} to confirm.'}), 400
    removed = storage.reset_landing_stats()
    print(f"[ADMIN] reset-stats: removed {removed} landing views")
    return jsonify({"ok": True, "removed": removed})


@app.route("/api/admin/purge-users", methods=["POST"])
@login_required
def api_admin_purge_users():
    """Admin maintenance: obrisi SVE korisnike osim admina (ADMIN_EMAILS) i trenutno prijavljenog admina."""
    if not _is_admin():
        abort(404)
    data = request.get_json(silent=True) or request.form
    confirm = (data.get("confirm") or request.args.get("confirm") or "").strip().upper()
    if confirm != "DELETE":
        return jsonify({"error": 'Send {"confirm": "DELETE"} to confirm.'}), 400
    keep = sorted(_admin_emails())
    me = storage.get_user_by_id(session["user_id"])
    if me and me["email"].strip().lower() not in keep:
        keep.append(me["email"].strip().lower())
    removed = storage.purge_users_except(keep)
    print(f"[ADMIN] purge-users: removed {removed}, kept {keep}")
    return jsonify({"ok": True, "removed": removed, "kept": keep})


@app.route("/api/admin/purge-guests", methods=["POST"])
@login_required
def api_admin_purge_guests():
    """Admin maintenance: obrisi samo gostujuce racune (@guest.pallas.app) i njihove testove/odgovore."""
    if not _is_admin():
        abort(404)
    data = request.get_json(silent=True) or request.form
    confirm = (data.get("confirm") or request.args.get("confirm") or "").strip().upper()
    if confirm != "GUESTS":
        return jsonify({"error": 'Send {"confirm": "GUESTS"} to confirm.'}), 400
    removed = storage.purge_guest_data()
    print(f"[ADMIN] purge-guests: removed {removed} guest accounts")
    return jsonify({"ok": True, "removed": removed})


@app.route("/api/admin/backup")
@login_required
def api_admin_backup():
    """Preuzimanje konzistentne kopije SQLite baze (samo admin)."""
    if not _is_admin():
        abort(404)
    tmp_path = os.path.join(os.path.dirname(os.path.abspath(storage.DB_PATH)), f".backup-dl-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}.db")
    try:
        src = sqlite3.connect(storage.DB_PATH, timeout=15)
        dst = sqlite3.connect(tmp_path)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        return send_file(tmp_path, as_attachment=True, download_name=f"pallas-backup-{time.strftime('%Y%m%d-%H%M%S')}.db", mimetype="application/octet-stream")
    except Exception as e:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except OSError:
            pass
        return jsonify({"error": str(e)}), 500


@app.route("/api/admin/stats")
@login_required
def api_admin_stats():
    if not _is_admin():
        return jsonify({"error": "Not found"}), 404
    try:
        days = int(request.args.get("days", 14))
    except (TypeError, ValueError):
        days = 14
    return jsonify(admin_stats.collect(storage.DB_PATH, days))


@app.route("/service-worker.js")
def service_worker():
    """Service worker s korijena domene da mu scope bude '/' (PWA + TWA)."""
    resp = app.send_static_file("service-worker.js")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.route("/practice")
def practice_hub():
    return render_template("practice_hub.html", hub=get_practice_hub(), site_url=_site_url(), **_ads_context())


@app.route("/practice/<slug>")
def practice_detail(slug):
    page = get_practice_page(slug)
    if not page:
        abort(404)
    return render_template("practice_page.html", page=page, site_url=_site_url(), **_ads_context())


@app.route("/api/test/<int:test_id>/share", methods=["POST"])
@login_required
def api_test_share(test_id):
    uid = session["user_id"]
    test = storage.get_iq_test(test_id, uid)
    if not test:
        return jsonify({"error": "Not found"}), 404
    token = test.get("share_token")
    if not token:
        token = storage.set_test_share_token(test_id, uid, secrets.token_urlsafe(9))
    return jsonify({"ok": True, "token": token, "path": f"/r/{token}"})


@app.route("/r/<token>")
def shared_result(token):
    test = storage.get_shared_test(token)
    if not test:
        return render_template("share.html", not_found=True, site_url=_site_url(), play_url=_play_url()), 404
    cats = storage.get_shared_test_breakdown(test)
    stats = _visible_iq_stats(test.get("estimated_iq"), exclude_test_id=test.get("id"))
    return render_template("share.html", not_found=False, test=test, cats=cats, stats=stats, site_url=_site_url(), play_url=_play_url())


@app.route("/.well-known/assetlinks.json")
def assetlinks():
    """Digital Asset Links za TWA (Android aplikacija -> ova domena)."""
    content = os.getenv("ANDROID_ASSETLINKS")
    if content:
        return app.response_class(content, mimetype="application/json")
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "assetlinks.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return app.response_class(f.read(), mimetype="application/json")
    return jsonify([]), 404


@app.route("/privacy")
def privacy():
    return render_template("privacy.html", contact_email=os.getenv("CONTACT_EMAIL", "support@pallasiq.com"))


@app.route("/account")
@login_required
def account():
    u = storage.get_user_by_id(session["user_id"])
    if not u:
        session.clear()
        return redirect(url_for("login"))
    return render_template(
        "account.html",
        email=u["email"],
        contact_email=os.getenv("CONTACT_EMAIL", "support@pallasiq.com"),
        plan=_plan_info(session["user_id"]),
        pro_interested=storage.is_pro_interested(session["user_id"]),
        pro_price=_pro_price(),
        is_admin=_is_admin(),
    )


@app.route("/api/account/delete", methods=["POST"])
@login_required
def api_account_delete():
    data = request.get_json(silent=True) or {}
    password = data.get("password") or ""
    u = storage.get_user_by_id(session["user_id"])
    if not u or not check_password_hash(u["password_hash"], password):
        return jsonify({"error": "incorrect_password"}), 403
    storage.delete_user(session["user_id"])
    session.clear()
    return jsonify({"ok": True})


if __name__ == "__main__":
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=debug)

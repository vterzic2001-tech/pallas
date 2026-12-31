# -*- coding: utf-8 -*-
"""Agregirani podaci za /admin dashboard: funnel, izvori, planovi, procjena troskova.

Sve se racuna iz SQLite baze (DB_PATH), bez vanjske analitike.
Datumi u bazi su UTC (CURRENT_TIMESTAMP / date('now')).
"""
import os
import sqlite3
from datetime import date, timedelta

# Procjene LLM poziva (tokeni po pozivu; konzervativno)
EXPLAIN_IN_TOK, EXPLAIN_OUT_TOK = 480, 120   # objasnjenje u praksi (sequences/analogies)
CHAT_IN_TOK, CHAT_OUT_TOK = 1150, 200        # prosjecna AI Coach poruka (s povijesti)
# Udio ulaznih tokena koji pogadja DeepSeek cache (fiksni system prompt)
EXPLAIN_CACHE_HIT, CHAT_CACHE_HIT = 0.55, 0.10


def pct(part, whole):
    return round(100.0 * part / whole, 1) if whole else None


def _env_float(name, default):
    try:
        return float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _rows(con, sql, args=()):
    try:
        return [dict(r) for r in con.execute(sql, args).fetchall()]
    except sqlite3.OperationalError:
        return []


def _scalar(con, sql, args=(), default=0):
    try:
        r = con.execute(sql, args).fetchone()
        return r[0] if r and r[0] is not None else default
    except sqlite3.OperationalError:
        return default


def _by_day(con, sql, since):
    return {r["d"]: r["n"] for r in _rows(con, sql, (since,))}


def collect(db_path, days=14):
    """Vrati dict s podacima za dashboard (Jinja) ili JSON."""
    try:
        days = int(days)
    except (TypeError, ValueError):
        days = 14
    days = min(90, max(7, days))
    today = date.today()
    start = today - timedelta(days=days - 1)
    start_s, today_s = start.isoformat(), today.isoformat()
    month_ago_s = (today - timedelta(days=29)).isoformat()
    week_ago_s = (today - timedelta(days=6)).isoformat()

    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row

    views_d = _by_day(con, "SELECT substr(created_at,1,10) d, COUNT(*) n FROM landing_views WHERE substr(created_at,1,10) >= ? GROUP BY d", start_s)
    signups_d = _by_day(con, "SELECT substr(created_at,1,10) d, COUNT(*) n FROM users WHERE substr(created_at,1,10) >= ? AND email NOT LIKE '%@guest.pallas.app' GROUP BY d", start_s)
    tests_d = _by_day(con, "SELECT substr(created_at,1,10) d, COUNT(*) n FROM iq_tests WHERE substr(created_at,1,10) >= ? GROUP BY d", start_s)
    attempts_d = _by_day(con, "SELECT substr(created_at,1,10) d, COUNT(*) n FROM pokusaji WHERE substr(created_at,1,10) >= ? GROUP BY d", start_s)
    interest_d = _by_day(con, "SELECT substr(created_at,1,10) d, COUNT(*) n FROM pro_interest WHERE substr(created_at,1,10) >= ? GROUP BY d", start_s)
    # Gost funnel (quick IQ test bez registracije)
    guest_d = _by_day(con, "SELECT substr(created_at,1,10) d, COUNT(*) n FROM users WHERE substr(created_at,1,10) >= ? AND email LIKE '%@guest.pallas.app' GROUP BY d", start_s)
    guest_runs_d = _by_day(con, "SELECT substr(r.started_at,1,10) d, COUNT(*) n FROM test_runs r JOIN users u ON u.id = r.user_id WHERE substr(r.started_at,1,10) >= ? AND u.email LIKE '%@guest.pallas.app' GROUP BY d", start_s)
    guest_tests_d = _by_day(con, "SELECT substr(t.created_at,1,10) d, COUNT(*) n FROM iq_tests t JOIN users u ON u.id = t.user_id WHERE substr(t.created_at,1,10) >= ? AND u.email LIKE '%@guest.pallas.app' GROUP BY d", start_s)

    active_d, returning_d = {}, {}
    try:
        union_sql = (
            "SELECT user_id, substr(created_at,1,10) d FROM pokusaji WHERE substr(created_at,1,10) >= ?"
            " UNION ALL SELECT user_id, substr(created_at,1,10) d FROM iq_tests WHERE substr(created_at,1,10) >= ?"
        )
        active_d = {r["d"]: r["n"] for r in _rows(con, "SELECT d, COUNT(DISTINCT user_id) n FROM (" + union_sql + ") GROUP BY d", (start_s, start_s))}
        returning_d = {r["d"]: r["n"] for r in _rows(
            con,
            "SELECT a.d d, COUNT(DISTINCT a.user_id) n FROM (" + union_sql + ") a JOIN users u ON u.id = a.user_id WHERE substr(u.created_at,1,10) < a.d GROUP BY a.d",
            (start_s, start_s),
        )}
    except sqlite3.OperationalError:
        pass

    daily = []
    for i in range(days):
        d = (start + timedelta(days=i)).isoformat()
        daily.append({
            "date": d,
            "label": d[5:],
            "views": views_d.get(d, 0),
            "signups": signups_d.get(d, 0),
            "tests": tests_d.get(d, 0),
            "practices": attempts_d.get(d, 0),
            "active": active_d.get(d, 0),
            "returning": returning_d.get(d, 0),
            "pro_int": interest_d.get(d, 0),
            "guest_sessions": guest_d.get(d, 0),
            "guest_runs": guest_runs_d.get(d, 0),
            "guest_tests": guest_tests_d.get(d, 0),
        })

    totals = {k: sum(x[k] for x in daily) for k in ("views", "signups", "tests", "practices", "pro_int")}
    guest_sessions = sum(x["guest_sessions"] for x in daily)
    guest_runs = sum(x["guest_runs"] for x in daily)
    guest_tests = sum(x["guest_tests"] for x in daily)
    guest_sessions_all = _scalar(con, "SELECT COUNT(*) FROM users WHERE email LIKE '%@guest.pallas.app'")
    try:
        guest_claims = _scalar(con, "SELECT COUNT(*) FROM users WHERE from_guest = 1 AND claimed_at IS NOT NULL AND substr(claimed_at,1,10) >= ?", (start_s,))
        guest_claims_all = _scalar(con, "SELECT COUNT(*) FROM users WHERE from_guest = 1")
    except sqlite3.OperationalError:
        guest_claims = guest_claims_all = 0
    guest_runs_all = _scalar(con, "SELECT COUNT(*) FROM test_runs r JOIN users u ON u.id = r.user_id WHERE u.email LIKE '%@guest.pallas.app'")
    guest_tests_all = _scalar(con, "SELECT COUNT(*) FROM iq_tests t JOIN users u ON u.id = t.user_id WHERE u.email LIKE '%@guest.pallas.app'")
    # Gdje gosti odustaju: distribucija broja rjesenih pitanja po runu (samo nezavrseni)
    guest_stop_rows = _rows(con, "SELECT r.current_index idx, r.status st, COUNT(*) n FROM test_runs r JOIN users u ON u.id = r.user_id WHERE substr(r.started_at,1,10) >= ? AND u.email LIKE '%@guest.pallas.app' GROUP BY r.current_index, r.status ORDER BY r.current_index", (start_s,))
    gs_completed = sum(r["n"] for r in guest_stop_rows if r["st"] == "completed")
    gs_incomplete = [r for r in guest_stop_rows if r["st"] != "completed"]
    gs_inc_total = sum(r["n"] for r in gs_incomplete) or 0
    gs_avg_idx = round(sum(r["idx"] * r["n"] for r in gs_incomplete) / gs_inc_total, 1) if gs_inc_total else None
    gs_max_idx = max([r["idx"] for r in guest_stop_rows], default=0)
    gs_dist_map = {}
    for r in gs_incomplete:
        gs_dist_map[r["idx"]] = gs_dist_map.get(r["idx"], 0) + r["n"]
    gs_stop_dist = [{"idx": k, "n": gs_dist_map[k]} for k in sorted(gs_dist_map)]
    users_all = _scalar(con, "SELECT COUNT(*) FROM users WHERE email NOT LIKE '%@guest.pallas.app'")
    tests_all = _scalar(con, "SELECT COUNT(*) FROM iq_tests")
    attempts_all = _scalar(con, "SELECT COUNT(*) FROM pokusaji")
    views_all = _scalar(con, "SELECT COUNT(*) FROM landing_views")

    signups_with_test = _scalar(
        con,
        "SELECT COUNT(*) FROM users u WHERE substr(u.created_at,1,10) >= ? AND u.email NOT LIKE '%@guest.pallas.app' AND EXISTS ("
        " SELECT 1 FROM iq_tests t WHERE t.user_id = u.id AND t.created_at >= u.created_at AND t.created_at <= datetime(u.created_at, '+7 days'))",
        (start_s,),
    )
    d1_den = _scalar(con, "SELECT COUNT(*) FROM users WHERE substr(created_at,1,10) >= ? AND substr(created_at,1,10) < ? AND email NOT LIKE '%@guest.pallas.app'", (start_s, today_s))
    d1_num = _scalar(
        con,
        "SELECT COUNT(*) FROM users u WHERE substr(u.created_at,1,10) >= ? AND substr(u.created_at,1,10) < ? AND u.email NOT LIKE '%@guest.pallas.app' AND ("
        " EXISTS (SELECT 1 FROM pokusaji p WHERE p.user_id = u.id AND substr(p.created_at,1,10) = date(substr(u.created_at,1,10), '+1 day'))"
        " OR EXISTS (SELECT 1 FROM iq_tests t WHERE t.user_id = u.id AND substr(t.created_at,1,10) = date(substr(u.created_at,1,10), '+1 day')))",
        (start_s, today_s),
    )
    active_7 = _scalar(
        con,
        "SELECT COUNT(DISTINCT user_id) FROM (SELECT user_id, substr(created_at,1,10) d FROM pokusaji UNION ALL SELECT user_id, substr(created_at,1,10) d FROM iq_tests) WHERE d >= ?",
        (week_ago_s,),
    )

    funnel = {
        "views": totals["views"],
        "signups": totals["signups"],
        "tests": totals["tests"],
        "practices": totals["practices"],
        "views_to_signup": pct(totals["signups"], totals["views"]),
        "signup_to_test": pct(signups_with_test, totals["signups"]),
        "d1": pct(d1_num, d1_den),
        "active_7": active_7,
        "users_all": users_all,
        "tests_all": tests_all,
        "attempts_all": attempts_all,
        "views_all": views_all,
        "guest_sessions": guest_sessions,
        "guest_tests_started": guest_runs,
        "guest_tests_completed": guest_tests,
        "guest_sessions_all": guest_sessions_all,
        "guest_runs_all": guest_runs_all,
        "guest_tests_all": guest_tests_all,
        "views_to_guest": pct(guest_sessions, totals["views"]),
        "guest_start_rate": pct(guest_runs, guest_sessions),
        "guest_finish_rate": pct(guest_tests, guest_runs),
        "guest_claims": guest_claims,
        "guest_claims_all": guest_claims_all,
        "guest_to_signup": pct(guest_claims, guest_runs),
        "guest_stop_completed": gs_completed,
        "guest_stop_avg_answered": gs_avg_idx,
        "guest_stop_max_answered": gs_max_idx,
        "guest_stop_dist": gs_stop_dist,
    }

    sources_rows = _rows(con, "SELECT COALESCE(source, 'direct') s, COUNT(*) n FROM landing_views WHERE substr(created_at,1,10) >= ? GROUP BY s ORDER BY n DESC LIMIT 12", (month_ago_s,))
    src_sum = sum(r["n"] for r in sources_rows) or 1
    sources = [{"source": r["s"], "views": r["n"], "share": pct(r["n"], src_sum)} for r in sources_rows]

    plan_rows = {r["p"]: r["n"] for r in _rows(
        con,
        "SELECT CASE WHEN plan = 'pro' AND (pro_expires_at IS NULL OR datetime(pro_expires_at) > datetime('now')) THEN 'pro' ELSE 'free' END p, COUNT(*) n FROM users WHERE email NOT LIKE '%@guest.pallas.app' GROUP BY p",
    )}
    interest_total = _scalar(con, "SELECT COUNT(*) FROM pro_interest")
    pro_n, free_n = plan_rows.get("pro", 0), plan_rows.get("free", 0)
    plans = {
        "pro": pro_n,
        "free": free_n,
        "interest_total": interest_total,
        "interest_period": totals["pro_int"],
        "interest_to_pro": pct(pro_n, pro_n + interest_total),
        "pro_share": pct(pro_n, pro_n + free_n),
    }

    # ---------- procjena troskova ----------
    render_monthly = _env_float("RENDER_MONTHLY_USD", 8.25)
    domain_yearly_eur = _env_float("DOMAIN_YEARLY_EUR", 0.0)
    usd_eur = _env_float("USD_EUR", 0.92)
    in_usd = _env_float("DEEPSEEK_IN_USD", 0.28) / 1e6
    cache_in_usd = _env_float("DEEPSEEK_CACHE_IN_USD", 0.028) / 1e6
    out_usd = _env_float("DEEPSEEK_OUT_USD", 0.42) / 1e6
    price_eur = _env_float("PRO_PRICE_EUR", 2.99)

    explain_calls = _scalar(con, "SELECT COUNT(*) FROM pokusaji WHERE category_slug IN ('sequences', 'analogies') AND substr(created_at,1,10) >= ?", (start_s,))
    chat_calls = _scalar(con, "SELECT COALESCE(SUM(count), 0) FROM daily_usage WHERE metric = 'chat' AND day >= ?", (start_s,))
    explain_tokens_in = explain_calls * EXPLAIN_IN_TOK
    chat_tokens_in = chat_calls * CHAT_IN_TOK
    tokens_in = explain_tokens_in + chat_tokens_in
    tokens_out = explain_calls * EXPLAIN_OUT_TOK + chat_calls * CHAT_OUT_TOK
    llm_cost_usd = (
        explain_calls * (EXPLAIN_IN_TOK * ((1 - EXPLAIN_CACHE_HIT) * in_usd + EXPLAIN_CACHE_HIT * cache_in_usd) + EXPLAIN_OUT_TOK * out_usd)
        + chat_calls * (CHAT_IN_TOK * ((1 - CHAT_CACHE_HIT) * in_usd + CHAT_CACHE_HIT * cache_in_usd) + CHAT_OUT_TOK * out_usd)
    )
    llm_cost_eur = llm_cost_usd * usd_eur
    days_n = max(1, days)
    fixed_monthly_eur = render_monthly * usd_eur + domain_yearly_eur / 12.0
    llm_monthly_eur = llm_cost_eur / days_n * 30.0
    monthly_total_eur = fixed_monthly_eur + llm_monthly_eur
    period_total_eur = fixed_monthly_eur / 30.0 * days_n + llm_cost_eur
    mrr_gross = pro_n * price_eur
    mrr_net = mrr_gross * 0.85  # ~15% Google fee
    costs = {
        "render_monthly_usd": round(render_monthly, 2),
        "render_monthly_eur": round(render_monthly * usd_eur, 2),
        "domain_yearly_eur": round(domain_yearly_eur, 2),
        "domain_monthly_eur": round(domain_yearly_eur / 12.0, 2),
        "usd_eur": usd_eur,
        "explain_calls": explain_calls,
        "chat_calls": chat_calls,
        "llm_calls": explain_calls + chat_calls,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "llm_cost_eur": round(llm_cost_eur, 4),
        "llm_monthly_eur": round(llm_monthly_eur, 2),
        "fixed_monthly_eur": round(fixed_monthly_eur, 2),
        "monthly_total_eur": round(monthly_total_eur, 2),
        "period_total_eur": round(period_total_eur, 3),
        "mrr_gross": round(mrr_gross, 2),
        "mrr_net": round(mrr_net, 2),
        "balance": round(mrr_net - monthly_total_eur, 2),
        "price_eur": price_eur,
        "pro_payers_needed": int(round(monthly_total_eur / (price_eur * 0.85))) if price_eur > 0 else None,
    }
    con.close()

    return {
        "days": days,
        "start": start_s,
        "today": today_s,
        "daily": daily,
        "max_views": max([x["views"] for x in daily] + [1]),
        "max_signups": max([x["signups"] for x in daily] + [1]),
        "max_tests": max([x["tests"] for x in daily] + [1]),
        "totals": totals,
        "funnel": funnel,
        "sources": sources,
        "plans": plans,
        "costs": costs,
    }

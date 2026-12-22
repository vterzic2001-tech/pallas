#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""PALLAS funnel izvjestaj iz SQLite baze (bez vanjske analitike, bez kolacica).

Upotreba:
  python tools/funnel_report.py                      # output/pallas.db, zadnjih 14 dana
  python tools/funnel_report.py --days 30
  python tools/funnel_report.py --db /var/data/pallas.db
  DB_PATH=/var/data/pallas.db python tools/funnel_report.py     # npr. u Render Shellu

Svi datumi su u UTC (kako ih SQLite CURRENT_TIMESTAMP i zapisuje).
"""
import argparse
import os
import sqlite3
import sys
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def connect(path):
    if not os.path.exists(path):
        sys.exit(f"Baza ne postoji: {path}\nPostavi --db ili DB_PATH.")
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    return con


def scalar(con, sql, args=()):
    try:
        row = con.execute(sql, args).fetchone()
        return row[0] if row and row[0] is not None else 0
    except sqlite3.OperationalError:
        return 0


def rows(con, sql, args=()):
    try:
        return [dict(r) for r in con.execute(sql, args).fetchall()]
    except sqlite3.OperationalError:
        return []


def pct(part, whole):
    return f"{(100.0 * part / whole):.1f}%" if whole else "n/a"


def bar(n, mx, width=22):
    if not mx:
        return ""
    filled = int(round(width * n / mx))
    return "#" * filled


def main():
    ap = argparse.ArgumentParser(description="PALLAS funnel izvjestaj iz SQLite baze")
    ap.add_argument("--db", default=os.getenv("DB_PATH", os.path.join(ROOT, "output", "pallas.db")), help="putanja do SQLite baze")
    ap.add_argument("--days", type=int, default=14, help="koliko dana prikazati u dnevnoj tablici (default 14)")
    args = ap.parse_args()

    con = connect(args.db)
    today = date.today()
    start = today - timedelta(days=args.days - 1)
    start_s = start.isoformat()
    today_s = today.isoformat()
    month_ago_s = (today - timedelta(days=29)).isoformat()

    # --- dnevne serije ---
    def by_day(sql, since):
        return {r["d"]: r["n"] for r in rows(con, sql, (since,))}

    views_d = by_day("SELECT substr(created_at,1,10) d, COUNT(*) n FROM landing_views WHERE substr(created_at,1,10) >= ? GROUP BY d", start_s)
    signups_d = by_day("SELECT substr(created_at,1,10) d, COUNT(*) n FROM users WHERE substr(created_at,1,10) >= ? GROUP BY d", start_s)
    tests_d = by_day("SELECT substr(created_at,1,10) d, COUNT(*) n FROM iq_tests WHERE substr(created_at,1,10) >= ? GROUP BY d", start_s)
    attempts_d = by_day("SELECT substr(created_at,1,10) d, COUNT(*) n FROM pokusaji WHERE substr(created_at,1,10) >= ? GROUP BY d", start_s)
    interest_d = by_day("SELECT substr(created_at,1,10) d, COUNT(*) n FROM pro_interest WHERE substr(created_at,1,10) >= ? GROUP BY d", start_s)
    active_d = {}
    try:
        active_d = {r["d"]: r["n"] for r in rows(
            con,
            "SELECT d, COUNT(DISTINCT user_id) n FROM ("
            " SELECT user_id, substr(created_at,1,10) d FROM pokusaji WHERE substr(created_at,1,10) >= ?"
            " UNION ALL SELECT user_id, substr(created_at,1,10) d FROM iq_tests WHERE substr(created_at,1,10) >= ?"
            ") GROUP BY d", (start_s, start_s))}
        returning_d = {r["d"]: r["n"] for r in rows(
            con,
            "SELECT a.d d, COUNT(DISTINCT a.user_id) n FROM ("
            " SELECT user_id, substr(created_at,1,10) d FROM pokusaji WHERE substr(created_at,1,10) >= ?"
            " UNION ALL SELECT user_id, substr(created_at,1,10) d FROM iq_tests WHERE substr(created_at,1,10) >= ?"
            ") a JOIN users u ON u.id = a.user_id WHERE substr(u.created_at,1,10) < a.d GROUP BY a.d", (start_s, start_s))}
    except sqlite3.OperationalError:
        returning_d = {}

    # --- sazetak za period ---
    views_total = sum(views_d.values())
    signups_total = sum(signups_d.values())
    tests_total = sum(tests_d.values())
    attempts_total = sum(attempts_d.values())

    signups_with_test = scalar(
        con,
        "SELECT COUNT(*) FROM users u WHERE substr(u.created_at,1,10) >= ? AND EXISTS ("
        " SELECT 1 FROM iq_tests t WHERE t.user_id = u.id AND t.created_at >= u.created_at AND t.created_at <= datetime(u.created_at, '+7 days'))",
        (start_s,),
    )
    d1_den = scalar(con, "SELECT COUNT(*) FROM users WHERE substr(created_at,1,10) >= ? AND substr(created_at,1,10) < ?", (start_s, today_s))
    d1_num = scalar(
        con,
        "SELECT COUNT(*) FROM users u WHERE substr(u.created_at,1,10) >= ? AND substr(u.created_at,1,10) < ? AND ("
        " EXISTS (SELECT 1 FROM pokusaji p WHERE p.user_id = u.id AND substr(p.created_at,1,10) = date(substr(u.created_at,1,10), '+1 day'))"
        " OR EXISTS (SELECT 1 FROM iq_tests t WHERE t.user_id = u.id AND substr(t.created_at,1,10) = date(substr(u.created_at,1,10), '+1 day')))",
        (start_s, today_s),
    )
    d7_den = scalar(con, "SELECT COUNT(*) FROM users WHERE substr(created_at,1,10) >= ? AND substr(created_at,1,10) <= ?", (start_s, (today - timedelta(days=7)).isoformat()))
    d7_num = scalar(
        con,
        "SELECT COUNT(*) FROM users u WHERE substr(u.created_at,1,10) >= ? AND substr(u.created_at,1,10) <= ? AND ("
        " EXISTS (SELECT 1 FROM pokusaji p WHERE p.user_id = u.id AND substr(p.created_at,1,10) > date(substr(u.created_at,1,10), '+1 day') AND substr(p.created_at,1,10) <= date(substr(u.created_at,1,10), '+7 day'))"
        " OR EXISTS (SELECT 1 FROM iq_tests t WHERE t.user_id = u.id AND substr(t.created_at,1,10) > date(substr(u.created_at,1,10), '+1 day') AND substr(t.created_at,1,10) <= date(substr(u.created_at,1,10), '+7 day')))",
        (start_s, (today - timedelta(days=7)).isoformat()),
    )
    week_ago_s = (today - timedelta(days=6)).isoformat()
    active_7 = scalar(
        con,
        "SELECT COUNT(DISTINCT user_id) FROM ("
        " SELECT user_id, substr(created_at,1,10) d FROM pokusaji UNION ALL SELECT user_id, substr(created_at,1,10) d FROM iq_tests"
        ") WHERE d >= ?", (week_ago_s,),
    )

    users_all = scalar(con, "SELECT COUNT(*) FROM users")
    tests_all = scalar(con, "SELECT COUNT(*) FROM iq_tests")
    attempts_all = scalar(con, "SELECT COUNT(*) FROM pokusaji")

    print("=" * 78)
    print(f"PALLAS FUNNEL IZVJESTAJ  |  period: {start_s} .. {today_s} ({args.days} dana, UTC)")
    print(f"baza: {args.db}")
    print("=" * 78)
    print("\n1) SAZETAK (period)")
    print(f"   Posjete landingu ............. {views_total:>6}")
    print(f"   Registracije ................. {signups_total:>6}   (posjeta -> registracija: {pct(signups_total, views_total)})")
    print(f"   Dovrseni IQ testovi .......... {tests_total:>6}")
    print(f"   Pokusaji u praksi ............ {attempts_total:>6}")
    print(f"   Od novih korisnika, njih s dovrsenim testom u 7 dana: {signups_with_test}/{signups_total} ({pct(signups_with_test, signups_total)})")
    print(f"   Povratak 1. dan (D1) ......... {d1_num}/{d1_den} ({pct(d1_num, d1_den)})")
    print(f"   Povratak do 7. dana (D7) ..... {d7_num}/{d7_den} ({pct(d7_num, d7_den)})")
    print(f"   Aktivni zadnjih 7 dana ....... {active_7} / {users_all} svih korisnika")
    print(f"   Ukupno (sve vrijeme): {users_all} korisnika, {tests_all} testova, {attempts_all} pokusaja")

    print(f"\n2) DNEVNA TABLICA (zadnjih {args.days} dana, UTC)")
    names = [("date", 10), ("views", 6), ("signups", 8), ("tests", 6), ("pract", 6), ("active", 7), ("return", 7), ("pro_int", 7)]
    header = "   " + " ".join(f"{n:>{w}}" for n, w in names)
    print(header)
    print("   " + "-" * (len(header) - 3))
    mx = max([views_d.get((start + timedelta(days=i)).isoformat(), 0) for i in range(args.days)] + [1])
    for i in range(args.days):
        d = (start + timedelta(days=i)).isoformat()
        v = views_d.get(d, 0)
        print(f"   {d:>10} {v:>6} {signups_d.get(d, 0):>8} {tests_d.get(d, 0):>6} {attempts_d.get(d, 0):>6} {active_d.get(d, 0):>7} {returning_d.get(d, 0):>7} {interest_d.get(d, 0):>7}  {bar(v, mx)}")

    print("\n3) IZVORI POSJETA landingu (zadnjih 30 dana)")
    src = rows(con, "SELECT COALESCE(source, 'direct') s, COUNT(*) n FROM landing_views WHERE substr(created_at,1,10) >= ? GROUP BY s ORDER BY n DESC LIMIT 15", (month_ago_s,))
    if not src:
        print("   (nema zabiljezenih posjeta)")
    else:
        vsum = sum(r["n"] for r in src) or 1
        mx2 = max(r["n"] for r in src)
        for r in src:
            print(f"   {r['s'][:26]:<26} {r['n']:>6}  {pct(r['n'], vsum):>6}  {bar(r['n'], mx2)}")

    print("\n4) PLANOVI (sve vrijeme)")
    try:
        plan_rows = {r["p"]: r["n"] for r in con.execute(
            "SELECT CASE WHEN plan = 'pro' AND (pro_expires_at IS NULL OR datetime(pro_expires_at) > datetime('now')) THEN 'pro' ELSE 'free' END p, COUNT(*) n FROM users GROUP BY p"
        ).fetchall()}
    except sqlite3.OperationalError:
        plan_rows = {}
    try:
        interest = con.execute("SELECT COUNT(*) FROM pro_interest").fetchone()[0]
    except sqlite3.OperationalError:
        interest = 0
    pro_n = plan_rows.get("pro", 0)
    free_n = plan_rows.get("free", 0)
    interest_30 = sum(interest_d.values())
    print(f"   PALLAS Pro (aktivni): {pro_n} | Free: {free_n} | Zainteresirani za Pro: {interest} (zadnjih {args.days} dana: {interest_30})")
    print(f"   Udio Pro medju korisnicima: {pct(pro_n, pro_n + free_n)}")
    print(f"   Konverzija zainteresiranih u Pro: {pct(pro_n, pro_n + interest)}")

    print("\n5) NAPOMENA")
    print("   - Posjete se broje samo za javni landing (ne botovi), bez kolacica -> to su pregledi, ne unikatni ljudi.")
    print("   - Registracije nisu pripisane izvoru (nema kolacica); za usporedbu kanala koristi razlicite")
    print("     utm_source oznake (npr. /?utm_source=tiktok, /?utm_source=reddit) pa gledaj volumen i trend.")
    print("   - Ako je 'posjeta -> registracija' nizak, popravi landing; ako je 'registracija -> test' nizak,")
    print("     popravi onboarding; ako je D1/D7 nizak, popravi proizvod (zadaci, obavijesti, navike).")
    print()


if __name__ == "__main__":
    main()

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Rucno upravljanje PALLAS Pro planom (testiranje, nagrade, influenceri, support).

Primjeri:
  python tools/pro_admin.py --email user@example.com --days 30
  python tools/pro_admin.py --email user@example.com --lifetime
  python tools/pro_admin.py --email user@example.com --revoke
  python tools/pro_admin.py --list
  python tools/pro_admin.py --db /var/data/pallas.db --list        # npr. u Render Shellu
"""
import argparse
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser(description="PALLAS Pro admin (grant/revoke/list)")
    ap.add_argument("--db", default=os.getenv("DB_PATH", os.path.join(ROOT, "output", "pallas.db")), help="putanja do SQLite baze")
    ap.add_argument("--email", help="e-mail korisnika")
    ap.add_argument("--days", type=int, default=30, help="trajanje Pro plana u danima (default 30)")
    ap.add_argument("--lifetime", action="store_true", help="Pro bez isteka")
    ap.add_argument("--revoke", action="store_true", help="vrati korisnika na free plan")
    ap.add_argument("--list", action="store_true", help="ispisi sve Pro korisnike")
    args = ap.parse_args()

    if not os.path.exists(args.db):
        sys.exit(f"Baza ne postoji: {args.db}")
    os.environ["DB_PATH"] = args.db
    sys.path.insert(0, ROOT)
    import storage  # noqa: E402
    storage.init_db()

    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row

    if args.list:
        rows = con.execute(
            "SELECT email, pro_expires_at, CASE WHEN pro_expires_at IS NULL OR datetime(pro_expires_at) > datetime('now') THEN 1 ELSE 0 END AS active "
            "FROM users WHERE plan = 'pro' ORDER BY (pro_expires_at IS NULL), pro_expires_at"
        ).fetchall()
        if not rows:
            print("Nema Pro korisnika.")
        else:
            print(f"Pro korisnici ({len(rows)}):")
            for r in rows:
                exp = "lifetime" if r["pro_expires_at"] is None else r["pro_expires_at"]
                status = "active" if r["active"] else "EXPIRED"
                print(f"  {r['email']:<40} {exp:<20} [{status}]")
        try:
            n = con.execute("SELECT COUNT(*) FROM pro_interest").fetchone()[0]
            print(f"Zainteresirani za Pro (notify): {n}")
        except sqlite3.OperationalError:
            pass
        return

    if not args.email:
        ap.error("Potreban je --email (ili --list)")

    email = args.email.strip().lower()
    row = con.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if not row:
        sys.exit(f"Korisnik ne postoji: {email}")
    uid = row["id"]

    if args.revoke:
        storage.set_user_plan(uid, "free")
        print(f"Pro ukinut za {email}.")
    else:
        days = None if args.lifetime else (args.days if args.days > 0 else 0)
        storage.set_user_plan(uid, "pro", days)
        print(f"Pro dodijeljen za {email}: {'lifetime' if days is None else str(days) + ' dana'}")
    print("Novi plan:", storage.get_user_plan(uid))


if __name__ == "__main__":
    main()

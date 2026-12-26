#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Rucna promjena lozinke korisniku (kad korisnik zaboravi lozinku, nema e-mail reset).

Primjeri:
  python tools/set_password.py --email user@example.com --password "novaLozinka123"
  python tools/set_password.py --db /var/data/pallas.db --email user@example.com --password "novaLozinka123"   # Render Shell

Ako e-mail ne postoji u bazi, ispisat ce se popis postojecih e-mailova (bez lozinki).
"""
import argparse
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser(description="PALLAS: rucna promjena lozinke korisniku")
    ap.add_argument("--db", default=os.getenv("DB_PATH", os.path.join(ROOT, "output", "pallas.db")), help="putanja do SQLite baze")
    ap.add_argument("--email", required=True, help="e-mail korisnika")
    ap.add_argument("--password", required=True, help="nova lozinka (min 6 znakova)")
    args = ap.parse_args()

    if len(args.password) < 6:
        sys.exit("Lozinka mora imati barem 6 znakova.")
    if not os.path.exists(args.db):
        sys.exit(f"Baza ne postoji: {args.db}")

    from werkzeug.security import generate_password_hash

    email = args.email.strip().lower()
    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT id, email FROM users WHERE lower(email) = ?", (email,)).fetchone()
    if not row:
        emails = [r["email"] for r in con.execute("SELECT email FROM users ORDER BY id").fetchall()]
        con.close()
        print(f"Korisnik {email} nije pronaden. Postojeci e-mailovi:")
        for e in emails:
            print("  -", e)
        sys.exit(1)

    con.execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(args.password), row["id"]))
    con.commit()
    con.close()
    print(f"Lozinka promijenjena za {row['email']} (id {row['id']}).")


if __name__ == "__main__":
    main()

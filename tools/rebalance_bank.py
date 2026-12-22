#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Rebalans razina u question_bank (bez mijenjanja ukupnog broja pitanja) + novi seed JSON.

Sto radi:
  - sequences: 'Add 3 each time.' prebacuje iz L2 u L1 -> L1 = korak 2-3, L2 = korak 4-8
  - matrices:  sva 'Shapes follow a progression...' pitanja -> L9, sva 'Three patterns combine...' -> L10
  - zapisuje data/question_bank_seed.json (za svjeze deploye)

Upotreba:
  python tools/rebalance_bank.py                 # output/pallas.db
  python tools/rebalance_bank.py --db /var/data/pallas.db
Idempotentno je (ponovno pokretanje ne mijenja nista).
"""
import argparse
import json
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLS = ["category_slug", "difficulty", "stem", "options_json", "correct_index", "rule", "derivation", "why_wrong_json", "grid_json"]


def export_seed(con, path):
    rows = [list(r) for r in con.execute(
        f"SELECT {','.join(COLS)} FROM question_bank ORDER BY category_slug, difficulty, id"
    ).fetchall()]
    payload = {"columns": COLS, "rows": rows}
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)
    return len(rows)


def main():
    ap = argparse.ArgumentParser(description="Rebalans razina question_bank + export seed JSON")
    ap.add_argument("--db", default=os.getenv("DB_PATH", os.path.join(ROOT, "output", "pallas.db")))
    ap.add_argument("--seed", default=os.path.join(ROOT, "data", "question_bank_seed.json"))
    args = ap.parse_args()
    if not os.path.exists(args.db):
        sys.exit(f"Baza ne postoji: {args.db}")
    con = sqlite3.connect(args.db)
    before = con.execute("SELECT COUNT(*) FROM question_bank").fetchone()[0]

    changes = 0
    changes += con.execute(
        "UPDATE question_bank SET difficulty = 1 WHERE category_slug = 'sequences' AND difficulty = 2 AND rule = 'Add 3 each time.'"
    ).rowcount
    changes += con.execute(
        "UPDATE question_bank SET difficulty = 9 WHERE category_slug = 'matrices' AND rule LIKE 'Shapes follow a progression%'"
    ).rowcount
    changes += con.execute(
        "UPDATE question_bank SET difficulty = 10 WHERE category_slug = 'matrices' AND rule LIKE 'Three patterns combine%'"
    ).rowcount
    con.commit()

    after = con.execute("SELECT COUNT(*) FROM question_bank").fetchone()[0]
    n = export_seed(con, args.seed)
    print(f"redaka promijenjeno: {changes} | ukupno pitanja: {before} -> {after} | seed: {n} pitanja -> {args.seed}")
    for cat in ("sequences", "matrices"):
        dist = con.execute("SELECT difficulty, COUNT(*) FROM question_bank WHERE category_slug = ? GROUP BY difficulty ORDER BY difficulty", (cat,)).fetchall()
        print(f"  {cat}: " + ", ".join(f"L{d}:{c}" for d, c in dist))
    con.close()


if __name__ == "__main__":
    main()

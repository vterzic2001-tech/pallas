#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Dodaje rucno odabrane verbalne analogije (tools/analogies_extra.py) u question_bank.

Idempotentno: preskace stemove koji vec postoje. Nakon ovoga: python tools/rebalance_bank.py
(koji exporta data/question_bank_seed.json).

Upotreba:
  python tools/migrate_analogies_extra.py                 # output/pallas.db
  python tools/migrate_analogies_extra.py --db /var/data/pallas.db
"""
import argparse
import os
import random
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import analogies_extra as ax  # noqa: E402

ROOT = os.path.dirname(HERE)
INSERT_SQL = (
    "INSERT INTO question_bank (category_slug, difficulty, stem, options_json, correct_index, rule, derivation, why_wrong_json, grid_json) "
    "VALUES (?,?,?,?,?,?,?,?,?)"
)


def main():
    ap = argparse.ArgumentParser(description="Dodaj dodatne verbalne analogije u question_bank")
    ap.add_argument("--db", default=os.getenv("DB_PATH", os.path.join(ROOT, "output", "pallas.db")))
    args = ap.parse_args()
    if not os.path.exists(args.db):
        sys.exit(f"Baza ne postoji: {args.db}")
    con = sqlite3.connect(args.db)
    existing = {r[0].strip().lower() for r in con.execute("SELECT stem FROM question_bank WHERE category_slug = 'analogies'")}
    rng = random.Random(20261231)
    added = skipped = 0
    for it in ax.gen_analogies_extra(rng):
        key = it["stem"].strip().lower()
        if key in existing:
            skipped += 1
            continue
        existing.add(key)
        con.execute(INSERT_SQL, (it["category_slug"], it["difficulty"], it["stem"], it["options_json"],
                                 it["correct_index"], it["rule"], it["derivation"], it["why_wrong_json"], it["grid_json"]))
        added += 1
    con.commit()
    tot = con.execute("SELECT COUNT(*) FROM question_bank WHERE category_slug = 'analogies'").fetchone()[0]
    dist = con.execute("SELECT difficulty, COUNT(*) FROM question_bank WHERE category_slug = 'analogies' GROUP BY difficulty ORDER BY difficulty").fetchall()
    con.close()
    print(f"dodano analogija: {added} (preskoceno {skipped}) | ukupno analogija: {tot}")
    print("po razinama: " + ", ".join(f"L{d}:{c}" for d, c in dist))
    print("Sada pokreni: python tools/rebalance_bank.py")


if __name__ == "__main__":
    main()

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Dodaje figuralne serije (What comes next in the series?) i odd-one-out (Which shape does not belong?)
u matricnu banku: 60 + 60 pitanja, 6 po razini (L1-L10).

Idempotentno: preskace grid_json koji vec postoji. Nakon ovoga: python tools/rebalance_bank.py
(koji exporta data/question_bank_seed.json).

Upotreba:
  python tools/migrate_matrix_variants.py                 # output/pallas.db
  python tools/migrate_matrix_variants.py --db /var/data/pallas.db
"""
import argparse
import json
import os
import random
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import enrich_bank as eb  # noqa: E402

ROOT = os.path.dirname(HERE)
INSERT_SQL = (
    "INSERT INTO question_bank (category_slug, difficulty, stem, options_json, correct_index, rule, derivation, why_wrong_json, grid_json) "
    "VALUES (?,?,?,?,?,?,?,?,?)"
)


def main():
    ap = argparse.ArgumentParser(description="Dodaj figuralne serije i odd-one-out u matricnu banku")
    ap.add_argument("--db", default=os.getenv("DB_PATH", os.path.join(ROOT, "output", "pallas.db")))
    args = ap.parse_args()
    if not os.path.exists(args.db):
        sys.exit(f"Baza ne postoji: {args.db}")
    con = sqlite3.connect(args.db)
    existing = {r[0] for r in con.execute("SELECT grid_json FROM question_bank WHERE category_slug = 'matrices'")}
    rng = random.Random(20261231)
    added = {"series": 0, "odd": 0}
    skipped = 0
    for it in eb.gen_matrix_variants(rng):
        if it["grid_json"] in existing:
            skipped += 1
            continue
        existing.add(it["grid_json"])
        con.execute(INSERT_SQL, (it["category_slug"], it["difficulty"], it["stem"], it["options_json"],
                                 it["correct_index"], it["rule"], it["derivation"], it["why_wrong_json"], it["grid_json"]))
        added["series" if it["stem"] == eb.SERIES_STEM else "odd"] += 1
    con.commit()
    tot = con.execute("SELECT COUNT(*) FROM question_bank WHERE category_slug = 'matrices'").fetchone()[0]
    dist = con.execute("SELECT difficulty, COUNT(*) FROM question_bank WHERE category_slug = 'matrices' AND grid_json LIKE '[\"%' GROUP BY difficulty ORDER BY difficulty").fetchall()
    con.close()
    print(f"dodano: serije {added['series']}, odd-one-out {added['odd']} (preskoceno {skipped}) | ukupno matrica: {tot}")
    print("nove trake po razinama: " + ", ".join(f"L{d}:{c}" for d, c in dist))
    print("Sada pokreni: python tools/rebalance_bank.py")


if __name__ == "__main__":
    main()

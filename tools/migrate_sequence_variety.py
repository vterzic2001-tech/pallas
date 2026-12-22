#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Dodaje nove varijante sekvenci u banku (raznolikost po razinama) i exporta seed.

Nove obitelji (vidi enrich_bank.gen_sequences_extra):
  L3  Add a, then subtract b, alternating (12)
  L8  Multiply by 2, then subtract 1, 2, 3, ... (16)
  L9  Multiply alternately by 2 and by 3 / 3 and by 2 (16)
  L10 Differences double each time (16)

Idempotentno: preskace stemove koji vec postoje. Nakon ovoga: python tools/rebalance_bank.py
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
    ap = argparse.ArgumentParser(description="Dodaj nove varijante sekvenci")
    ap.add_argument("--db", default=os.getenv("DB_PATH", os.path.join(ROOT, "output", "pallas.db")))
    args = ap.parse_args()
    if not os.path.exists(args.db):
        sys.exit(f"Baza ne postoji: {args.db}")
    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    existing = {r["stem"].strip().lower() for r in con.execute("SELECT stem FROM question_bank WHERE category_slug = 'sequences'")}
    items = eb.gen_sequences_extra(random.Random(20261228))
    added = 0
    for it in items:
        key = it["stem"].strip().lower()
        if key in existing:
            continue
        existing.add(key)
        con.execute(INSERT_SQL, (it["category_slug"], it["difficulty"], it["stem"], it["options_json"], it["correct_index"],
                                 it["rule"], it["derivation"], it["why_wrong_json"], it["grid_json"]))
        added += 1
    con.commit()
    tot = con.execute("SELECT COUNT(*) FROM question_bank WHERE category_slug = 'sequences'").fetchone()[0]
    con.close()
    print(f"dodano novih sequence pitanja: {added} | ukupno sequences: {tot}")
    print("Sada pokreni: python tools/rebalance_bank.py")


if __name__ == "__main__":
    main()

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Dodaje nove matrix tipove za raznolikost (L2: stupac-oblik + redovi izmjenjuju ispunu; L4: Latin + jedan oblik uvijek tamni) i exporta seed.

Idempotentno: preskace mreze koje vec postoje. Nakon ovoga: python tools/rebalance_bank.py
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


def add_gen(con, gen, count, seed):
    rng = random.Random(seed)
    existing = {r[0] for r in con.execute("SELECT grid_json FROM question_bank WHERE category_slug = 'matrices'")}
    added = 0
    tries = 0
    while added < count and tries < count * 100:
        tries += 1
        it = gen(rng)
        if it["grid_json"] in existing:
            continue
        existing.add(it["grid_json"])
        con.execute(INSERT_SQL, (it["category_slug"], it["difficulty"], it["stem"], it["options_json"], it["correct_index"],
                                 it["rule"], it["derivation"], it["why_wrong_json"], it["grid_json"]))
        added += 1
    return added


def main():
    ap = argparse.ArgumentParser(description="Dodaj nove matrix tipove")
    ap.add_argument("--db", default=os.getenv("DB_PATH", os.path.join(ROOT, "output", "pallas.db")))
    args = ap.parse_args()
    if not os.path.exists(args.db):
        sys.exit(f"Baza ne postoji: {args.db}")
    con = sqlite3.connect(args.db)
    a = add_gen(con, eb.matrix_col_own_row_fill, 14, 20261229)
    b = add_gen(con, eb.matrix_latin_one_shape_dark, 14, 20261230)
    con.commit()
    tot = con.execute("SELECT COUNT(*) FROM question_bank WHERE category_slug = 'matrices'").fetchone()[0]
    con.close()
    print(f"dodano matrica: L2 tip {a}, L4 tip {b} | ukupno matrica: {tot}")
    print("Sada pokreni: python tools/rebalance_bank.py")


if __name__ == "__main__":
    main()

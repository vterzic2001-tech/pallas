#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Ispravak teskin matrica u question_bank (L9/L10) + hexagon rotacije.

Zasto:
  - Stare L9 matrice ("Shapes follow a progression..." i "...checkerboard + each column turns its shapes")
    imale su rotaciju koja se mogla prepisati iz istog stupca odnosno bila je vezana uz oblik, pa je
    stvarno pravilo bilo samo Latin + sah-ispuna (razina ~L5/L6). Ljestvica u tools/rebalance_bank.py ih
    sada spusta, a ovaj alat dodaje stvarne L9/L10 matrice.
  - Pravilni sesterokut izgleda isto pod 0 i 180 (r0 == r180, r90 == r270), pa se u rotacijskim
    matricama zamjenjuje drugim rotacijskim oblikom koji nije vec u pitanju.

Idempotentno: ako vec postoje nove L9/L10 matrice, ne dodaje ih ponovno.
Nakon ovoga pokrenuti: python tools/rebalance_bank.py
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

OLD_PROGRESSION_RULE = "Shapes follow a progression through the grid. Rotations and fills alternate."
NEW_PROGRESSION_RULE = ("Each shape appears exactly once per row and column, the fill alternates in a checkerboard pattern, "
                        "and each shape keeps the same rotation wherever it appears.")
NEW_L9_MARK = "every step to the right or down"
NEW_L10_MARK = "whole rows alternate fill (light, dark, light), and the shape turns 90"


def fix_hexagon(con):
    """Zamijeni hexagon u rotacijskim matricama drugim rotacijskim oblikom (koji nije vec u pitanju)."""
    rows = con.execute(
        "SELECT id, grid_json, options_json FROM question_bank WHERE category_slug = 'matrices' "
        "AND (grid_json LIKE '%hexagon_r%' OR options_json LIKE '%hexagon_r%') ORDER BY id"
    ).fetchall()
    rng = random.Random(77001)
    changed = 0
    for r in rows:
        g = json.loads(r["grid_json"])
        opts = json.loads(r["options_json"])
        used = set()
        for row in g:
            for c in row:
                if c != "?":
                    used.add(c.split("_")[0])
        for o in opts:
            used.add(o.split("_")[0])
        free = [s for s in eb.ROT_SHAPES if s not in used]
        if not free:
            in_grid = {c.split("_")[0] for row in g for c in row if c != "?"}
            free = [s for s in eb.ROT_SHAPES if s not in in_grid]
        if not free:
            print("  preskoceno (nema slobodnog oblika) id=", r["id"])
            continue
        existing_grids = {x[0] for x in con.execute(
            "SELECT grid_json FROM question_bank WHERE category_slug = 'matrices' AND id != ?", (r["id"],))}
        rng.shuffle(free)
        done = False
        for new_shape in free:
            def ren(t, ns=new_shape):
                return ns + t[len("hexagon"):] if isinstance(t, str) and t.startswith("hexagon_") else t
            g2 = [[ren(c) for c in row] for row in g]
            opts2 = [ren(o) for o in opts]
            keys = [eb._vis_key(o) for o in opts2]
            if len(set(keys)) != len(keys):
                continue
            if json.dumps(g2) in existing_grids:
                continue
            con.execute("UPDATE question_bank SET grid_json = ?, options_json = ? WHERE id = ?",
                        (json.dumps(g2), json.dumps(opts2), r["id"]))
            changed += 1
            done = True
            break
        if not done:
            print("  preskoceno (nema valjane zamjene) id=", r["id"])
    return changed


def rewrite_old_progression(con):
    return con.execute(
        "UPDATE question_bank SET rule = ? WHERE category_slug = 'matrices' AND rule = ?",
        (NEW_PROGRESSION_RULE, OLD_PROGRESSION_RULE)).rowcount


def add_items(con, gen, count, seed, level=None):
    rng = random.Random(seed)
    existing = {r[0] for r in con.execute("SELECT grid_json FROM question_bank WHERE category_slug = 'matrices'")}
    added = 0
    tries = 0
    while added < count and tries < max(count, 1) * 100:
        tries += 1
        item = gen(rng)
        if item["grid_json"] in existing:
            continue
        existing.add(item["grid_json"])
        if level is not None:
            item["difficulty"] = level
        con.execute(
            "INSERT INTO question_bank (category_slug, difficulty, stem, options_json, correct_index, rule, derivation, why_wrong_json, grid_json) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (item["category_slug"], item["difficulty"], item["stem"], item["options_json"], item["correct_index"],
             item["rule"], item["derivation"], item["why_wrong_json"], item["grid_json"]))
        added += 1
    return added


def main():
    ap = argparse.ArgumentParser(description="Ispravak L9/L10 matrica + hexagon rotacija")
    ap.add_argument("--db", default=os.getenv("DB_PATH", os.path.join(ROOT, "output", "pallas.db")))
    args = ap.parse_args()
    if not os.path.exists(args.db):
        sys.exit(f"Baza ne postoji: {args.db}")
    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    hex_fixed = fix_hexagon(con)
    rewritten = rewrite_old_progression(con)
    has_l9 = con.execute("SELECT COUNT(*) FROM question_bank WHERE category_slug = 'matrices' AND rule LIKE ?",
                         ("%" + NEW_L9_MARK + "%",)).fetchone()[0]
    has_l10 = con.execute("SELECT COUNT(*) FROM question_bank WHERE category_slug = 'matrices' AND rule LIKE ?",
                          ("%" + NEW_L10_MARK + "%",)).fetchone()[0]
    l9_added = 0 if has_l9 else add_items(con, eb.matrix_latin_rot_progression, 20, 20261223, 9)
    l10_added = 0 if has_l10 else add_items(con, eb.matrix_three_rowfill_rot_progression, 16, 20261224, 10)
    # L7 je ostao bez "jedan cijeli stupac tamne ispune" (prebacen u L4) -> dodaj svjezih L7
    l7_now = con.execute("SELECT COUNT(*) FROM question_bank WHERE category_slug = 'matrices' "
                         "AND rule LIKE 'Each row has one more dark cell than the row above%'").fetchone()[0]
    l7_added = add_items(con, eb.matrix_dark_from_right, max(0, 31 - l7_now), 20261225, 7) if l7_now < 31 else 0
    con.commit()
    con.close()
    print(f"hexagon zamijenjen: {hex_fixed} | stari 'progression' prepisan: {rewritten} | dodano L9: {l9_added}, L10: {l10_added}, L7: {l7_added}")
    print("Sada pokreni: python tools/rebalance_bank.py")


if __name__ == "__main__":
    main()

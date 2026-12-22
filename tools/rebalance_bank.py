#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Rebalans razina u question_bank (bez mijenjanja broja pitanja) + novi seed JSON.

Sto radi:
  - sequences: puna ljestvica L1..L10 po obitelji pravila (vidi SEQUENCE_LADDER)
  - sve kategorije osim matrica: dedupe po stemu (isti stem s drugim redoslijedom opcija = isto pitanje)
  - matrices:  puna ljestvica L1..L10 po tezini (vidi MATRIX_LADDER):
      L1/L2  isti oblik + šahovnica, red/kolona-oblik + šahovnica
      L3     Latin kvadrat svijetli / Latin + cijeli redovi izmjenjuju ispunu
      L4     Latin + ispuna po stupcima (izmjenično ili jedan cijeli stupac tamne ispune)
      L5/L6  Latin + šahovnica (+ jedno svijetlo polje po redu, oblik s vlastitom rotacijom, rotacija po stupcima)
      L7     broj tamnih polja raste po redu (0,1,2 s desna)
      L8     Latin + dijagonala / isti oblik rotira + šahovnica
      L9     Latin + šahovnica + rotacija raste za 90° po redu i po stupcu (0/90/180/270, pa opet 0)
      L10    Latin + redovi izmjenjuju ispunu + rotacija raste za 90° po ćeliji u redoslijedu čitanja /
             Latin + šahovnica + svaki oblik ima svoju rotacijsku ljestvicu (tri nezavisna pravila)
  - zapisuje data/question_bank_seed.json

Idempotentno. Upotreba:
  python tools/rebalance_bank.py                 # output/pallas.db
  python tools/rebalance_bank.py --db /var/data/pallas.db
"""
import argparse
import json
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLS = ["category_slug", "difficulty", "stem", "options_json", "correct_index", "rule", "derivation", "why_wrong_json", "grid_json"]

# (LIKE uzorak na rule, popis ciljnih razina; ako je 2 razine -> redovi se dijele na pola po id-u)
MATRIX_LADDER = [
    ("The shape stays the same, but the fill alternates%", [1]),
    ("Each row has its own shape%", [1]),
    ("Each column has its own shape%", [2]),
    ("Each column has its own shape, and whole rows alternate fill%", [2]),
    ("Each shape appears exactly once in every row and every column.%", [3]),
    ("Each shape appears exactly once per row and column, and whole rows alternate fill%", [3]),
    ("Each shape appears exactly once per row and column, and whole columns alternate fill%", [4]),
    ("Shapes Latin Square. ONE full column is dark.%", [4]),
    ("Each shape appears exactly once per row and column. One shape is always dark%", [4]),
    ("Each shape appears exactly once per row and column. The fill alternates%", [5, 6]),
    ("In each row exactly one cell is light%", [5]),
    ("Each shape appears exactly once per row and column, the fill alternates in a checkerboard pattern, and each shape keeps the same rotation%", [5]),
    ("Three patterns combine: each shape appears once per row and column, whole rows alternate fill (light, dark, light), and each row turns its shapes 90%", [5]),
    ("Each shape appears exactly once per row and column, and each column turns every shape%", [6]),
    ("Each shape appears exactly once per row and column, the fill alternates in a checkerboard pattern, and each column turns its shapes%", [6]),
    ("Each row has one more dark cell than the row above%", [7]),
    ("Shapes Latin Square. Diagonal pattern.%", [7, 8]),
    ("All cells hold the same shape%", [8]),
    ("Each shape appears exactly once per row and column, the fill alternates in a checkerboard pattern, and every step to the right or down%", [9]),
    ("Each shape appears exactly once per row and column, whole rows alternate fill (light, dark, light), and the shape turns 90%", [10]),
    ("Three patterns combine: each shape appears once per row/column, each rotation angle follows its own pattern%", [9, 10]),
    ("Shapes follow a progression through the grid.%", [5]),
]


# sequences: (tocan rule ili LIKE uzorak, razina)
SEQUENCE_LADDER = [
    ("Add 2 each time.", 1),
    ("Add 3 each time.", 1),
    ("Add 4 each time.", 1),
    ("Add 5 each time.", 1),
    ("Add 6 each time.", 2),
    ("Add 7 each time.", 2),
    ("Add 8 each time.", 2),
    ("Subtract % each time.", 2),
    ("Add %, then add %, alternating.", 2),
    ("Add %, then subtract %, alternating.", 3),
    ("Multiply by 2.", 3),
    ("Multiply by 3.", 3),
    ("Divide by % each time.", 3),
    ("Multiply by %, then add %.", 4),
    ("Multiply by 2, then subtract 1.", 4),
    ("Multiply by 3, then subtract 2.", 4),
    ("Add %, then multiply by 2, alternating.", 4),
    ("Perfect squares%", 5),
    ("Add the previous two terms to get the next number.", 5),
    ("Differences increase by 1 each time%", 6),
    ("Multiply by increasing factor, add increasing integer.", 7),
    ("Two interleaved sequences: odd positions add %, even positions multiply by 2.", 7),
    ("Perfect cubes (n\u00b3).", 7),
    ("Add previous two terms plus incrementing offset.", 8),
    ("Multiply by 2, then subtract %, then %", 8),
    ("Alternate between multiply by % and add increasing number.", 9),
    ("Multiply alternately by % and by %.", 9),
    ("Square numbers with an incrementing offset.", 10),
    ("Add consecutive squares%", 10),
]


def dedupe_bank(con):
    """Ukloni duplikate pitanja (za matrice ista mreza; za ostale isti stem, bez obzira na redoslijed opcija)."""
    removed = 0
    cur = con.execute(
        "DELETE FROM question_bank WHERE id NOT IN ("
        " SELECT MIN(id) FROM question_bank GROUP BY category_slug, stem,"
        " CASE WHEN category_slug = 'matrices' THEN grid_json ELSE '' END, options_json, correct_index)"
    )
    removed += cur.rowcount
    # matrice: ista mreza (s razlicitim redoslijedom opcija) je isto pitanje -> zadrzi jedno
    cur = con.execute(
        "DELETE FROM question_bank WHERE category_slug = 'matrices' AND id NOT IN ("
        " SELECT MIN(id) FROM question_bank WHERE category_slug = 'matrices' GROUP BY grid_json)"
    )
    removed += cur.rowcount
    # ostale kategorije: isti stem s drugacijim redoslijedom opcija je isto pitanje -> zadrzi jedno
    cur = con.execute(
        "DELETE FROM question_bank WHERE category_slug != 'matrices' AND id NOT IN ("
        " SELECT MIN(id) FROM question_bank WHERE category_slug != 'matrices' GROUP BY category_slug, stem)"
    )
    removed += cur.rowcount
    return removed


def reladder_matrices(con):
    changed = 0
    for pattern, targets in MATRIX_LADDER:
        ids = [r[0] for r in con.execute(
            "SELECT id FROM question_bank WHERE category_slug = 'matrices' AND rule LIKE ? ORDER BY id", (pattern,)
        ).fetchall()]
        if not ids:
            continue
        if len(targets) == 1:
            for tid in ids:
                changed += con.execute("UPDATE question_bank SET difficulty = ? WHERE id = ? AND difficulty != ?", (targets[0], tid, targets[0])).rowcount
        else:
            half = len(ids) // 2
            for i, tid in enumerate(ids):
                lvl = targets[0] if i < half else targets[1]
                changed += con.execute("UPDATE question_bank SET difficulty = ? WHERE id = ? AND difficulty != ?", (lvl, tid, lvl)).rowcount
    return changed


def reladder_sequences(con):
    changed = 0
    for pattern, lvl in SEQUENCE_LADDER:
        changed += con.execute(
            "UPDATE question_bank SET difficulty = ? WHERE category_slug = 'sequences' AND rule LIKE ? AND difficulty != ?",
            (lvl, pattern, lvl),
        ).rowcount
    return changed


def export_seed(con, path):
    rows = [list(r) for r in con.execute(f"SELECT {','.join(COLS)} FROM question_bank ORDER BY category_slug, difficulty, id").fetchall()]
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"columns": COLS, "rows": rows}, f, ensure_ascii=False, separators=(",", ":"))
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
    # sequences ladder
    changes += reladder_sequences(con)
    # matrices ladder
    changes += reladder_matrices(con)
    # ukloni tocne duplikate (npr. stari analogni parovi koji su se ponavljali)
    removed_dups = dedupe_bank(con)
    con.commit()

    after = con.execute("SELECT COUNT(*) FROM question_bank").fetchone()[0]
    n = export_seed(con, args.seed)
    print(f"redaka promijenjeno: {changes} | uklonjeno duplikata: {removed_dups} | ukupno pitanja: {before} -> {after} | seed: {n} pitanja -> {args.seed}")
    for cat in ("sequences", "analogies", "matrices", "working_memory", "processing_speed"):
        dist = con.execute("SELECT difficulty, COUNT(*) FROM question_bank WHERE category_slug = ? GROUP BY difficulty ORDER BY difficulty", (cat,)).fetchall()
        print(f"  {cat}: " + ", ".join(f"L{d}:{c}" for d, c in dist))
    con.close()


if __name__ == "__main__":
    main()

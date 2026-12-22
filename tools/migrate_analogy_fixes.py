#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Ispravak dvojbenih analogija (preklapanje tocnog odgovora s distraktorom).

Npr. 'compass : navigate :: clock : ?' imao je i 'time' i 'measure' kao plauzibilne odgovore,
'knife : cut :: pen : ?' i 'write' i 'draw', 'dentist : drill :: barber : ?' i 'scissors' i 'razor'.
Svaka stavka se zamjenjuje istim odnosom, ali s opcijama u kojima je tocan odgovor jedinstven.

Idempotentno: trazi po starom stemu; ako ga nema (vec je ispravljeno) preskace.
Nakon ovoga pokrenuti: python tools/rebalance_bank.py
"""
import argparse
import json
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# old_stem, new_stem (ili None), opcije (tocan odgovor + 3 distraktora), rule (ili None = zadrzi postojecu)
FIXES = [
    ("spoon : eat :: hammer : ?", None,
     ["build", "paint", "cook", "measure"], None),
    ("knife : cut :: pen : ?", None,
     ["write", "read", "erase", "type"], None),
    ("ladder : climb :: elevator : ?", "bicycle : ride :: car : ?",
     ["drive", "fly", "swim", "sail"], "A bicycle is used to ride; a car is used to drive."),
    ("needle : sew :: pencil : ?", None,
     ["draw", "type", "read", "measure"], None),
    ("compass : navigate :: clock : ?", "compass : navigate :: ruler : ?",
     ["measure", "weigh", "cut", "heat"], "A compass is used to navigate; a ruler is used to measure."),
    ("telescope : stars :: microscope : ?", None,
     ["cells", "atoms", "oceans", "galaxies"], None),
    ("scissors : cut :: stapler : ?", None,
     ["bind", "fold", "punch", "boil"], None),
    ("difficult : hard :: easy : ?", None,
     ["simple", "demanding", "complex", "tricky"], None),
    ("loud : noisy :: quiet : ?", None,
     ["silent", "booming", "deafening", "blaring"], None),
    ("brave : courageous :: cowardly : ?", None,
     ["fearful", "bold", "daring", "heroic"], None),
    ("generous : giving :: selfish : ?", None,
     ["greedy", "kind", "charitable", "selfless"], None),
    ("farmer : plow :: miner : ?", None,
     ["pickaxe", "helmet", "lantern", "ladder"], None),
    ("blacksmith : anvil :: potter : ?", None,
     ["wheel", "mold", "loom", "clay"], None),
    ("surgeon : scalpel :: carpenter : ?", "surgeon : scalpel :: sculptor : ?",
     ["chisel", "easel", "palette", "canvas"], None),
    ("dentist : drill :: barber : ?", None,
     ["scissors", "stethoscope", "scalpel", "trowel"], None),
    ("photographer : camera :: painter : ?", None,
     ["brush", "scalpel", "trowel", "stethoscope"], None),
    ("fisherman : net :: hunter : ?", None,
     ["rifle", "stethoscope", "trowel", "gavel"], None),
    ("florist : shears :: chef : ?", None,
     ["cleaver", "sextant", "trowel", "compass"], None),
    ("chef : knife :: barber : ?", None,
     ["razor", "scalpel", "trowel", "stethoscope"], None),
    ("carpenter : saw :: tailor : ?", None,
     ["scissors", "scalpel", "trowel", "gavel"], None),
    ("belligerent : combative :: pacifist : ?", "belligerent : combative :: peaceful : ?",
     ["tranquil", "warlike", "aggressive", "hostile"], None),
]


def main():
    ap = argparse.ArgumentParser(description="Ispravak dvojbenih analogija")
    ap.add_argument("--db", default=os.getenv("DB_PATH", os.path.join(ROOT, "output", "pallas.db")))
    args = ap.parse_args()
    if not os.path.exists(args.db):
        sys.exit(f"Baza ne postoji: {args.db}")
    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    fixed = 0
    skipped = 0
    for old_stem, new_stem, opts, rule in FIXES:
        target_stem = new_stem or old_stem
        row = con.execute(
            "SELECT id, stem, rule, options_json, correct_index FROM question_bank WHERE category_slug = 'analogies' AND stem = ?",
            (old_stem,),
        ).fetchone()
        if not row:
            skipped += 1
            continue
        correct = opts[0]
        assert len(opts) == 4 and len(set(opts)) == 4 and correct in opts
        new_rule = rule or row["rule"]
        if (row["stem"] == target_stem and row["options_json"] == json.dumps(opts)
                and row["correct_index"] == opts.index(correct) and row["rule"] == new_rule):
            skipped += 1
            continue
        if new_stem:
            clash = con.execute(
                "SELECT 1 FROM question_bank WHERE category_slug = 'analogies' AND stem = ? AND id != ?",
                (new_stem, row["id"]),
            ).fetchone()
            assert not clash, f"novi stem vec postoji: {new_stem}"
        con.execute(
            "UPDATE question_bank SET stem = ?, options_json = ?, correct_index = ?, rule = ? WHERE id = ?",
            (target_stem, json.dumps(opts), opts.index(correct), new_rule, row["id"]),
        )
        fixed += 1
    con.commit()
    con.close()
    print(f"analogije ispravljene: {fixed} | vec ispravljeno/preskoceno: {skipped}")
    print("Sada pokreni: python tools/rebalance_bank.py")


if __name__ == "__main__":
    main()

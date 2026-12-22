#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Ispravak ostale 4 sekcije u question_bank (sequences/analogies/working_memory/processing_speed).

Sto radi:
  - analogies: brise duplikate po stemu (isti analogijski par se pojavljivao i po 8 puta s drugacijim
    redoslijedom opcija), parove razina (1/2, 3/4, 5/6) dijeli na pola i ispravlja pravilo za L9
    parove koji nisu sinonimi (npr. monarchy : king :: democracy : ?).
  - working_memory: L8 i L9 su bile iste tezine (isti generator) -> generira nove L8 (5 brojeva,
    zbrojevi) i L9 (6 brojeva, umnozak prvog i zadnjeg ili zbroj prvog, drugog i zadnjeg).
  - processing_speed: baca stari mix (isti tipovi racuna na svim razinama) i generira 40 pitanja
    po razini, svaka razina ima svoju vrstu racuna (L1 zbroj/razlika do 20 ... L10 a*b - c*d).

Idempotentno po sadrzaju. Nakon ovoga pokrenuti: python tools/rebalance_bank.py
"""
import argparse
import json
import os
import random
import sqlite3
import sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import enrich_bank as eb  # noqa: E402

ROOT = os.path.dirname(HERE)

ANALOGY_RULE_FIXES = {
    "monarchy : king :: democracy : ?": "A monarchy is led by a king; a democracy is led by the answer.",
    "symphony : movements :: novel : ?": "A symphony is divided into movements; a novel is divided into the answer.",
    "skeleton : bones :: framework : ?": "A skeleton is made of bones; a framework is made of the answer.",
    "soliloquy : speech :: dialogue : ?": "A soliloquy is a type of speech; a dialogue is a type of the answer.",
    "herbivore : plants :: carnivore : ?": "A herbivore eats plants; a carnivore eats the answer.",
    "archipelago : islands :: constellation : ?": "An archipelago is a group of islands; a constellation is a group of the answer.",
    "cartographer : maps :: lexicographer : ?": "A cartographer makes maps; a lexicographer makes the answer.",
    "velocity : speed :: mass : ?": "Velocity and speed are close in meaning; mass and the answer are close in meaning.",
}

INSERT_SQL = (
    "INSERT INTO question_bank (category_slug, difficulty, stem, options_json, correct_index, rule, derivation, why_wrong_json, grid_json) "
    "VALUES (?,?,?,?,?,?,?,?,?)"
)


def fix_analogy_rules(con):
    changed = 0
    for stem, rule in ANALOGY_RULE_FIXES.items():
        changed += con.execute(
            "UPDATE question_bank SET rule = ? WHERE category_slug = 'analogies' AND stem = ? "
            "AND rule LIKE 'A and B are synonyms. C and the answer%'",
            (rule, stem),
        ).rowcount
    return changed


def dedupe_balance_analogies(con):
    """Jedan redak po stemu + ravnomjeran raspored zajednickih parova u parovima razina."""
    rows = con.execute(
        "SELECT id, stem, difficulty FROM question_bank WHERE category_slug = 'analogies' ORDER BY difficulty, id"
    ).fetchall()
    by_stem = OrderedDict()
    for tid, stem, lvl in rows:
        by_stem.setdefault(stem, []).append((tid, lvl))
    keep = {stem: min(items, key=lambda t: (t[1], t[0])) for stem, items in by_stem.items()}

    new_level = {}
    for lo, hi in [(1, 2), (3, 4), (5, 6)]:
        shared = []
        lo_only = hi_only = 0
        for stem, items in by_stem.items():
            lv = {l for _, l in items}
            if lv == {lo}:
                lo_only += 1
            elif lv == {hi}:
                hi_only += 1
            elif len(lv) > 1 and lv <= {lo, hi}:
                shared.append(stem)
        shared.sort(key=lambda s: keep[s][0])
        total = lo_only + hi_only + len(shared)
        target_lo = (total + 1) // 2
        give_lo = max(0, min(len(shared), target_lo - lo_only))
        for i, stem in enumerate(shared):
            new_level[stem] = lo if i < give_lo else hi

    removed = 0
    for stem, items in by_stem.items():
        kid = keep[stem][0]
        for tid, _ in items:
            if tid != kid:
                con.execute("DELETE FROM question_bank WHERE id = ?", (tid,))
                removed += 1
    moved = 0
    for stem, lvl in new_level.items():
        kid = keep[stem][0]
        moved += con.execute(
            "UPDATE question_bank SET difficulty = ? WHERE id = ? AND difficulty != ?", (lvl, kid, lvl)
        ).rowcount
    return removed, moved


def _wm_item(rng, level):
    if level == 8:
        length = 5
        sequence = [rng.randint(2, 9) for _ in range(length)]
        op = rng.choice(["sum_endpoints", "sum_middle"])
        if op == "sum_endpoints":
            correct = str(sequence[0] + sequence[-1])
            desc = "the sum of the first and last numbers"
            detail = f"{sequence[0]} + {sequence[-1]} = {correct}"
        else:
            correct = str(sequence[1] + sequence[2] + sequence[3])
            desc = "the sum of the three middle numbers"
            detail = f"{sequence[1]} + {sequence[2]} + {sequence[3]} = {correct}"
    else:  # level == 9
        length = 6
        sequence = [rng.randint(2, 9) for _ in range(length)]
        op = rng.choice(["product_ends", "sum_first_second_last"])
        if op == "product_ends":
            correct = str(sequence[0] * sequence[-1])
            desc = "the product of the first and last numbers"
            detail = f"{sequence[0]} \u00d7 {sequence[-1]} = {correct}"
        else:
            correct = str(sequence[0] + sequence[1] + sequence[-1])
            desc = "the sum of the first, second, and last numbers"
            detail = f"{sequence[0]} + {sequence[1]} + {sequence[-1]} = {correct}"
    stem = f"{', '.join(map(str, sequence))} ||| What is {desc}?"
    rule = f"In the sequence, {detail}."
    cor = int(correct)
    opts = [correct]
    deltas = [-5, -3, -2, -1, 1, 2, 3, 5, 8, 10]
    rng.shuffle(deltas)
    for d in deltas:
        if len(opts) >= 4:
            break
        o = str(cor + d)
        if cor + d >= 0 and o not in opts:
            opts.append(o)
    rng.shuffle(opts)
    return {
        "category_slug": "working_memory", "difficulty": level, "stem": stem,
        "options_json": json.dumps(opts), "correct_index": opts.index(correct),
        "rule": rule, "derivation": "", "why_wrong_json": "{}", "grid_json": "[]",
    }


def rebuild_working_memory_hard(con):
    con.execute("DELETE FROM question_bank WHERE category_slug = 'working_memory' AND difficulty IN (8, 9)")
    rng = random.Random(20261227)
    seen = set()
    added = 0
    for level, count in ((8, 30), (9, 30)):
        got = 0
        tries = 0
        while got < count and tries < 5000:
            tries += 1
            it = _wm_item(rng, level)
            if it["stem"] in seen:
                continue
            seen.add(it["stem"])
            con.execute(INSERT_SQL, (it["category_slug"], it["difficulty"], it["stem"], it["options_json"],
                                     it["correct_index"], it["rule"], it["derivation"], it["why_wrong_json"], it["grid_json"]))
            got += 1
            added += 1
    return added


def rebuild_processing_speed(con):
    con.execute("DELETE FROM question_bank WHERE category_slug = 'processing_speed'")
    rng = random.Random(20261226)
    items = eb.gen_processing_speed(rng)
    stems = [it["stem"] for it in items]
    assert len(stems) == len(set(stems)) == 400, len(stems)
    con.executemany(
        INSERT_SQL,
        [(it["category_slug"], it["difficulty"], it["stem"], it["options_json"], it["correct_index"],
          it["rule"], it["derivation"], it["why_wrong_json"], it["grid_json"]) for it in items],
    )
    return len(items)


def main():
    ap = argparse.ArgumentParser(description="Ispravak ostale 4 sekcije u question_bank")
    ap.add_argument("--db", default=os.getenv("DB_PATH", os.path.join(ROOT, "output", "pallas.db")))
    args = ap.parse_args()
    if not os.path.exists(args.db):
        sys.exit(f"Baza ne postoji: {args.db}")
    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    fixed = fix_analogy_rules(con)
    removed, moved = dedupe_balance_analogies(con)
    wm = rebuild_working_memory_hard(con)
    ps = rebuild_processing_speed(con)
    con.commit()
    con.close()
    print(f"analogies: pravila ispravljena {fixed}, uklonjeno duplikata {removed}, premjesteno {moved}")
    print(f"working_memory L8/L9: novih {wm} | processing_speed: novih {ps}")
    print("Sada pokreni: python tools/rebalance_bank.py")


if __name__ == "__main__":
    main()

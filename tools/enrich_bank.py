#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Obogacuje question_bank novim tipovima pitanja (bez brisanja postojecih).

Sto dodaje:
  - matrices: 8 novih tipova (red/kolona-oblik+šahovnica, Latin+ispuna po redovima/stupcima,
              rotacija po stupcima, isti oblik rotira+šahovnica, jedno svijetlo polje po redu,
              broj tamnih polja raste po redu) -> ~112 pitanja
  - sequences: 11 novih obitelji pravila (oduzimanje, naizmjenicno +a/+b, dijeljenje, +a/×2,
               kvadrati, zbroj prethodna dva, ×2-1, razlike rastu, isprepletene +a/×2, kubovi, ×3-2)
  - processing_speed: 8 novih tipova (a+b+c, a-b-c, a×2-b, a×3+b, dijeljenje, a+b×c, a×b-c, a×b+c×d)
  - analogies: 70 novih rucno odabranih analogija s vlastitim pravilom

Idempotentno: preskace pitanja koja vec postoje (isti stem, odnosno ista mreza+opcije za matrice).
Na kraju zapisuje data/question_bank_seed.json.

Upotreba:
  python tools/enrich_bank.py                 # output/pallas.db
  python tools/enrich_bank.py --db /var/data/pallas.db
"""
import argparse
import json
import os
import random
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLS = ["category_slug", "difficulty", "stem", "options_json", "correct_index", "rule", "derivation", "why_wrong_json", "grid_json"]

SHAPES = ["circle", "square", "triangle", "pentagon", "diamond", "star"]
# Oblici kod kojih je rotacija vizualno vidljiva (krug/kvadrat/dijamant izgledaju isto pod 90/180)
# hexagon izostavljen: pravilni sesterokut izgleda isto pod 0 i 180 (r0 == r180, r90 == r270)
ROT_SHAPES = ["triangle", "pentagon", "star", "arrow", "drop"]


def tok(shape, fill="light", rot=None):
    if rot is None:
        return f"{shape}_{fill}"
    return f"{shape}_r{rot}_{fill}"


def pick3(candidates, answer, rng):
    """Vrati 3 razlicite pogresne opcije iz kandidata (int ili str)."""
    out = []
    for c in candidates:
        if c != answer and c not in out:
            out.append(c)
        if len(out) == 3:
            return out
    # dopuni po potrebi (samo za brojeve)
    if isinstance(answer, int):
        k = 1
        while len(out) < 3:
            for c in (answer + k, answer - k):
                if c != answer and c not in out and len(out) < 3:
                    out.append(c)
            k += 1
    else:
        k = 1
        base = [f"{answer}{k}" for k in range(1, 5)]
        for c in base:
            if len(out) < 3 and c not in out:
                out.append(c)
    return out[:3]


# =====================================================================
# MATRICES
# =====================================================================

def _vis_key(token):
    """Vizualni identitet tokena: rotacija se ignorira za simetricne oblike."""
    parts = token.split("_")
    shape = parts[0]
    fill = parts[-1]
    rot = 0
    if len(parts) == 3 and parts[1].startswith("r") and parts[1][1:].isdigit():
        rot = int(parts[1][1:])
    if shape not in ROT_SHAPES:
        rot = 0
    return (shape, fill, rot)


def _mat_item(level, cells, correct, distractors, rule, rng):
    options = [correct] + distractors
    assert len(set(options)) == 4, options
    assert len({_vis_key(o) for o in options}) == 4, ("vizualno iste opcije", options)
    rng.shuffle(options)
    return {
        "category_slug": "matrices", "difficulty": level,
        "stem": "What shape belongs in the missing cell?",
        "options_json": json.dumps(options), "correct_index": options.index(correct),
        "rule": rule, "derivation": "", "why_wrong_json": "{}",
        "grid_json": json.dumps(cells),
    }


def _latin(r, c, shapes):
    return shapes[(c + r) % 3]


def matrix_row_checker(rng):
    shapes = rng.sample(SHAPES, 3)
    cells = [[tok(shapes[r], "light" if (r + c) % 2 == 0 else "dark") for c in range(3)] for r in range(3)]
    cells[2][2] = "?"
    correct = tok(shapes[2], "light")
    dist = [tok(shapes[2], "dark"), tok(shapes[0], "light"), tok(shapes[1], "light")]
    rule = "Each row has its own shape, and the fill alternates light and dark in a checkerboard pattern."
    return _mat_item(1, cells, correct, dist, rule, rng)


def matrix_col_checker(rng):
    shapes = rng.sample(SHAPES, 3)
    cells = [[tok(shapes[c], "light" if (r + c) % 2 == 0 else "dark") for c in range(3)] for r in range(3)]
    cells[2][2] = "?"
    correct = tok(shapes[2], "light")
    dist = [tok(shapes[2], "dark"), tok(shapes[0], "light"), tok(shapes[1], "light")]
    rule = "Each column has its own shape, and the fill alternates light and dark in a checkerboard pattern."
    return _mat_item(2, cells, correct, dist, rule, rng)


def matrix_latin_row_fill(rng):
    shapes = rng.sample(SHAPES, 3)
    cells = [[tok(_latin(r, c, shapes), "dark" if r == 1 else "light") for c in range(3)] for r in range(3)]
    cells[2][2] = "?"
    correct = tok(_latin(2, 2, shapes), "light")
    dist = [tok(shapes[1], "dark"), tok(shapes[0], "light"), tok(shapes[2], "light")]
    rule = "Each shape appears exactly once per row and column, and whole rows alternate fill: light, dark, light."
    return _mat_item(3, cells, correct, dist, rule, rng)


def matrix_latin_col_fill(rng):
    shapes = rng.sample(SHAPES, 3)
    cells = [[tok(_latin(r, c, shapes), "dark" if c == 1 else "light") for c in range(3)] for r in range(3)]
    cells[2][2] = "?"
    correct = tok(_latin(2, 2, shapes), "light")
    dist = [tok(shapes[1], "dark"), tok(shapes[0], "light"), tok(shapes[2], "light")]
    rule = "Each shape appears exactly once per row and column, and whole columns alternate fill: light, dark, light."
    return _mat_item(4, cells, correct, dist, rule, rng)


def matrix_latin_col_rot(rng):
    shapes = rng.sample(ROT_SHAPES, 3)
    rots = [0, 90, 180]
    cells = [[tok(_latin(r, c, shapes), "light", rots[c]) for c in range(3)] for r in range(3)]
    cells[2][2] = "?"
    correct = tok(_latin(2, 2, shapes), "light", 180)
    dist = [tok(_latin(2, 2, shapes), "light", 90), tok(_latin(2, 2, shapes), "light", 0), tok(shapes[0], "light", 180)]
    if correct.startswith(shapes[0]):
        dist[2] = tok(shapes[2], "light", 180)
    rule = "Each shape appears exactly once per row and column, and each column turns every shape 90° clockwise more than the previous one (column 1: 0°, column 2: 90°, column 3: 180°)."
    return _mat_item(5, cells, correct, dist, rule, rng)


def matrix_same_rot_checker(rng):
    s = rng.choice(ROT_SHAPES)
    cells = [[tok(s, "light" if (r + c) % 2 == 0 else "dark", ((r + c) * 90) % 360) for c in range(3)] for r in range(3)]
    cells[2][2] = "?"
    correct = tok(s, "light", 0)
    dist = [tok(s, "light", 90), tok(s, "light", 270), tok(s, "dark", 0)]
    rule = "All cells hold the same shape; it turns 90° clockwise from one cell to the next (left to right, then top to bottom), and the fill alternates in a checkerboard pattern."
    return _mat_item(6, cells, correct, dist, rule, rng)


def matrix_one_light_row(rng):
    shapes = rng.sample(SHAPES, 3)
    cells = [[tok(_latin(r, c, shapes), "light" if c == r else "dark") for c in range(3)] for r in range(3)]
    cells[2][2] = "?"
    correct = tok(_latin(2, 2, shapes), "light")
    dist = [tok(_latin(2, 2, shapes), "dark"), tok(_latin(0, 2, shapes), "light"), tok(_latin(1, 2, shapes), "dark")]
    rule = "In each row exactly one cell is light, and the light cell moves one column to the right in each new row (first row: column 1, second row: column 2, third row: column 3)."
    return _mat_item(7, cells, correct, dist, rule, rng)


def matrix_dark_from_right(rng):
    shapes = rng.sample(SHAPES, 3)
    cells = []
    for r in range(3):
        row = []
        for c in range(3):
            dark = c >= 3 - r  # red 0: nista, red 1: zadnji stupac, red 2: zadnja dva
            row.append(tok(_latin(r, c, shapes), "dark" if dark else "light"))
        cells.append(row)
    cells[2][2] = "?"
    correct = tok(_latin(2, 2, shapes), "dark")
    dist = [tok(_latin(2, 2, shapes), "light"), tok(_latin(0, 2, shapes), "dark"), tok(_latin(1, 2, shapes), "light")]
    rule = "Each row has one more dark cell than the row above, filling from the right: the first row has no dark cells, the second row has its rightmost cell dark, and the third row has its middle and right cells dark."
    return _mat_item(8, cells, correct, dist, rule, rng)


def matrix_col_own_row_fill(rng):
    """L2: svaki stupac ima svoj oblik, a cijeli redovi izmjenjuju ispunu (light, dark, light)."""
    shapes = rng.sample(SHAPES, 3)
    cells = [[tok(shapes[c], "dark" if r == 1 else "light") for c in range(3)] for r in range(3)]
    cells[2][2] = "?"
    correct = tok(shapes[2], "light")
    dist = [tok(shapes[2], "dark"), tok(shapes[0], "light"), tok(shapes[1], "light")]
    rule = "Each column has its own shape, and whole rows alternate fill: light, dark, light."
    return _mat_item(2, cells, correct, dist, rule, rng)


def matrix_latin_one_shape_dark(rng):
    """L4: Latin kvadrat + jedan od tri oblika je uvijek tamne ispune."""
    shapes = rng.sample(SHAPES, 3)
    dark_shape = rng.choice(shapes)
    def fill_of(s):
        return "dark" if s == dark_shape else "light"
    cells = [[tok(_latin(r, c, shapes), fill_of(_latin(r, c, shapes))) for c in range(3)] for r in range(3)]
    missing = _latin(2, 2, shapes)
    fill = fill_of(missing)
    other_fill = "light" if fill == "dark" else "dark"
    cells[2][2] = "?"
    correct = tok(missing, fill)
    wrong_shapes = [x for x in shapes if x != missing]
    dist = [tok(missing, other_fill), tok(wrong_shapes[0], fill_of(wrong_shapes[0])), tok(wrong_shapes[1], fill_of(wrong_shapes[1]))]
    rule = "Each shape appears exactly once per row and column. One shape is always dark; the other two are always light."
    return _mat_item(4, cells, correct, dist, rule, rng)


MATRIX_GENS = [(matrix_row_checker, 14), (matrix_col_checker, 14), (matrix_col_own_row_fill, 14), (matrix_latin_row_fill, 14),
               (matrix_latin_col_fill, 14), (matrix_latin_one_shape_dark, 14), (matrix_latin_col_rot, 14),
               (matrix_same_rot_checker, 14), (matrix_one_light_row, 14), (matrix_dark_from_right, 14)]


# --- teski tipovi za L9/L10 (tri pravila) ---
# L9: Latin + sah-ispuna + rotacija raste za 90 po svakom koraku desno ili dolje (0, 90, 180, 270, pa opet 0).
# Rotacija se NE moze prepisati iz susjednih polja (u redu/koloni su 180 i 270), mora se prepoznati pravilo.

def matrix_latin_rot_progression(rng):
    """L9: Latin + sah-ispuna + +90 po svakom koraku desno ili dolje."""
    shapes = rng.sample(ROT_SHAPES, 3)
    cells = []
    for r in range(3):
        row = []
        for c in range(3):
            rot = ((r + c) * 90) % 360
            fill = "light" if (r + c) % 2 == 0 else "dark"
            row.append(tok(_latin(r, c, shapes), fill, rot))
        cells.append(row)
    missing = _latin(2, 2, shapes)
    cells[2][2] = "?"
    correct = tok(missing, "light", 0)
    wrong_shape = shapes[0] if shapes[0] != missing else shapes[2]
    dist = [tok(missing, "light", 90), tok(missing, "dark", 0), tok(wrong_shape, "light", 0)]
    rule = ("Each shape appears exactly once per row and column, the fill alternates in a checkerboard pattern, and every step to the right or down "
            "turns the shape 90\u00b0 clockwise (after 270\u00b0 it starts again at 0\u00b0).")
    return _mat_item(9, cells, correct, dist, rule, rng)


def matrix_three_rowfill_rot_progression(rng):
    """L10: Latin + cijeli redovi izmjenjuju ispunu (L, D, L) + rotacija +90 po celiji u redoslijedu citanja."""
    shapes = rng.sample(ROT_SHAPES, 3)
    cells = []
    for r in range(3):
        row = []
        for c in range(3):
            rot = ((3 * r + c) * 90) % 360
            fill = "dark" if r == 1 else "light"
            row.append(tok(_latin(r, c, shapes), fill, rot))
        cells.append(row)
    missing = _latin(2, 2, shapes)
    cells[2][2] = "?"
    correct = tok(missing, "light", 0)
    wrong_shape = shapes[0] if shapes[0] != missing else shapes[2]
    dist = [tok(missing, "light", 90), tok(missing, "dark", 0), tok(wrong_shape, "light", 0)]
    rule = ("Three patterns combine: each shape appears once per row and column, whole rows alternate fill (light, dark, light), "
            "and the shape turns 90\u00b0 clockwise from one cell to the next (left to right, then top to bottom).")
    return _mat_item(10, cells, correct, dist, rule, rng)


HARD_MATRIX_GENS = [(matrix_latin_rot_progression, 20), (matrix_three_rowfill_rot_progression, 16)]


# =====================================================================
# SEQUENCES
# =====================================================================

def _seq_item(level, terms, answer, rule, cands, rng):
    opts = [answer] + pick3(cands, answer, rng)
    assert len(set(opts)) == 4 and answer not in opts[1:], (terms, answer, opts)
    rng.shuffle(opts)
    return {
        "category_slug": "sequences", "difficulty": level,
        "stem": "What number comes next in the sequence: " + ", ".join(str(t) for t in terms) + ", ?",
        "options_json": json.dumps(opts), "correct_index": opts.index(answer),
        "rule": rule, "derivation": "", "why_wrong_json": "{}", "grid_json": "[]",
    }


def gen_sequences(rng):
    items = []

    def add(level, terms, answer, rule, cands):
        items.append(_seq_item(level, terms, answer, rule, cands, rng))

    # S1 (L2): Subtract N each time (10)
    for step in range(3, 13):
        start = 40 + step * 3 + rng.randint(0, 6)
        terms = [start - i * step for i in range(5)]
        ans = start - 5 * step
        add(2, terms, ans, f"Subtract {step} each time.", [ans + step, ans - step, ans + 1, ans - 1, ans + 2])

    # S2 (L2): Add a, then add b, alternating (10)
    combos = [(2, 3), (2, 4), (3, 4), (2, 5), (3, 5), (4, 5), (2, 6), (3, 6), (4, 6), (5, 6)]
    for a, b in combos:
        t = [rng.randint(1, 9)]
        for k in range(1, 5):
            t.append(t[-1] + (a if (k - 1) % 2 == 0 else b))
        ans = t[-1] + a
        add(2, t, ans, f"Add {a}, then add {b}, alternating.", [ans - a, ans + b, ans + 1, ans - 1, ans + a])

    # S3 (L3): Divide by 2 / 3 (10)
    for div in (2, 3):
        for mult in (1, 2, 3, 4, 5, 6):
            start = mult * (div ** 5)
            if start > 900:
                continue
            terms = [start // (div ** i) for i in range(5)]
            ans = start // (div ** 5)
            add(3, terms, ans, f"Divide by {div} each time.", [ans * div, ans + div, ans - 1, ans + 1, ans + mult])

    # S4 (L4): Add a, then multiply by 2, alternating (10)
    for i, a in enumerate([2, 2, 3, 3, 4, 4, 5, 5, 2, 3]):
        t0 = 2 + (i * 3) % 7
        t = [t0]
        for k in range(1, 5):
            t.append(t[-1] + a if (k - 1) % 2 == 0 else t[-1] * 2)
        ans = t[-1] + a
        add(4, t, ans, f"Add {a}, then multiply by 2, alternating.", [t[-1] * 2, ans + 1, ans - a, ans + 2, ans - 2])

    # S5 (L5): Perfect squares (10)
    for k0 in (1, 1, 2, 2, 3, 3, 4, 4, 5, 5):
        k = k0 + rng.randint(0, 2)
        terms = [(k + i) ** 2 for i in range(5)]
        ans = (k + 5) ** 2
        add(5, terms, ans, "Perfect squares; the gaps between terms are consecutive odd numbers.", [ans - 1, ans + 2, terms[-1] + 10, ans - 5, terms[-1] + 12])

    # S6 (L5): Add the previous two terms (10)
    for i, (a, b) in enumerate([(1, 2), (2, 3), (1, 3), (2, 2), (3, 4), (1, 4), (2, 4), (3, 3), (1, 5), (2, 5)]):
        t = [a, b, a + b, a + 2 * b, 2 * a + 3 * b]
        ans = 3 * a + 5 * b
        add(5, t, ans, "Add the previous two terms to get the next number.", [t[-1] + t[-2] + 2, ans + 1, ans - 1, ans + a, ans - b])

    # S7 (L4): Multiply by 2, then subtract 1 (10) - isti tip kao S4 (x pa +/-)
    for start in range(2, 12):
        t = [start]
        for _ in range(4):
            t.append(t[-1] * 2 - 1)
        ans = t[-1] * 2 - 1
        add(4, t, ans, "Multiply by 2, then subtract 1.", [t[-1] * 2 + 1, t[-1] * 2, ans + 1, ans - 1, ans + 2])

    # S8 (L6): Differences increase by 1 each time (10)
    for i, (start, d0) in enumerate([(5, 1), (4, 1), (7, 1), (3, 2), (6, 2), (2, 2), (8, 2), (4, 3), (5, 3), (9, 1)]):
        t = [start]
        for gap in range(d0, d0 + 4):
            t.append(t[-1] + gap)
        ans = t[-1] + (d0 + 4)
        add(6, t, ans, f"Differences increase by 1 each time (+{d0}, +{d0+1}, +{d0+2}, +{d0+3}, +{d0+4}).", [t[-1] + d0 + 3, ans + 1, ans - 1, ans + 2, t[-1] + d0])

    # S9 (L7): Two interleaved sequences: odd add a, even x2 (10)
    for i in range(10):
        a = 2 + i % 3
        o0 = 1 + i % 4
        e0 = 2 + (i * 2) % 4
        t = [o0, e0, o0 + a, e0 * 2, o0 + 2 * a]
        ans = e0 * 4
        add(7, t, ans, f"Two interleaved sequences: odd positions add {a}, even positions multiply by 2.", [o0 + 3 * a, e0 * 3, ans + 2, ans - 2, e0 * 2 + 2])

    # S10 (L7): Perfect cubes (10)
    for i in range(10):
        k = 1 + i % 3
        terms = [(k + j) ** 3 for j in range(5)]
        ans = (k + 5) ** 3
        add(7, terms, ans, "Perfect cubes (n³).", [ans - 1, ans + 2, terms[-1] + 24, ans - 8, terms[-1] + 20])

    # S11 (L4): Multiply by 3, then subtract 2 (10) - isti tip kao S4
    for i in range(10):
        start = 2 + i % 4
        t = [start]
        for _ in range(4):
            t.append(t[-1] * 3 - 2)
        ans = t[-1] * 3 - 2
        add(4, t, ans, "Multiply by 3, then subtract 2.", [t[-1] * 3 + 2, t[-1] * 3, ans + 1, ans - 1, ans + 3])

    return items


def gen_sequences_extra(rng):
    """Dodatne varijante za raznolikost treninga: L3, L8, L9, L10 (po 12-16 pitanja)."""
    items = []

    def add(level, terms, answer, rule, cands):
        items.append(_seq_item(level, terms, answer, rule, cands, rng))

    # L3: Add a, then subtract b, alternating (12)
    combos = [(3, 1), (4, 1), (5, 2), (6, 2), (3, 2), (7, 2), (4, 2), (5, 3), (6, 3), (7, 3), (8, 3), (5, 1)]
    for i, (a, b) in enumerate(combos):
        t0 = 2 + (i * 2) % 8
        t = [t0]
        for k in range(1, 5):
            t.append(t[-1] + (a if (k - 1) % 2 == 0 else -b))
        ans = t[-1] + a
        add(3, t, ans, f"Add {a}, then subtract {b}, alternating.", [t[-1] - b, ans + 1, ans - 1, ans + 2, t[-1] + a + 1])

    # L8: Multiply by 2, then subtract o, o+1, o+2, ... (16)
    for i in range(16):
        start = 3 + (i % 9)
        o = 1 + (i // 9)
        t = [start]
        for k in range(1, 5):
            t.append(t[-1] * 2 - (o + k - 1))
        ans = t[-1] * 2 - (o + 4)
        add(8, t, ans, f"Multiply by 2, then subtract {o}, then {o+1}, then {o+2}, and so on.",
            [t[-1] * 2 - (o + 3), ans + 1, ans - 1, t[-1] * 2, ans + 2])

    # L9: Multiply alternately by m1 and by m2 (16)
    for (m1, m2), starts in [((2, 3), range(2, 10)), ((3, 2), range(2, 10))]:
        for s0 in starts:
            t = [s0]
            for k in range(1, 5):
                t.append(t[-1] * (m1 if (k - 1) % 2 == 0 else m2))
            ans = t[-1] * m1
            add(9, t, ans, f"Multiply alternately by {m1} and by {m2}.",
                [t[-1] * m2, ans + m1, ans - m1, t[-1] + m1, ans + 1])

    # L10: Add consecutive squares (16)
    for i in range(16):
        k0 = 1 + (i // 8)
        s0 = 1 + (i % 8)
        t = [s0]
        for k in range(k0, k0 + 4):
            t.append(t[-1] + k * k)
        ans = t[-1] + (k0 + 4) ** 2
        gaps = ", ".join("+" + str(k * k) for k in range(k0, k0 + 5))
        add(10, t, ans, f"Add consecutive squares ({gaps}).",
            [t[-1] + (k0 + 3) ** 2, ans + 1, ans - 1, ans + 2, t[-1] + (k0 + 4)])
    return items


# =====================================================================
# PROCESSING SPEED
# =====================================================================

def _ps_item(rng, level, expr, ans, cands):
    pool = []
    for c in list(cands) + [ans + 1, ans - 1, ans + 2, ans - 2, ans + 3, ans - 3, ans + 10, ans - 10]:
        if c != ans and c > 0 and c not in pool:
            pool.append(c)
        if len(pool) == 3:
            break
    opts = [str(ans)] + [str(x) for x in pool]
    assert len(set(opts)) == 4, (expr, ans, opts)
    rng.shuffle(opts)
    return {
        "category_slug": "processing_speed", "difficulty": level,
        "stem": f"Quick math: {expr} = ?",
        "options_json": json.dumps(opts), "correct_index": opts.index(str(ans)),
        "rule": f"{expr} = {ans}.", "derivation": "", "why_wrong_json": "{}", "grid_json": "[]",
    }


def gen_processing_speed(rng):
    """L1..L10: svaka razina ima DVA srodna tipa racuna (po 20 izraza), da trening ne bude jednolican."""
    items = []
    seen = set()

    def fill(level, n, make):
        got = 0
        tries = 0
        while got < n and tries < n * 80:
            tries += 1
            expr, ans, cands = make()
            if expr in seen:
                continue
            seen.add(expr)
            items.append(_ps_item(rng, level, expr, ans, cands))
            got += 1

    def l1():  # zbrajanje / oduzimanje do 20
        if rng.random() < 0.5:
            a, b = rng.randint(2, 9), rng.randint(2, 9)
            return f"{a} + {b}", a + b, [a + b + 1, a + b - 1, a + b + 2, abs(a - b), a + b + 10]
        a = rng.randint(6, 18)
        b = rng.randint(1, min(9, a - 1))
        return f"{a} - {b}", a - b, [a - b + 1, a - b - 1, a - b + 2, a + b, a - b + 10]

    def l2():  # a + b + c
        a, b, c = rng.randint(10, 30), rng.randint(3, 9), rng.randint(3, 9)
        ans = a + b + c
        return f"{a} + {b} + {c}", ans, [ans + 1, ans - 1, ans + 10, ans - 10, ans + 2, a + b, a + c]

    def l3():  # a - b - c
        a, b, c = rng.randint(35, 60), rng.randint(3, 9), rng.randint(2, 8)
        ans = a - b - c
        return f"{a} - {b} - {c}", ans, [ans + 1, ans - 1, ans + 10, ans - 10, ans + 2, a - b, a - c]

    def l4():  # a x 2 - b
        a, b = rng.randint(6, 12), rng.randint(2, 7)
        ans = a * 2 - b
        return f"{a} \u00d7 2 - {b}", ans, [a * 2 + b, ans + 1, ans - 1, ans + 2, ans - 2]

    def l5():  # a x 3 + b
        a, b = rng.randint(4, 9), rng.randint(2, 9)
        ans = a * 3 + b
        return f"{a} \u00d7 3 + {b}", ans, [ans + 1, ans - 1, a * 3 - b, ans + 3, ans - 2]

    def l6():  # a / b (cijeli broj, veci kvocijent)
        div, q = rng.randint(4, 9), rng.randint(6, 12)
        return f"{div * q} \u00f7 {div}", q, [q + 1, q - 1, q + 2, q * 2, div, q + 3]

    def l7():  # a + b x c (prednost mnozenja, dvoznamenkasti a)
        a, b, c = rng.randint(10, 50), rng.randint(3, 9), rng.randint(3, 9)
        ans = a + b * c
        return f"{a} + {b} \u00d7 {c}", ans, [(a + b) * c, ans + 1, ans - 1, ans + 10, a + b + c]

    def l8():  # a x b - c (dvoznamenkasti x jednoznamenkasti, oduzmi dvoznamenkasti)
        a, b = rng.randint(13, 29), rng.randint(4, 9)
        c = rng.randint(12, min(60, a * b - 10))
        ans = a * b - c
        return f"{a} \u00d7 {b} - {c}", ans, [a * b + c, ans + 1, ans - 1, ans + 10, ans - 10]

    def l9():  # (a + b) x c (zagrada!)
        a, b, c = rng.randint(12, 35), rng.randint(3, 9), rng.randint(4, 9)
        ans = (a + b) * c
        return f"({a} + {b}) \u00d7 {c}", ans, [a + b * c, ans + c, ans - c, ans + 1, ans - 1]

    def l10():  # a x b - c x d (dva dvoznamenkasta umnoska)
        while True:
            a, c = rng.randint(11, 19), rng.randint(11, 19)
            b, d = rng.randint(3, 8), rng.randint(3, 8)
            ans = a * b - c * d
            if ans > 0:
                break
        return f"{a} \u00d7 {b} - {c} \u00d7 {d}", ans, [a * b + c * d, a * b - c * d + d, ans + 1, ans - 1, ans + 10]


    def l2b():  # a + b - c
        a, b, c = rng.randint(10, 30), rng.randint(3, 9), rng.randint(2, 8)
        ans = a + b - c
        return f"{a} + {b} - {c}", ans, [ans + 1, ans - 1, ans + 10, ans - 10, a - b + c, a + b]

    def l3b():  # a - b + c
        a, b, c = rng.randint(35, 60), rng.randint(3, 9), rng.randint(2, 8)
        ans = a - b + c
        return f"{a} - {b} + {c}", ans, [ans + 1, ans - 1, ans + 10, ans - 10, a + b - c, a - b]

    def l4b():  # a x 2 + b
        a, b = rng.randint(6, 12), rng.randint(2, 7)
        ans = a * 2 + b
        return f"{a} \u00d7 2 + {b}", ans, [a * 2 - b, ans + 1, ans - 1, ans + 2, ans - 2]

    def l5b():  # a x 3 - b
        a, b = rng.randint(4, 9), rng.randint(2, 9)
        ans = a * 3 - b
        return f"{a} \u00d7 3 - {b}", ans, [ans + 1, ans - 1, a * 3 + b, ans + 3, ans - 2]

    def l6b():  # a / b + c
        div, q, c = rng.randint(4, 9), rng.randint(4, 9), rng.randint(2, 9)
        ans = q + c
        return f"{div * q} \u00f7 {div} + {c}", ans, [q - c, ans + 1, ans - 1, ans + 2, q * c]

    def l7b():  # a - b x c (prednost mnozenja, rezultat 5..40)
        b, c = rng.randint(3, 9), rng.randint(3, 9)
        ans = rng.randint(5, 40)
        a = b * c + ans
        return f"{a} - {b} \u00d7 {c}", ans, [(a - b) * c, ans + 1, ans - 1, ans + 10, a - b + c]

    def l8b():  # a x b + c
        a, b, c = rng.randint(13, 29), rng.randint(4, 9), rng.randint(12, 60)
        ans = a * b + c
        return f"{a} \u00d7 {b} + {c}", ans, [a * b - c, ans + 1, ans - 1, ans + 10, ans - 10]

    def l9b():  # a x (b + c)
        a, b, c = rng.randint(4, 9), rng.randint(3, 9), rng.randint(3, 9)
        ans = a * (b + c)
        return f"{a} \u00d7 ({b} + {c})", ans, [a * b + c, ans + a, ans - a, ans + 1, ans - 1]

    def l10b():  # a x b + c x d (zbroj dva umnoska)
        a, c = rng.randint(11, 19), rng.randint(11, 19)
        b, d = rng.randint(3, 8), rng.randint(3, 8)
        ans = a * b + c * d
        return f"{a} \u00d7 {b} + {c} \u00d7 {d}", ans, [abs(a * b - c * d) or ans + 1, ans + 1, ans - 1, ans + 10, ans - 10]

    fill(1, 40, l1)
    for level, ma, mb in [(2, l2, l2b), (3, l3, l3b), (4, l4, l4b), (5, l5, l5b), (6, l6, l6b),
                          (7, l7, l7b), (8, l8, l8b), (9, l9, l9b), (10, l10, l10b)]:
        fill(level, 20, ma)
        fill(level, 20, mb)
    return items


# =====================================================================
# ANALOGIES (rucno odabrane; rule opisuje odnos)
# =====================================================================
# (level, A, B, C, answer, [3 distraktora], rule)
ANALOGIES = [
    # L1 - dio/cjelina ili vrsta (svakodnevno)
    (1, "paw", "cat", "hoof", "horse", ["bird", "fish", "insect"], "A paw is part of a cat; a hoof is part of the answer."),
    (1, "elbow", "arm", "knee", "leg", ["hand", "shoulder", "foot"], "An elbow is part of an arm; a knee is part of the answer."),
    (1, "roof", "house", "lid", "box", ["door", "window", "wall"], "A roof covers a house; a lid covers the answer."),
    (1, "cork", "bottle", "cap", "pen", ["ink", "paper", "table"], "A cork closes a bottle; a cap closes the answer."),
    (1, "trunk", "elephant", "hump", "camel", ["horse", "lion", "bear"], "A trunk is part of an elephant; a hump is part of the answer."),
    (1, "petal", "flower", "feather", "bird", ["fish", "insect", "leaf"], "A petal is part of a flower; a feather is part of the answer."),
    (1, "page", "book", "brick", "wall", ["window", "clay", "house"], "A page is part of a book; a brick is part of the answer."),
    (1, "claw", "crab", "horn", "deer", ["bird", "fish", "worm"], "A claw is part of a crab; a horn is part of the answer."),
    # L2 - vrsta/kategorija i dio-cjelina (školsko gradivo)
    (2, "whale", "mammal", "shark", "fish", ["reptile", "amphibian", "mammal"], "A whale is a mammal; a shark is a type of the answer."),
    (2, "bat", "mammal", "eagle", "bird", ["insect", "reptile", "amphibian"], "A bat is a mammal; an eagle is a type of the answer."),
    (2, "carrot", "vegetable", "banana", "fruit", ["grain", "nut", "vegetable"], "A carrot is a vegetable; a banana is a type of the answer."),
    (2, "salmon", "fish", "frog", "amphibian", ["reptile", "insect", "mammal"], "A salmon is a fish; a frog is a type of the answer."),
    (2, "cube", "polyhedron", "square", "polygon", ["circle", "line", "angle"], "A cube is a polyhedron; a square is a type of the answer."),
    (2, "water", "compound", "oxygen", "element", ["mixture", "atom", "liquid"], "Water is a compound; oxygen is a type of the answer."),
    (2, "violin", "instrument", "chess", "game", ["board", "sport", "toy"], "A violin is an instrument; chess is a type of the answer."),
    # L3 - alat -> radnja
    (3, "broom", "sweep", "sponge", "clean", ["cook", "dig", "paint"], "A broom is used to sweep; a sponge is used to clean."),
    (3, "wrench", "tighten", "shears", "trim", ["open", "paint", "measure"], "A wrench is used to tighten; shears are used to trim."),
    (3, "stove", "heat", "blender", "mix", ["boil", "chop", "freeze"], "A stove is used to heat; a blender is used to mix."),
    (3, "torch", "illuminate", "fan", "cool", ["warm", "wet", "silence"], "A torch is used to illuminate; a fan is used to cool."),
    (3, "razor", "shave", "iron", "press", ["wash", "fold", "cut"], "A razor is used to shave; an iron is used to press."),
    (3, "ladle", "serve", "grater", "shred", ["boil", "pour", "bake"], "A ladle is used to serve; a grater is used to shred."),
    (3, "spade", "dig", "saw", "cut", ["paint", "glue", "measure"], "A spade is used to dig; a saw is used to cut."),
    (3, "whistle", "signal", "siren", "warn", ["entertain", "cook", "decorate"], "A whistle is used to signal; a siren is used to warn."),
    # L4 - instrument mjeri/otkriva
    (4, "barometer", "pressure", "thermometer", "temperature", ["speed", "weight", "length"], "A barometer measures pressure; a thermometer measures the answer."),
    (4, "ruler", "length", "scale", "weight", ["height", "speed", "volume"], "A ruler measures length; a scale measures the answer."),
    (4, "clock", "time", "odometer", "distance", ["speed", "fuel", "weight"], "A clock measures time; an odometer measures the answer."),
    (4, "stethoscope", "heartbeat", "metal detector", "metal", ["wood", "glass", "cloth"], "A stethoscope detects a heartbeat; a metal detector detects the answer."),
    (4, "anemometer", "wind speed", "seismograph", "earthquakes", ["rain", "clouds", "tides"], "An anemometer measures wind speed; a seismograph records the answer."),
    (4, "microscope", "cells", "telescope", "stars", ["germs", "oceans", "atoms"], "A microscope is used to observe cells; a telescope is used to observe the answer."),
    # L5 - sinonimi (osnovni)
    (5, "begin", "start", "finish", "end", ["open", "launch", "initiate"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (5, "cold", "chilly", "hot", "scorching", ["freezing", "icy", "frosty"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (5, "rich", "wealthy", "poor", "needy", ["affluent", "prosperous", "loaded"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (5, "angry", "furious", "happy", "delighted", ["enraged", "irate", "livid"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (5, "bright", "luminous", "dark", "dim", ["radiant", "shining", "glowing"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (5, "strong", "sturdy", "weak", "frail", ["powerful", "muscular", "tough"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (5, "talkative", "chatty", "silent", "mute", ["noisy", "loud", "lively"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (5, "clean", "spotless", "dirty", "filthy", ["tidy", "neat", "immaculate"], "A and B are synonyms; C and the answer must be synonyms as well."),
    # L6 - sinonimi (srednje)
    (6, "brave", "valiant", "cowardly", "craven", ["fearless", "daring", "heroic"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (6, "calm", "tranquil", "agitated", "frantic", ["serene", "placid", "composed"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (6, "generous", "bountiful", "stingy", "miserly", ["liberal", "charitable", "openhanded"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (6, "sad", "sorrowful", "glad", "elated", ["gloomy", "mournful", "downcast"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (6, "difficult", "arduous", "simple", "effortless", ["strenuous", "tough", "daunting"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (6, "brief", "concise", "lengthy", "verbose", ["short", "succinct", "terse"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (6, "dangerous", "perilous", "safe", "secure", ["hazardous", "risky", "unsafe"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (6, "shy", "timid", "bold", "audacious", ["bashful", "reserved", "meek"], "A and B are synonyms; C and the answer must be synonyms as well."),
    # L7 - zanimanje -> oruđe
    (7, "electrician", "multimeter", "plumber", "plunger", ["gavel", "stethoscope", "cleaver"], "An electrician uses a multimeter; a plumber uses the answer."),
    (7, "gardener", "pruning shears", "astronomer", "telescope", ["stethoscope", "gavel", "scalpel"], "A gardener uses pruning shears; an astronomer uses the answer."),
    (7, "librarian", "catalogue", "barista", "espresso machine", ["trowel", "gavel", "stethoscope"], "A librarian uses a catalogue; a barista uses the answer."),
    (7, "firefighter", "hose", "sailor", "sextant", ["stethoscope", "trowel", "gavel"], "A firefighter uses a hose; a sailor uses the answer."),
    (7, "butcher", "cleaver", "carpenter", "chisel", ["stethoscope", "gavel", "scalpel"], "A butcher uses a cleaver; a carpenter uses the answer."),
    # L8 - napredni sinonimi
    (8, "arduous", "strenuous", "effortless", "facile", ["taxing", "gruelling", "onerous"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (8, "sagacious", "wise", "foolish", "inane", ["astute", "shrewd", "judicious"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (8, "timorous", "fearful", "bold", "intrepid", ["cowardly", "apprehensive", "timid"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (8, "opulent", "wealthy", "destitute", "impoverished", ["affluent", "prosperous", "lavish"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (8, "rambling", "diffuse", "terse", "succinct", ["wordy", "long-winded", "digressive"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (8, "vigilant", "watchful", "negligent", "lax", ["alert", "attentive", "observant"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (8, "candid", "forthright", "evasive", "cagey", ["blunt", "frank", "open"], "A and B are synonyms; C and the answer must be synonyms as well."),
    # L9 - odnos cjelina -> sadržaj / mjesto
    (9, "library", "books", "gallery", "paintings", ["shelves", "artists", "frames"], "A library holds books; a gallery holds the answer."),
    (9, "orchard", "trees", "vineyard", "vines", ["wine", "grapes", "barrels"], "An orchard is planted with trees; a vineyard is planted with the answer."),
    (9, "hive", "bees", "nest", "birds", ["eggs", "twigs", "feathers"], "A hive houses bees; a nest houses the answer."),
    (9, "aquarium", "fish", "terrarium", "reptiles", ["water", "plants", "glass"], "An aquarium houses fish; a terrarium houses the answer."),
    (9, "glossary", "words", "index", "topics", ["pages", "chapters", "covers"], "A glossary lists words; an index lists the answer."),
    (9, "anthology", "poems", "atlas", "maps", ["globes", "continents", "travellers"], "An anthology is a collection of poems; an atlas is a collection of the answer."),
    # L10 - napredni vokabular (sinonimi)
    (10, "ubiquitous", "omnipresent", "scarce", "rare", ["widespread", "pervasive", "everywhere"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (10, "laconic", "terse", "verbose", "prolix", ["brief", "succinct", "concise"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (10, "prudent", "judicious", "reckless", "rash", ["cautious", "sensible", "wise"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (10, "affable", "amiable", "surly", "sullen", ["friendly", "genial", "cordial"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (10, "obstinate", "stubborn", "compliant", "docile", ["willful", "headstrong", "inflexible"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (10, "transient", "fleeting", "perpetual", "everlasting", ["temporary", "brief", "momentary"], "A and B are synonyms; C and the answer must be synonyms as well."),
    (10, "meticulous", "fastidious", "careless", "remiss", ["thorough", "exact", "precise"], "A and B are synonyms; C and the answer must be synonyms as well."),
]


def gen_analogies(rng):
    items = []
    for level, a, b, c, answer, distractors, rule in ANALOGIES:
        opts = [answer] + list(distractors)
        assert len(set(opts)) == 4, (a, b, c, opts)
        rng.shuffle(opts)
        items.append({
            "category_slug": "analogies", "difficulty": level,
            "stem": f"{a} : {b} :: {c} : ?",
            "options_json": json.dumps(opts), "correct_index": opts.index(answer),
            "rule": rule, "derivation": "", "why_wrong_json": "{}", "grid_json": "[]",
        })
    return items


# =====================================================================
# MATRICES: FIGURAL SERIES + ODD ONE OUT (flat strips in grid_json)
# =====================================================================
# grid_json je za ove tipove RAVNA lista tokena (bez ugniježđenih redova):
#   - figural series: [f1, f2, f3, f4, "?"]  (zadnja ćelija je upitnik)
#   - odd one out:    [f1, f2, f3, f4]        (opcije su iste te četiri figure, istim redom)
# Frontend prepoznaje traku po tome što je grid_json lista stringova (klasična matrica je 3x3).

SERIES_STEM = "What comes next in the series?"
ODD_STEM = "Which shape does not belong with the others?"
_FLAT_SHAPES = ["circle", "square", "triangle", "pentagon", "diamond", "star", "hexagon"]


def _strip_item(level, stem, shown, answer, distractors, rule, rng):
    """Figural series: traka `shown` + 4 opcije (točan oblik + 3 distraktora s razlogom)."""
    options = [answer] + [d[0] for d in distractors]
    assert len(set(options)) == 4, options
    assert len({_vis_key(o) for o in options}) == 4, ("vizualno iste opcije", options)
    idx = list(range(4))
    rng.shuffle(idx)
    opts = [options[i] for i in idx]
    reasons = [""] + [d[1] for d in distractors]
    why = {str(k): reasons[i] for k, i in enumerate(idx) if i != 0}
    return {
        "category_slug": "matrices", "difficulty": level, "stem": stem,
        "options_json": json.dumps(opts), "correct_index": opts.index(answer),
        "rule": rule, "derivation": "", "why_wrong_json": json.dumps(why),
        "grid_json": json.dumps(shown),
    }


def _odd_item(level, figs, odd_idx, rule, wrong_reason, rng):
    """Odd one out: opcije su iste figure kao u traci (isti red), točan je indeks neparne figure."""
    assert len(figs) == 4, figs
    assert figs[odd_idx] not in [f for i, f in enumerate(figs) if i != odd_idx], figs
    assert len(set(figs)) in (2, 4), figs
    why = {str(i): wrong_reason for i in range(4) if i != odd_idx}
    return {
        "category_slug": "matrices", "difficulty": level, "stem": ODD_STEM,
        "options_json": json.dumps(figs), "correct_index": odd_idx,
        "rule": rule, "derivation": "", "why_wrong_json": json.dumps(why),
        "grid_json": json.dumps(figs),
    }


def _shuffle_with_odd(three, odd, rng):
    items = list(three) + [odd]
    rng.shuffle(items)
    return items, items.index(odd)


# ---- figural series ------------------------------------------------
def series_alt2(level, rng):
    a, b, c = rng.sample(_FLAT_SHAPES, 3)
    shown = [tok(a), tok(b), tok(a), tok(b), "?"]
    rule = f"Figural series: the shape alternates between two shapes ({a}, {b}, {a}, {b}), so the next figure is the {a}."
    dist = [
        (tok(a, "dark"), "Right shape, wrong fill: every figure in this series is light."),
        (tok(b), f"That is the shape from the previous step; the series alternates back to the {a}."),
        (tok(c), "That shape never appears in the series."),
    ]
    return _strip_item(level, SERIES_STEM, shown, tok(a), dist, rule, rng)


def series_fill_alt(level, rng):
    a, b = rng.sample(_FLAT_SHAPES, 2)
    f = rng.choice(["light", "dark"])
    g = "dark" if f == "light" else "light"
    shown = [tok(a, f), tok(a, g), tok(a, f), tok(a, g), "?"]
    rule = f"Figural series: the shape stays the same and the fill alternates {f}, {g}, {f}, {g} — so the next figure is the {f} {a}."
    dist = [
        (tok(a, g), f"Right shape, wrong fill: the series alternates {f}, {g}, {f}, {g}, so the next fill is {f}."),
        (tok(b, f), f"The shape never changes in this series — every figure is a {a}."),
        (tok(b, g), f"The shape never changes in this series, and the next fill must be {f}."),
    ]
    return _strip_item(level, SERIES_STEM, shown, tok(a, f), dist, rule, rng)


def series_rot90(level, rng):
    s = rng.choice(ROT_SHAPES)
    f = rng.choice(["light", "dark"])
    other = rng.choice([x for x in _FLAT_SHAPES if x != s])
    shown = [tok(s, f, 0), tok(s, f, 90), tok(s, f, 180), tok(s, f, 270), "?"]
    rule = f"Figural series: the {s} turns 90° clockwise at every step (0°, 90°, 180°, 270°), so the next figure is the {s} back at 0°."
    dist = [
        (tok(s, f, 90), "That is the previous rotation; after 270° the next step turns the shape back to 0°."),
        (tok(s, f, 180), "That rotation is two steps behind; after 270° comes 0°."),
        (tok(other, f, 0), "The shape never changes in this series — only its rotation does."),
    ]
    return _strip_item(level, SERIES_STEM, shown, tok(s, f, 0), dist, rule, rng)


def series_cycle3(level, rng):
    a, b, c, d = rng.sample(_FLAT_SHAPES, 4)
    shown = [tok(a), tok(b), tok(c), tok(a), "?"]
    rule = f"Figural series: the shape repeats a cycle of three — {a}, {b}, {c}, {a} — so the next figure is the {b}."
    dist = [
        (tok(c), f"That shape came two steps ago; the cycle is {a}, {b}, {c}, so after {a} comes {b}."),
        (tok(a), f"That is the previous shape — the cycle has already moved on to {b}."),
        (tok(d), "That shape never appears in the series."),
    ]
    return _strip_item(level, SERIES_STEM, shown, tok(b), dist, rule, rng)


def series_rot_fill(level, rng):
    s = rng.choice(ROT_SHAPES)
    f = rng.choice(["light", "dark"])
    g = "dark" if f == "light" else "light"
    other = rng.choice([x for x in _FLAT_SHAPES if x != s])
    shown = [tok(s, f, 0), tok(s, g, 90), tok(s, f, 180), tok(s, g, 270), "?"]
    rule = f"Figural series: two rules work together — the {s} turns 90° clockwise at every step, and the fill alternates {f} and {g}. Next: the {s} at 0° with a {f} fill."
    dist = [
        (tok(s, f, 90), "Right fill, wrong rotation: after 270° the next rotation is 0°."),
        (tok(s, g, 0), f"Right rotation, wrong fill: the fill alternates, so the step after {g} is {f}."),
        (tok(other, f, 0), "The shape never changes in this series."),
    ]
    return _strip_item(level, SERIES_STEM, shown, tok(s, f, 0), dist, rule, rng)


def series_cycle3_rot(level, rng):
    a, b, c = rng.sample(ROT_SHAPES, 3)
    f = rng.choice(["light", "dark"])
    shown = [tok(a, f, 0), tok(b, f, 90), tok(c, f, 180), tok(a, f, 270), "?"]
    rule = f"Figural series: the shape cycles {a} → {b} → {c}, and the figure turns 90° clockwise at every step. The next figure is the {b} at 0°."
    dist = [
        (tok(b, f, 90), "Right shape, wrong rotation: after 270° the next rotation is 0°."),
        (tok(c, f, 0), f"Wrong shape: the cycle is {a}, {b}, {c}, so after {a} comes {b}."),
        (tok(a, f, 0), f"That is the previous shape — the cycle has moved on to {b}."),
    ]
    return _strip_item(level, SERIES_STEM, shown, tok(b, f, 0), dist, rule, rng)


def series_fill_blocks(level, rng):
    a, b = rng.sample(_FLAT_SHAPES, 2)
    f = rng.choice(["light", "dark"])
    g = "dark" if f == "light" else "light"
    shown = [tok(a, f), tok(a, f), tok(a, g), tok(a, g), "?"]
    rule = f"Figural series: the shape stays the same and the fill changes every two figures ({f}, {f}, {g}, {g}), so the next figure is {f}."
    dist = [
        (tok(a, g), f"One step too early for a fill change: the fill stays the same for two figures, so after two {g} figures comes {f}."),
        (tok(b, f), f"The shape never changes in this series — every figure is a {a}."),
        (tok(b, g), f"The shape never changes in this series, and the next fill is {f}."),
    ]
    return _strip_item(level, SERIES_STEM, shown, tok(a, f), dist, rule, rng)


def series_rot_alt2(level, rng):
    a, b = rng.sample(ROT_SHAPES, 2)
    c = rng.choice([x for x in _FLAT_SHAPES if x not in (a, b)])
    f = rng.choice(["light", "dark"])
    shown = [tok(a, f, 0), tok(b, f, 90), tok(a, f, 180), tok(b, f, 270), "?"]
    rule = f"Figural series: two rules work together — the shape alternates {a}, {b}, {a}, {b}, and the figure turns 90° clockwise at every step. The next figure is the {a} at 0°."
    dist = [
        (tok(a, f, 90), "Right shape, wrong rotation: after 270° the next rotation is 0°."),
        (tok(b, f, 0), f"Wrong shape: the shapes alternate, so after the {b} comes the {a}."),
        (tok(c, f, 0), "That shape never appears in the series."),
    ]
    return _strip_item(level, SERIES_STEM, shown, tok(a, f, 0), dist, rule, rng)


def series_triple(level, rng):
    a, b, c = rng.sample(ROT_SHAPES, 3)
    f = rng.choice(["light", "dark"])
    g = "dark" if f == "light" else "light"
    shown = [tok(a, f, 0), tok(b, g, 90), tok(c, f, 180), tok(a, g, 270), "?"]
    rule = f"Figural series: three rules combine — the shape cycles {a} → {b} → {c}, the figure turns 90° clockwise at every step, and the fill alternates {f} and {g}. Next: the {b} at 0° with a {f} fill."
    dist = [
        (tok(b, g, 0), f"Right shape and rotation, wrong fill: the fill alternates, so the step after {g} is {f}."),
        (tok(b, f, 90), "Right shape and fill, wrong rotation: after 270° comes 0°."),
        (tok(c, f, 0), f"Wrong shape: the cycle is {a}, {b}, {c}, so after {a} comes {b}."),
    ]
    return _strip_item(level, SERIES_STEM, shown, tok(b, f, 0), dist, rule, rng)


# ---- odd one out ---------------------------------------------------
def odd_shape(level, rng):
    a, b = rng.sample(_FLAT_SHAPES, 2)
    f = rng.choice(["light", "dark"])
    figs, oi = _shuffle_with_odd([tok(a, f)] * 3, tok(b, f), rng)
    rule = f"Odd one out: three figures are the same shape — the {a} — and one is a different shape. The {b} is the odd one out."
    return _odd_item(level, figs, oi, rule, f"It is the same {a} as the other two, so it fits in.", rng)


def odd_fill(level, rng):
    a = rng.choice(_FLAT_SHAPES)
    f = rng.choice(["light", "dark"])
    g = "dark" if f == "light" else "light"
    figs, oi = _shuffle_with_odd([tok(a, f)] * 3, tok(a, g), rng)
    rule = f"Odd one out: three figures are the same {a} with the same fill; the {g} one has the opposite fill."
    return _odd_item(level, figs, oi, rule, f"It has the same {f} fill as the other two, so nothing sets it apart.", rng)


def odd_rotation(level, rng):
    s = rng.choice(ROT_SHAPES)
    f = rng.choice(["light", "dark"])
    r = rng.choice([0, 90, 180, 270])
    r2 = (r + rng.choice([90, 180, 270])) % 360
    figs, oi = _shuffle_with_odd([tok(s, f, r)] * 3, tok(s, f, r2), rng)
    rule = f"Odd one out: three {s} figures are rotated the same way ({r}°); the one rotated {r2}° does not belong."
    return _odd_item(level, figs, oi, rule, f"It is rotated {r}° like the other two, so it matches them.", rng)


def odd_shape_rotated(level, rng):
    s = rng.choice(ROT_SHAPES)
    other = rng.choice([x for x in _FLAT_SHAPES if x not in ROT_SHAPES])
    f = rng.choice(["light", "dark"])
    rots = rng.sample([0, 90, 180, 270], 3)
    figs, oi = _shuffle_with_odd([tok(s, f, r) for r in rots], tok(other, f), rng)
    rule = f"Odd one out: three figures are the same {s} (rotated differently); the {other} is a different shape and is the odd one out."
    return _odd_item(level, figs, oi, rule, f"It is the same {s} as the other two, just rotated differently.", rng)


def odd_fill_rotated(level, rng):
    s = rng.choice(ROT_SHAPES)
    f = rng.choice(["light", "dark"])
    g = "dark" if f == "light" else "light"
    rots = rng.sample([0, 90, 180, 270], 4)
    figs, oi = _shuffle_with_odd([tok(s, f, rots[0]), tok(s, f, rots[1]), tok(s, f, rots[2])], tok(s, g, rots[3]), rng)
    rule = f"Odd one out: the rotations differ, but three figures share the same {f} fill — the only {g} figure is the odd one out."
    return _odd_item(level, figs, oi, rule, f"Its rotation is different, like the others, but its {f} fill matches the other two.", rng)


SERIES_LEVELS = {
    1: [series_alt2] * 6,
    2: [series_alt2] * 3 + [series_fill_alt] * 3,
    3: [series_fill_alt] * 3 + [series_rot90] * 3,
    4: [series_rot90] * 3 + [series_cycle3] * 3,
    5: [series_cycle3] * 3 + [series_rot_fill] * 3,
    6: [series_rot_fill] * 3 + [series_cycle3_rot] * 3,
    7: [series_cycle3_rot] * 3 + [series_fill_blocks] * 3,
    8: [series_fill_blocks] * 3 + [series_rot_alt2] * 3,
    9: [series_rot_alt2] * 3 + [series_triple] * 3,
    10: [series_triple] * 6,
}

ODD_LEVELS = {
    1: [odd_shape] * 6,
    2: [odd_shape] * 3 + [odd_fill] * 3,
    3: [odd_fill] * 3 + [odd_shape] * 3,
    4: [odd_fill] * 6,
    5: [odd_rotation] * 6,
    6: [odd_rotation] * 4 + [odd_fill] * 2,
    7: [odd_shape_rotated] * 6,
    8: [odd_shape_rotated] * 4 + [odd_rotation] * 2,
    9: [odd_fill_rotated] * 6,
    10: [odd_fill_rotated] * 4 + [odd_shape_rotated] * 2,
}


def gen_matrix_variants(rng):
    """60 figural series + 60 odd-one-out (6 po razini, L1-L10), sve u kategoriji matrices."""
    items = []
    for level, gens in SERIES_LEVELS.items():
        for g in gens:
            items.append(g(level, rng))
    for level, gens in ODD_LEVELS.items():
        for g in gens:
            items.append(g(level, rng))
    return items


# =====================================================================
# INSERT + EXPORT
# =====================================================================

def export_seed(con, path):
    rows = [list(r) for r in con.execute(f"SELECT {','.join(COLS)} FROM question_bank ORDER BY category_slug, difficulty, id").fetchall()]
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"columns": COLS, "rows": rows}, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)
    return len(rows)


def main():
    ap = argparse.ArgumentParser(description="Obogati question_bank novim tipovima pitanja")
    ap.add_argument("--db", default=os.getenv("DB_PATH", os.path.join(ROOT, "output", "pallas.db")))
    ap.add_argument("--seed", default=os.path.join(ROOT, "data", "question_bank_seed.json"))
    ap.add_argument("--n-matrices", type=int, default=14, help="pitanja po novom tipu matrica")
    args = ap.parse_args()
    if not os.path.exists(args.db):
        sys.exit(f"Baza ne postoji: {args.db}")

    rng = random.Random(20261222)
    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    before = con.execute("SELECT COUNT(*) FROM question_bank").fetchone()[0]

    existing_stems = {r[0].strip().lower() for r in con.execute("SELECT stem FROM question_bank WHERE category_slug != 'matrices'")}
    existing_mats = {(r[0], r[1]) for r in con.execute("SELECT grid_json, options_json FROM question_bank WHERE category_slug = 'matrices'")}

    new_items = []

    # matrices (deterministicki: tocno args.n_matrices kandidata po tipu; postojeci se preskacu bez ponovnog izvlacenja)
    for gen, _default in MATRIX_GENS:
        # matrix_same_rot_checker ima samo 6 jedinstvenih mreza (jedan oblik), pa mu je dosta 6 kandidata
        draws = 6 if gen is matrix_same_rot_checker else args.n_matrices
        for _ in range(draws):
            item = gen(rng)
            key = (item["grid_json"], item["options_json"])
            if key in existing_mats:
                continue
            existing_mats.add(key)
            new_items.append(item)

    # teski tipovi za L9/L10: zaseban RNG da raniji generatori ostanu deterministicni
    rng_hard = random.Random(99173)
    for gen, n_draws in HARD_MATRIX_GENS:
        for _ in range(n_draws):
            item = gen(rng_hard)
            key = (item["grid_json"], item["options_json"])
            if key in existing_mats:
                continue
            existing_mats.add(key)
            new_items.append(item)

    # sequences (dedupe by stem)
    for item in gen_sequences(rng):
        key = item["stem"].strip().lower()
        if key in existing_stems:
            continue
        existing_stems.add(key)
        new_items.append(item)

    # dodatne varijante sekvenci (raznolikost po razinama)
    for item in gen_sequences_extra(rng):
        key = item["stem"].strip().lower()
        if key in existing_stems:
            continue
        existing_stems.add(key)
        new_items.append(item)

    # processing speed
    for item in gen_processing_speed(rng):
        key = item["stem"].strip().lower()
        if key in existing_stems:
            continue
        existing_stems.add(key)
        new_items.append(item)

    # analogies
    for item in gen_analogies(rng):
        key = item["stem"].strip().lower()
        if key in existing_stems:
            continue
        existing_stems.add(key)
        new_items.append(item)

    con.executemany(
        "INSERT INTO question_bank (category_slug, difficulty, stem, options_json, correct_index, rule, derivation, why_wrong_json, grid_json) VALUES (?,?,?,?,?,?,?,?,?)",
        [(i["category_slug"], i["difficulty"], i["stem"], i["options_json"], i["correct_index"], i["rule"], i["derivation"], i["why_wrong_json"], i["grid_json"]) for i in new_items],
    )
    con.commit()
    after = con.execute("SELECT COUNT(*) FROM question_bank").fetchone()[0]
    n = export_seed(con, args.seed)
    print(f"dodano {len(new_items)} novih pitanja | ukupno: {before} -> {after} | seed: {n} -> {args.seed}")
    for cat in ("matrices", "sequences", "analogies", "processing_speed"):
        tot = con.execute("SELECT COUNT(*) FROM question_bank WHERE category_slug = ?", (cat,)).fetchone()[0]
        uniq = con.execute("SELECT COUNT(*) FROM (SELECT DISTINCT stem, options_json FROM question_bank WHERE category_slug = ?)", (cat,)).fetchone()[0]
        print(f"  {cat}: {tot} pitanja ({uniq} jedinstvenih po stem+opcije)")
    con.close()


if __name__ == "__main__":
    main()

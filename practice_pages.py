# -*- coding: utf-8 -*-
"""SEO stranice s besplatnim primjerima pitanja iz question_bank (bez prijave)."""
import json
import re

from markupsafe import Markup

import storage
from numfmt import fmt_numbers

_SHAPES = {
    "circle": '<circle cx="50" cy="50" r="35" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "square": '<rect x="15" y="15" width="70" height="70" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "triangle": '<polygon points="50,10 90,85 10,85" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "pentagon": '<polygon points="50,5 93,38 75,95 25,95 7,38" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "diamond": '<polygon points="50,5 95,50 50,95 5,50" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "star": '<polygon points="50,5 61,35 95,35 68,55 78,85 50,65 22,85 32,55 5,35 39,35" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "hexagon": '<polygon points="30,50 45,24 75,24 90,50 75,76 45,76" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "arrow": '<polygon points="10,40 55,40 55,22 90,50 55,78 55,60 10,60" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "drop": '<polygon points="50,8 70,45 78,62 68,82 50,88 32,82 22,62 30,45" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
}

LEVELS = list(range(1, 11))

PAGES = {
    "matrix-reasoning": {
        "slug": "matrix-reasoning",
        "category": "matrices",
        "nav": "Matrix Reasoning",
        "title": "Free Matrix Reasoning Practice Questions with Answers",
        "h1": "Free Matrix Reasoning Practice Questions",
        "description": "Practice 10 free matrix reasoning questions with answers and explanations: 3x3 grids, figural series and odd-one-out puzzles. Prepare for IQ tests now.",
        "intro": [
            "Matrix reasoning tests your ability to spot patterns: a 3x3 grid follows a rule and one cell is missing, a figural series changes step by step and asks what comes next, or four figures are shown and one does not belong (odd one out). You have to work out the rule and choose the figure that fits.",
            "Matrix questions are one of the most common tasks in IQ tests and in psychometric assessments used for job applications and school admissions. Below are 10 free practice questions that get progressively harder — try each one, then open the answer to see the rule.",
        ],
        "tips": [
            "Check the shapes first: does each shape appear exactly once in every row and every column?",
            "Then check the fill: does light and dark alternate like a checkerboard, or does one whole column have dark cells?",
            "On harder matrices watch rotation: a shape can turn by a fixed angle as you move through the grid, and the same is true in figural series (90° steps are common).",
            "For odd one out, test one property at a time — shape, fill, rotation — and find the one that three figures share and the fourth does not.",
        ],
        "levels": LEVELS,
    },
    "number-sequences": {
        "slug": "number-sequences",
        "category": "sequences",
        "nav": "Number Sequences",
        "title": "Free Number Sequence Test: Practice Questions & Answers",
        "h1": "Free Number Sequence Practice Questions",
        "description": "Practice 10 free number sequence questions with answers and explanations. Learn to spot arithmetic, geometric, alternating, square and Fibonacci-style rules.",
        "intro": [
            "A number sequence question gives you a list of numbers that follow a rule, and asks for the next number. The rule might be an arithmetic difference, a multiplication, an alternating pattern or a combination of two simpler rules.",
            "Sequences appear in almost every IQ test and numeric reasoning assessment. Try these 10 free questions from easiest to hardest — the answer and the rule are shown under each question.",
        ],
        "tips": [
            "Look at the differences between consecutive numbers first (for example +3, +3, +3).",
            "If differences are not constant, check whether each term is multiplied or divided by a fixed number.",
            "Try splitting the sequence into alternating terms — odd positions and even positions often follow separate rules.",
            "Check perfect squares, cubes and sums of the previous two terms (Fibonacci-style).",
        ],
        "levels": LEVELS,
    },
    "verbal-analogies": {
        "slug": "verbal-analogies",
        "category": "analogies",
        "nav": "Verbal Analogies",
        "title": "Free Verbal Analogy Test: Practice Questions & Answers",
        "h1": "Free Verbal Analogy Practice Questions",
        "description": "Practice 10 free verbal analogy questions with answers and explanations. Identify word relationships and prepare for verbal reasoning and IQ tests.",
        "intro": [
            "A verbal analogy takes the form \"A : B :: C : ?\" and asks you to find the word that has the same relationship to C that B has to A. The relationship can be a function, a category, a part-to-whole, an opposite or a scale of degree.",
            "Verbal analogies test vocabulary and logical thinking at the same time, and they are common in IQ tests, school entrance exams and aptitude tests for jobs. Try the 10 free questions below, then open the answer to see the relationship.",
        ],
        "tips": [
            "Say the relationship out loud as a full sentence, for example: a hammer is used to build.",
            "Beware of pairs that are related in a different way — for example, both being tools is not enough if the relationship is 'used for'.",
            "Watch the direction: A : B is not the same as B : A.",
            "If two options seem plausible, choose the one that matches the exact type of relationship in the first pair.",
        ],
        "levels": LEVELS,
    },
    "processing-speed": {
        "slug": "processing-speed",
        "category": "processing_speed",
        "nav": "Processing Speed",
        "title": "Processing Speed Test: Free Quick Math Questions",
        "h1": "Free Processing Speed (Quick Math) Practice Questions",
        "description": "Practice 10 free quick math and processing speed questions with answers. Train how quickly and accurately you solve simple arithmetic under time pressure.",
        "intro": [
            "Processing speed questions measure how quickly and accurately you solve simple problems. In an IQ test they are usually timed: the faster you answer correctly, the better your score.",
            "These 10 free questions are simple addition, subtraction and multiplication drills, just like the Processing Speed category in PALLAS. Try to answer without writing anything down — then open the answer to check.",
        ],
        "tips": [
            "Work left to right for additions with small numbers, e.g. 18 + 6 = 24.",
            "For multiplication by small numbers, break it apart: 7 × 12 = 7 × 10 + 7 × 2.",
            "Do not re-read the question: once you have the answer, commit to it immediately.",
            "In the timed app round, accuracy comes first — a wrong answer costs more than a few extra seconds.",
        ],
        "levels": LEVELS,
    },
}

FAQ = {
    "matrix-reasoning": [
        ("What is a matrix reasoning question?",
         "A matrix reasoning question shows a grid of figures (usually 3x3) that follows one or more rules - shape, fill or rotation - with one cell missing. You work out the rule from the completed rows and columns and choose the figure that fits the empty cell."),
        ("What types of matrices are in this practice set?",
         "The 10 questions include classic 3x3 grids, figural series (what comes next?) and odd-one-out puzzles (which figure does not belong?). Each answer comes with the rule behind it."),
        ("Are matrix reasoning tests a good measure of intelligence?",
         "Matrix reasoning is one of the most common non-verbal tasks in IQ tests and psychometric assessments because it measures fluid reasoning without relying on language or vocabulary. One score is only an estimate - practice, fatigue and test conditions all matter."),
        ("How can I improve at matrix reasoning?",
         "Check one property at a time: first the shapes (is each used once per row and column?), then the fill (alternating or by row), then rotation (often 90 degree steps). PALLAS practice adapts to your level across 10 difficulty levels and explains every answer."),
    ],
    "number-sequences": [
        ("What is a number sequence test?",
         "A number sequence test gives you a list of numbers that follow a rule and asks for the next number. The rule can be an arithmetic step (+3 each time), a multiplication, two alternating patterns, squares or a combination."),
        ("How do I find the rule in a number sequence?",
         "Start with the differences between consecutive terms; if they are not constant, look at the ratio (x2, x3) or split the sequence into odd and even positions. On harder items, check differences of differences or square and cube numbers."),
        ("How hard are these number sequence practice questions?",
         "The 10 questions go from easy (Level 1) to hard (Level 10), so you can see exactly where you start to struggle. Each answer shows the rule and the reasoning."),
        ("Where can I practise more number sequences?",
         "The free PALLAS Quick IQ test has 15 adaptive questions across five skills, including number sequences, and the trainer has 10 levels with hundreds of sequence items. Every answer is explained, and an AI Coach can walk you through a mistake."),
    ],
    "verbal-analogies": [
        ("What is a verbal analogy question?",
         "A verbal analogy takes the form A : B :: C : ? and asks for the word that relates to C in the same way B relates to A. The relationship can be category (a duck is a bird), part-to-whole, function, tool or degree."),
        ("How do I solve verbal analogy questions quickly?",
         "Say the relationship as a full sentence (a hammer is used to hit) and test each option against it. Also watch the direction: A : B is not the same as B : A."),
        ("Which relationships appear in these verbal analogy questions?",
         "The set covers types and categories, functions, parts of a whole, professions and tools, and precise synonyms and antonyms. Levels 1-10 add harder vocabulary and subtler relations."),
        ("Why do IQ tests use verbal analogies?",
         "Analogies measure verbal reasoning - how well you see relationships between concepts and apply them to a new pair. They are common in school entrance exams and aptitude tests as well as in general IQ tests."),
    ],
    "processing-speed": [
        ("What is a processing speed test?",
         "A processing speed test measures how quickly and accurately you solve simple mental tasks under time pressure - usually quick arithmetic such as 9 x 3 - 6."),
        ("What counts as a good processing speed score?",
         "There is no single good score: what matters is the number of correct answers within the time limit. Accuracy comes first - a wrong answer costs more than a few extra seconds."),
        ("How can I get faster at quick math?",
         "Practise simple drills daily: break multiplication apart (7 x 12 = 7 x 10 + 7 x 2), work left to right for additions, and commit to your first answer instead of re-reading the question."),
        ("Does processing speed matter for IQ?",
         "Processing speed is one of the skills measured in cognitive ability tests - it reflects how efficiently you can do simple mental work. In the PALLAS IQ test, it is one of five categories scored alongside number sequences, verbal analogies, matrix reasoning and working memory."),
    ],
}

HUB_ORDER = ["matrix-reasoning", "number-sequences", "verbal-analogies", "processing-speed"]

_SYM_SHAPES = {"circle", "square", "diamond"}


def _vis_key(token):
    """Vizualni identitet tokena (rotacija se ignorira za simetricne oblike)."""
    parts = str(token).split("_")
    shape = parts[0]
    fill = parts[-1]
    rot = 0
    if len(parts) == 3 and parts[1].startswith("r") and parts[1][1:].isdigit():
        rot = int(parts[1][1:])
    if shape in _SYM_SHAPES:
        rot = 0
    return (shape, fill, rot)


def _options_visually_distinct(options):
    return len({_vis_key(o) for o in options}) == len(options)


def _svg_for_token(token):
    """'star_light' / 'triangle_r90_dark' -> inline SVG (bez JS-a)."""
    parts = str(token).split("_")
    shape = parts[0] if parts[0] in _SHAPES else "circle"
    fill, rotation = "light", 0
    for part in parts[1:]:
        if part in ("light", "dark"):
            fill = part
        elif len(part) > 1 and part.startswith("r") and part[1:].isdigit():
            rotation = int(part[1:])
    fill_color = "#ffffff" if fill == "light" else "#374151"
    stroke = "#9ca3af" if fill == "light" else "#374151"
    inner = _SHAPES[shape].format(fill=fill_color, stroke=stroke)
    return Markup(
        '<svg viewBox="0 0 100 100" width="46" height="46" role="img" aria-hidden="true">'
        f'<g transform="rotate({rotation} 50 50)">{inner}</g></svg>'
    )


def _rule_signature(cat, row):
    """Kratka oznaka tipa pitanja (za raznolikost unutar stranice)."""
    rule = row.get("rule") or ""
    if cat == "sequences":
        return re.sub(r"\d+", "N", rule)
    if cat == "processing_speed":
        return re.sub(r"\d+", "N", row.get("stem") or "")
    return rule[:60]


def _pick_questions(category, levels):
    """Odaberi po jedno pitanje za svaku razinu (1..10), bez ponavljanja pitanja i s raznolikim tipovima."""
    picks = []
    used_stems, used_grids, used_rules = set(), set(), {}
    with storage.get_conn() as c:
        for level_index, lvl in enumerate(levels):
            rows = [dict(r) for r in c.execute(
                "SELECT * FROM question_bank WHERE category_slug = ? AND difficulty = ? ORDER BY id",
                (category, lvl),
            ).fetchall()]
            if not rows:
                continue
            # rotiraj pocetak po razini da se ne bi uvijek birala prva varijanta
            start = (level_index * 7) % len(rows)
            ordered = rows[start:] + rows[:start]

            def ok(r):
                if r["stem"] in used_stems:
                    return False
                if category == "matrices":
                    if (r["grid_json"], r["options_json"]) in used_grids:
                        return False
                    grid = json.loads(r["grid_json"] or "[]")
                    is_strip = bool(grid) and isinstance(grid[0], str)
                    if not is_strip:
                        try:
                            if not _options_visually_distinct(json.loads(r["options_json"] or "[]")):
                                return False
                        except ValueError:
                            return False
                return True

            fresh = [r for r in ordered if ok(r)]
            cand = fresh if fresh else ordered

            def rank(item):
                idx, r = item
                sig = _rule_signature(category, r)
                return (used_rules.get(sig, 0), idx)

            best = min([(i, r) for i, r in enumerate(cand)], key=rank)[1]
            sig = _rule_signature(category, best)
            used_rules[sig] = used_rules.get(sig, 0) + 1
            used_stems.add(best["stem"])
            if category == "matrices":
                used_grids.add((best["grid_json"], best["options_json"]))
            picks.append(best)
    return picks


def get_hub():
    return [{"slug": slug, "nav": PAGES[slug]["nav"], "h1": PAGES[slug]["h1"], "description": PAGES[slug]["description"]} for slug in HUB_ORDER]


def get_practice_page(slug):
    cfg = PAGES.get(slug)
    if not cfg:
        return None
    cfg = dict(cfg)
    cfg["faq"] = FAQ.get(slug, [])
    questions = _pick_questions(cfg["category"], cfg["levels"])
    letters = "ABCD"
    items = []
    for i, q in enumerate(questions, 1):
        options = json.loads(q["options_json"] or "[]")
        correct = q["correct_index"]
        is_matrix = cfg["category"] == "matrices"
        item = {
            "n": i,
            "level": q["difficulty"],
            "stem": fmt_numbers(q["stem"]),
            "rule": fmt_numbers(q["rule"]),
            "answer_letter": letters[correct] if 0 <= correct < 4 else "?",
            "answer_text": "" if is_matrix else fmt_numbers(str(options[correct]) if 0 <= correct < len(options) else ""),
            "is_matrix": is_matrix,
        }
        if is_matrix:
            grid = json.loads(q["grid_json"] or "[]")
            is_strip = bool(grid) and isinstance(grid[0], str)
            if is_strip:
                item["grid_cells"] = None
                item["grid_strip"] = [None if (not c or c == "?") else _svg_for_token(c) for c in grid]
            else:
                cells = []
                for row in grid:
                    for cell in row:
                        cells.append(None if (not cell or cell == "?") else _svg_for_token(cell))
                item["grid_cells"] = cells
                item["grid_strip"] = None
            item["options"] = [_svg_for_token(o) for o in options]
        else:
            item["options"] = [fmt_numbers(str(o)) for o in options]
        item["letters"] = [letters[j] for j in range(len(item["options"]))]
        items.append(item)
    others = [p for p in get_hub() if p["slug"] != slug]
    return {"cfg": cfg, "questions": items, "others": others}

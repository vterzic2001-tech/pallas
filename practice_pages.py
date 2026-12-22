# -*- coding: utf-8 -*-
"""SEO stranice s besplatnim primjerima pitanja iz question_bank (bez prijave)."""
import json

from markupsafe import Markup

import storage

_SHAPES = {
    "circle": '<circle cx="50" cy="50" r="35" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "square": '<rect x="15" y="15" width="70" height="70" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "triangle": '<polygon points="50,10 90,85 10,85" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "pentagon": '<polygon points="50,5 93,38 75,95 25,95 7,38" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "diamond": '<polygon points="50,5 95,50 50,95 5,50" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
    "star": '<polygon points="50,5 61,35 95,35 68,55 78,85 50,65 22,85 32,55 5,35 39,35" fill="{fill}" stroke="{stroke}" stroke-width="3"/>',
}

PAGES = {
    "matrix-reasoning": {
        "slug": "matrix-reasoning",
        "category": "matrices",
        "nav": "Matrix Reasoning",
        "title": "Free Matrix Reasoning Practice Questions with Answers",
        "h1": "Free Matrix Reasoning Practice Questions",
        "description": "Practice 10 free matrix reasoning questions with answers and explanations. Find the pattern in a 3x3 grid and prepare for IQ and psychometric tests.",
        "intro": [
            "Matrix reasoning tests your ability to spot patterns: each row and column of a 3x3 grid follows a rule, and one cell is missing. You have to work out the rule and choose the shape that completes it.",
            "Matrix questions are one of the most common tasks in IQ tests and in psychometric assessments used for job applications and school admissions. Below are 10 free practice questions that get progressively harder — try each one, then open the answer to see the rule.",
        ],
        "tips": [
            "Check the shapes first: does each shape appear exactly once in every row and every column?",
            "Then check the fill: does light and dark alternate like a checkerboard, or does one whole column have dark cells?",
            "On harder matrices watch rotation: a shape can turn by a fixed angle as you move through the grid.",
            "Eliminate options: cross out any option that breaks even one rule you have already found.",
        ],
        "levels": [2, 3, 3, 4, 4, 5, 5, 6, 7, 8],
    },
    "number-sequences": {
        "slug": "number-sequences",
        "category": "sequences",
        "nav": "Number Sequences",
        "title": "Free Number Sequence Test: Practice Questions with Answers",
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
        "levels": [1, 2, 2, 3, 3, 4, 4, 5, 6, 7],
    },
    "verbal-analogies": {
        "slug": "verbal-analogies",
        "category": "analogies",
        "nav": "Verbal Analogies",
        "title": "Free Verbal Analogy Test: Practice Questions with Answers",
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
        "levels": [1, 2, 2, 3, 3, 4, 4, 5, 6, 7],
    },
    "processing-speed": {
        "slug": "processing-speed",
        "category": "processing_speed",
        "nav": "Processing Speed",
        "title": "Free Processing Speed Practice: Quick Math Questions with Answers",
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
        "levels": [1, 2, 2, 3, 3, 4, 4, 5, 6, 6],
    },
}

HUB_ORDER = ["matrix-reasoning", "number-sequences", "verbal-analogies", "processing-speed"]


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


def _pick_questions(category, levels):
    picks, used = [], {}
    with storage.get_conn() as c:
        for lvl in levels:
            k = used.get(lvl, 0)
            used[lvl] = k + 1
            rows = c.execute(
                "SELECT * FROM question_bank WHERE category_slug = ? AND difficulty = ? ORDER BY id LIMIT 3",
                (category, lvl),
            ).fetchall()
            if rows:
                picks.append(dict(rows[min(k, len(rows) - 1)]))
    return picks


def get_hub():
    return [{"slug": slug, "nav": PAGES[slug]["nav"], "h1": PAGES[slug]["h1"], "description": PAGES[slug]["description"]} for slug in HUB_ORDER]


def get_practice_page(slug):
    cfg = PAGES.get(slug)
    if not cfg:
        return None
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
            "stem": q["stem"],
            "rule": q["rule"],
            "answer_letter": letters[correct] if 0 <= correct < 4 else "?",
            "answer_text": "" if is_matrix else (str(options[correct]) if 0 <= correct < len(options) else ""),
            "is_matrix": is_matrix,
        }
        if is_matrix:
            grid = json.loads(q["grid_json"] or "[]")
            cells = []
            for row in grid:
                for cell in row:
                    cells.append(None if (not cell or cell == "?") else _svg_for_token(cell))
            item["grid_cells"] = cells
            item["options"] = [_svg_for_token(o) for o in options]
        else:
            item["options"] = [str(o) for o in options]
        item["letters"] = [letters[j] for j in range(len(item["options"]))]
        items.append(item)
    others = [p for p in get_hub() if p["slug"] != slug]
    return {"cfg": cfg, "questions": items, "others": others}

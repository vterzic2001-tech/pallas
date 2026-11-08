# coach_agent.py
import json
import random
import os
import re
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

llm = ChatOpenAI(
    model="deepseek-chat",
    base_url="https://api.deepseek.com",
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    temperature=1.1,
    max_tokens=1200,
)

test_llm = ChatOpenAI(
    model="deepseek-chat",
    base_url="https://api.deepseek.com",
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    temperature=0.2,
    max_tokens=600,
)

TASK_PROMPT = """You are PALLAS, an expert psychometric item writer for IQ-test reasoning tasks.
OUTPUT LANGUAGE: ENGLISH ONLY. Every field MUST be in English.
Return ONLY valid JSON. No markdown fences. No commentary before or after.

Category: {category}
Difficulty: {difficulty}/5

=== STEP 1: CHOOSE A PATTERN THAT MATCHES THE DIFFICULTY ===

STRICT DIFFICULTY LADDER (violating this is a failure):

sequences:
  1 = arithmetic only (+n) OR simple alternation (a,b,a,b)
  2 = geometric (xn) OR perfect squares (1,4,9,16)
  3 = affine (xn+c) OR interleaved two sequences
  4 = alternating operations (x2, +3, x2, +3) OR (xn then +n)
  5 = MULTIPLICATIVE / FIBONACCI-LIKE:
       a_n = a_(n-1) * a_(n-2) + c, or squaring with offset.
  6 = MASTER: Interleaved THREE sequences (e.g., +2, x2, -3 repeating).
  7 = MASTER: Alternating exponents or factorial growth.
  8 = MASTER: Two rules applied simultaneously (e.g., n^2 + n).
  9 = MASTER: Nested logic (e.g., previous term + sum of its digits).
  10 = GRANDMASTER: Highly abstract, multi-step operations.
       CRITICAL FOR LEVELS 8-10: You MUST provide at least 5 visible terms.
       DO NOT use "x^2 - 1" (that is a Level 5 rule).
       ABSOLUTELY FORBIDDEN at difficulty 5:
         * xn + c (like x2+1) — that is difficulty 3
         * xn only              — that is difficulty 2
         * +n only              — that is difficulty 1
       If you cannot construct a valid difficulty-5 sequence, LOWER the number count
       or use a DIFFERENT difficulty-5 pattern from the list above.

analogies:
  1 = category:member (apple:fruit) OR part:whole (wheel:car)
  2 = function:tool (knife:cut) OR cause:effect (rain:flood)
  3 = synonym OR antonym with nuance
  4 = degree/intensity (warm:hot :: cool:cold)
  5 = abstract relation (thesis:antithesis :: synthesis:?) — must require reasoning

matrices:
  1 = fill Latin square, single shape
  2 = shape Latin square, single fill
  3 = shape AND fill as simultaneous Latin squares
  4 = rotation across row (90° left) + fill alternation
  5 = multi-attribute change (e.g. number of sides increases AND fill cycles)

=== STEP 2: DERIVE BEFORE YOU WRITE (STRICT MATH) ===
CRITICAL: You must calculate the math perfectly. Double-check your arithmetic.
For sequences, your "derivation" field MUST look like:
  "a_1=2; a_2=2*2+1=5; a_3=5*2+1=11; a_4=11*2+1=23; a_5=23*2+1=47; a_6=47*2+1=95"
You MUST physically write out EVERY visible term and calculate the next term exactly.
Ensure the correct option matches your calculated next term EXACTLY.
Do NOT invent complex sequences that you cannot calculate. Stick to simpler rules if needed.
Keep the 'rule' description simple. Do not use fancy words like 'interleaved' or 'consecutive' unless they are 100% mathematically accurate. Just describe the basic operation.


Before writing the final JSON, construct the sequence (or grid) term by term.
For sequences, your "derivation" field MUST look like:
  "a_1=2; a_2=a_1*1+1=3; a_3=a_2*2+1=7; a_4=a_3*3+1=22; a_5=a_4*4+1=89; a_6=a_5*5+1=446"
You MUST physically write out EVERY visible term.
If your derivation does not match the visible terms you plan to show, CHANGE THE RULE.
Do NOT state a rule you have not verified against every term.

For matrices, your derivation field must describe each row and column explicitly.

For analogies, your derivation field must state the precise relation in A:B, then verify C:D follows the same relation.

=== STEP 3: NUMBER LIMITS ===

- All numeric values must be < 100,000.
- For numeric options, at least 2 should be near-misses, 2 clearly wrong.
- Do NOT use "all of the above" / "none of the above".
- Do NOT prefix options with letters like "A ", "B ", "1. ". Just the text.

{previous_block}

=== OUTPUT SCHEMA (order matters — write derivation FIRST) ===
{
  "derivation": "step-by-step computation proving the rule matches every visible term",
  "rule": "one-sentence rule statement, DERIVED FROM derivation above (English)",
  "category": "{category}",
  "difficulty": {difficulty},
  "grid": [],
  "stem": "the question ending with '?'",
  "options": ["option 1", "option 2", "option 3", "option 4"],
  "correct_index": 0,
  "why_wrong": {
    "0": "why tempting but wrong (English)",
    "1": "why tempting but wrong",
    "2": "why tempting but wrong",
    "3": "why tempting but wrong"
  }
}

CRITICAL FOR MATRICES: If category is matrices, the stem MUST be exactly 'What shape belongs in the missing cell?' and the grid MUST be populated. Do not write a descriptive paragraph.
Set correct_index to the 0-3 index of the truly correct option.
In why_wrong, omit the key equal to correct_index.
"""

EXPLAIN_PROMPT = """You are PALLAS, a patient reasoning coach.
OUTPUT LANGUAGE: ENGLISH ONLY.

Item:
{stem}

Options:
0) {opt0}
1) {opt1}
2) {opt2}
3) {opt3}

Correct answer: index {correct_index} ({correct_text})
Rule: {rule}
Model's derivation: {derivation}

User answered: index {user_index} ({user_text})
Is user correct? {is_correct}

Write a short coaching response (max 120 words, plain English, no LaTeX, no asterisks, no bullets). Structure:
1. If correct: one-sentence affirmation, then state the rule clearly, showing ONE step from the derivation as proof.
2. If wrong: one sentence naming why {user_text} is tempting, then state the rule, then show why {correct_text} follows (using a step from the derivation).
3. End with: "Next time, look for ...".

Tone: warm, direct. Plain prose.
"""



VERIFY_PROMPT = """You are a strict math verifier. A task generator claims the following.

Stem: {stem}
Options: {options}
Claimed correct index: {correct_index} -> {correct_text}
Rule: {rule}
Derivation: {derivation}

Your job (do the math YOURSELF, do not trust the derivation):
1. Extract the visible numeric terms from the stem in order.
2. Apply the mathematical operation you deduce to compute the next term.
3. Does your computed next term exactly equal the option at `correct_index`?

RULES:
- Focus ONLY on the numbers. Do NOT reject a task just because the text description of the rule is worded poorly (e.g. using "consecutive" instead of "arithmetic progression"). 
- If the math works out and the correct_index points to the computed answer, it is VALID.
- Do NOT write conversational text. Do NOT say "wait" or "rechecking".

Output ONLY this JSON:
{{"valid": true_or_false, "reason": "the exact arithmetic you verified"}}
"""


def _sanitize_matrices(grid, options):
    shapes = ['triangle', 'square', 'pentagon', 'circle', 'star', 'hexagon']
    
    def clean_cell(cell, is_missing=False):
        if is_missing: return '?'
        if not cell or str(cell).strip() == "": return 'circle_light'
        c_lower = str(cell).lower()
        found_shape = next((s for s in shapes if s in c_lower), 'circle')
        found_fill = 'dark' if any(w in c_lower for w in ['dark', 'gray', 'grey', 'black', 'filled']) else 'light'
        return f"{found_shape}_{found_fill}"

    # Očisti mrežu
    if grid and len(grid) == 3:
        sanitized_grid = []
        for i, row in enumerate(grid):
            if len(row) != 3: continue
            new_row = []
            for j, cell in enumerate(row):
                # Zadnja ćelija (2,2) je uvijek upitnik
                new_row.append(clean_cell(cell, is_missing=(i==2 and j==2)))
            sanitized_grid.append(new_row)
        if len(sanitized_grid) == 3:
            grid = sanitized_grid

    # Očisti opcije (pretvori "hexagon" u "hexagon_light")
    if options:
        options = [clean_cell(opt) for opt in options]

    # Ako mreža nije 3x3 ili ima praznih redova, popuni je
    if not grid or len(grid) != 3:
        grid = [['circle_light', 'square_light', 'triangle_light'], 
                ['square_light', 'triangle_light', 'circle_light'], 
                ['triangle_light', 'circle_light', '?']]
    for i in range(3):
        if len(grid[i]) != 3:
            while len(grid[i]) < 3: grid[i].append('circle_light')
        for j in range(3):
            if i == 2 and j == 2:
                grid[i][j] = '?'
            elif not grid[i][j]:
                grid[i][j] = 'circle_light'

    return grid, options

def _extract_json(text: str) -> dict:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No JSON object found in LLM output")
    return json.loads(text[start:end + 1])


def _clean_options(options):
    out = []
    for opt in options:
        s = str(opt).strip()
        s = re.sub(r"^[A-Da-d][\.\):\-]\s*", "", s)
        s = re.sub(r"^\d+[\.\):\-]\s*", "", s)
        out.append(s.strip())
    return out


def _generate_once(category: str, difficulty: int, previous_stem: str = None) -> dict:
    if previous_stem:
        previous_block = (
            'A task you just generated had this stem:\n'
            f'"{previous_stem}"\n'
            'Do NOT reuse its template, its rule, or its answer format. '
            'Invent a genuinely different item at the same difficulty level.'
        )
    else:
        previous_block = ""

    prompt = (TASK_PROMPT
        .replace("{category}", category)
        .replace("{difficulty}", str(difficulty))
        .replace("{previous_block}", previous_block))
    raw = llm.invoke(prompt).content
    data = _extract_json(raw)

    assert data["category"] == category
    assert len(data["options"]) == 4
    assert 0 <= data["correct_index"] <= 3
    assert "derivation" in data, "Model did not output derivation field"
    assert "rule" in data, "Model did not output rule field"
    data["options"] = _clean_options(data["options"])
    
    # --- SANITIZACIJA MATRICA ---
    if data.get("category") == "matrices":
        data["grid"], data["options"] = _sanitize_matrices(data.get("grid"), data["options"])
    # ----------------------------

    # --- PROVJERA ZA MATRICE ---
    if data.get("category") == "matrices":
        grid = data.get("grid")
        if not grid or len(grid) != 3 or any(len(row) != 3 for row in grid):
            raise ValueError("Model nije vratio ispravnu 3x3 mrežu (grid).")
        # Provjeri je li svaka ćelija u formatu "oblik_boja" ili "?"
        for row in grid:
            for cell in row:
                if cell != "?" and "_" not in cell:
                    raise ValueError(f"Neispravan format ćelije: {cell}. Treba biti 'oblik_boja'.")
    # ---------------------------

    # --- FORSIRANI SHUFFLE ---
    correct_text = data["options"][data["correct_index"]]
    random.shuffle(data["options"])
    data["correct_index"] = data["options"].index(correct_text)
    if "why_wrong" in data:
        data["why_wrong"] = {} # Očisti why_wrong jer su indeksi promijenjeni
    # -------------------------

    return data



def _verify_task(task: dict) -> tuple:
    """Second-LLM verification. Returns (ok: bool, reason: str)."""
    if task["category"] != "sequences":
        return True, "skip-non-sequence"
    prompt = VERIFY_PROMPT.format(
        stem=task["stem"],
        options=task["options"],
        correct_index=task["correct_index"],
        correct_text=task["options"][task["correct_index"]],
        rule=task["rule"],
        derivation=task.get("derivation", ""),
    )
    try:
        raw = test_llm.invoke(prompt).content
        data = _extract_json(raw)
        return bool(data.get("valid", False)), data.get("reason", "")
    except Exception as e:
        return False, f"verifier-error: {e}"


def generate_task(category: str, difficulty: int, previous_stem: str = None,
                  max_retries: int = 2) -> dict:
    """Generate + verify with retry. Raises ValueError if all retries fail."""
    last = "no attempts"
    for attempt in range(max_retries + 1):
        try:
            task = _generate_once(category, difficulty, previous_stem)
            ok, reason = _verify_task(task)
            if ok:
                pass # print(f"  [verify OK on attempt {attempt+1}]")
                return task
            pass # print(f"  [verify FAIL on attempt {attempt+1}: {reason}]")
            last = reason
        except Exception as e:
            print(f"  [gen error on attempt {attempt+1}: {e}]")
            last = str(e)
    raise ValueError(f"Task generation failed after {max_retries+1} attempts: {last}")


def explain_answer(task: dict, user_index: int) -> str:
    prompt = EXPLAIN_PROMPT.format(
        stem=task["stem"],
        opt0=task["options"][0],
        opt1=task["options"][1],
        opt2=task["options"][2],
        opt3=task["options"][3],
        correct_index=task["correct_index"],
        correct_text=task["options"][task["correct_index"]],
        rule=task["rule"],
        derivation=task.get("derivation", ""),
        user_index=user_index,
        user_text=task["options"][user_index],
        is_correct=(user_index == task["correct_index"]),
    )
    return test_llm.invoke(prompt).content.strip()


# ==========================================
# CHAT ABOUT TASK
# ==========================================
CHAT_PROMPT = """You are PALLAS, a patient cognitive trainer helping a student understand an IQ-style task.

TASK CONTEXT:
Question: {stem}
{grid_info}

Options:
A) {opt0}
B) {opt1}
C) {opt2}
D) {opt3}

Correct answer: {correct_letter}) {correct_text}
User's answer: {user_letter}) {user_text}
Was the user correct? {is_correct}
Underlying rule: {rule}

CONVERSATION SO FAR:
{history}

USER'S NEW MESSAGE: {message}

CRITICAL INSTRUCTIONS - HOW TO PERSONALIZE:

IF the user was CORRECT (is_correct = "Yes"):
- NEVER say "your answer was wrong" or "you missed..."
- NEVER explain why their answer was tempting (it was correct!)
- Congratulate them briefly
- Explain the rule MORE DEEPLY - add nuance or edge cases
- If they ask "explain simpler", simplify the rule while confirming they got it right
- If they ask for strategy, focus on how to spot this pattern faster next time

IF the user was WRONG (is_correct = "No"):
- Acknowledge their specific wrong answer by name (e.g. "Your answer of 1022 is close...")
- Explain WHY their answer was tempting (what pattern it accidentally fits)
- Then explain the CORRECT rule step by step
- If they ask "explain simpler", break down the correct logic in smaller steps
- If they ask for strategy, focus on how to avoid this specific trap

GENERAL RULES:
- Respond in the SAME LANGUAGE as the user's message (Croatian or English)
- Be warm, patient, encouraging - never condescending
- Keep responses under 150 words
- NO markdown, NO LaTeX, NO asterisks, NO bullet lists
- Plain, conversational prose only

Respond as PALLAS:"""


def _format_grid_for_chat(task):
    if task.get("category") != "matrices" or not task.get("grid"):
        return ""
    grid = task["grid"]
    lines = ["Grid (3x3, with ? in bottom-right):"]
    for i, row in enumerate(grid):
        lines.append(f"  Row {i+1}: {', '.join(row)}")
    return "\n".join(lines)


def chat_about_task(task, user_index, message, history=None):
    """Chat with PALLAS about a specific task."""
    if history is None:
        history = []
    
    history_str = ""
    for msg in history:
        role = "User" if msg.get("role") == "user" else "PALLAS"
        history_str += f"{role}: {msg.get('content', '')}\n"
    if not history_str:
        history_str = "(first message in conversation)"
    
    letters = ["A", "B", "C", "D"]
    prompt = CHAT_PROMPT.format(
        stem=task["stem"],
        grid_info=_format_grid_for_chat(task),
        opt0=task["options"][0],
        opt1=task["options"][1],
        opt2=task["options"][2],
        opt3=task["options"][3],
        correct_letter=letters[task["correct_index"]],
        correct_text=task["options"][task["correct_index"]],
        user_letter=letters[user_index],
        user_text=task["options"][user_index],
        is_correct="Yes" if user_index == task["correct_index"] else "No",
        rule=task["rule"],
        history=history_str,
        message=message,
    )
    
    return test_llm.invoke(prompt).content.strip()

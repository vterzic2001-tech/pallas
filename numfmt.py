# -*- coding: utf-8 -*-
"""Formatiranje velikih brojeva za prikaz (zarez kao razdjelnik tisucica: 11316 -> 11,316)."""
import re

# Broj od 4+ znamenke koji nije dio vec formatiranog broja (11,316), decimale (3.14) ni duljeg niza znamenki.
_NUM_RE = re.compile(r"(?<![\d.,])(\d{4,})(?!\d)")


def fmt_numbers(text):
    """U tekstu formatira sve cijele brojeve >= 1000 s zarezom kao razdjelnikom tisucica."""
    if not isinstance(text, str):
        return text
    return _NUM_RE.sub(lambda m: f"{int(m.group(1)):,}", text)


def _fmt_option(o):
    """Opcija moze biti string (token/tekst) ili broj (npr. sequences opcije su int)."""
    if isinstance(o, bool):
        return o
    if isinstance(o, int):
        return f"{o:,}"
    return fmt_numbers(o)


def fmt_task(task):
    """Kopija zadatka s formatiranim brojevima u tekstualnim poljima (za prikaz korisniku)."""
    t = dict(task)
    for key in ("stem", "rule", "explanation"):
        if isinstance(t.get(key), str):
            t[key] = fmt_numbers(t[key])
    if isinstance(t.get("options"), list):
        t["options"] = [_fmt_option(o) for o in t["options"]]
    if isinstance(t.get("why_wrong"), dict):
        t["why_wrong"] = {k: fmt_numbers(v) for k, v in t["why_wrong"].items()}
    return t

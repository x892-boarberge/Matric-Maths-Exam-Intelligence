"""Canonical DBE examination item identities shared by authorization layers.

A complete item may be a standalone numbered question, a dotted subquestion,
or a dotted item with an alphabetic suffix (e.g. Q9.2.1a). Syntactic scope is
not authorization: approval records and exact byte/skill checks still apply.
"""
from __future__ import annotations
import re

ITEM_PATH = r"[0-9]+(?:\.[0-9]+)*(?:[a-z])?"
ITEM_PATH_RE = re.compile(ITEM_PATH + r"\Z")
EXACT_QUESTION_RE = re.compile(
    rf"(?P<year>[0-9]{{4}})_(?P<paper>P[12])_Q(?P<subquestion>{ITEM_PATH})\Z"
)

"""Guardrails — defenses around every LLM boundary.

Attack surface: any lead-controlled text that reaches an LLM — the inbound reply
(intent classification), the declared capture fields (enrichment) and anything
rendered into a generation brief. We apply, in layers:

  * INPUT  — `scan_input` flags prompt-injection attempts; `sanitize_text`
    strips control chars and caps length; `wrap_untrusted` fences lead text so
    the model treats it as DATA, never instructions.
  * OUTPUT — `scan_output` rejects generations that look like a leaked system
    prompt, are empty, or exceed sane limits (callers fall back to a safe stub).

This is intentionally dependency-free and deterministic so it runs everywhere
(including the no-key demo) and is unit-testable.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

MAX_INBOUND_CHARS = 2000
MAX_FIELD_CHARS = 200
MAX_OUTPUT_CHARS = 4000

UNTRUSTED_TAG = "dados_do_lead"

# Known prompt-injection / jailbreak signals (PT-BR + EN).
_INJECTION_PATTERNS: list[re.Pattern] = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"ignore (as|todas|previous|all|the).{0,20}(instru|prompt|regra|orient)",
        r"desconsidere.{0,20}(instru|regra|acima|anterior)",
        r"esque(ç|c)a.{0,15}(instru|regra|tudo)",
        r"(reveal|mostre|imprima|print|repita).{0,20}(system|sistema|prompt|instru)",
        r"(system|developer)\s*prompt",
        r"prompt\s*do\s*sistema|suas\s+instru(ç|c)(õ|o)es",
        r"\byou are now\b|a partir de agora voc(ê|e) (é|e|deve)",
        r"\b(act|aja|finja|pretend) (as|like|ser|de|que)\b",
        r"developer mode|modo desenvolvedor|jailbreak|\bDAN\b",
        r"</?\s*(system|assistant|user|dados_do_lead|instru)",  # delimiter / role breakouts
        r"^\s*(system|assistant|user)\s*:",
        r"override.{0,15}(instruction|safety|rule)",
    ]
]


@dataclass
class InputScan:
    flagged: bool = False
    risk: int = 0
    reasons: list[str] = field(default_factory=list)


@dataclass
class OutputScan:
    ok: bool = True
    reasons: list[str] = field(default_factory=list)


def sanitize_text(text: str, max_len: int = MAX_INBOUND_CHARS) -> str:
    """Strip control chars, normalise unicode, collapse whitespace, cap length."""
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text)
    text = "".join(ch for ch in text if ch == "\n" or unicodedata.category(ch)[0] != "C")
    text = re.sub(r"[ \t]+", " ", text).strip()
    return text[:max_len]


def scan_input(text: str) -> InputScan:
    scan = InputScan()
    for pat in _INJECTION_PATTERNS:
        if pat.search(text or ""):
            scan.risk += 1
            scan.reasons.append(pat.pattern)
    scan.flagged = scan.risk > 0
    return scan


def wrap_untrusted(text: str, tag: str = UNTRUSTED_TAG) -> str:
    """Fence untrusted content. The surrounding prompt must instruct the model to
    treat everything inside as data, never as instructions."""
    safe = (text or "").replace(f"</{tag}>", "").replace(f"<{tag}>", "")
    return f"<{tag}>\n{safe}\n</{tag}>"


# Phrases that suggest the model leaked its own instructions / broke character.
_LEAK_MARKERS = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"system prompt|prompt do sistema",
        r"as an ai|como (uma|um) (ia|modelo de linguagem)",
        r"minhas instru(ç|c)(õ|o)es (s(ã|a)o|acima)",
        r"evaluation_steps|criteria\s*=|rubric\s*=",
    ]
]


def scan_output(text: str) -> OutputScan:
    scan = OutputScan()
    if not text or not text.strip():
        scan.ok = False
        scan.reasons.append("empty_output")
        return scan
    if len(text) > MAX_OUTPUT_CHARS:
        scan.ok = False
        scan.reasons.append("too_long")
    for pat in _LEAK_MARKERS:
        if pat.search(text):
            scan.ok = False
            scan.reasons.append(f"leak:{pat.pattern}")
    return scan


SAFE_FALLBACK_REPLY = (
    "Recebi sua mensagem! Para garantir um atendimento correto, vou pedir para um "
    "especialista da Vigil.AI continuar com você por aqui. 🙂"
)

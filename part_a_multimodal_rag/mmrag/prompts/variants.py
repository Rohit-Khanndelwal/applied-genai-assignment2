"""Prompt variants for the A5 ablation. Every builder returns chat messages for the same inputs:
question, retrieved sources, ontology route, conversation history.

zero_shot        minimal instruction, no examples
fstring          Python f-string with explicit rules
three_shot       f-string rules + 3 worked examples (text, table, image)
jinja2           Jinja2 template with ontology placeholders and modality-conditional rules
create           CREATE framework (Character, Request, Examples, Adjustments, Type, Extras)
react            ReAct (Thought / Action: search[...] / Observation / Answer) - multi-step, see pipeline
jinja2_optimized jinja2 + instruction and demos learned by the self-improving loop (optimizer.py)
"""
from __future__ import annotations

import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

TEMPLATES = Path(__file__).parent / "templates"
_env = Environment(loader=FileSystemLoader(TEMPLATES), undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
DOMAIN = "Indian banking & finance (annual reports, RBI publications, investor presentations, Basel disclosures)"
REFUSE = "I could not find enough evidence in the indexed documents to answer this reliably."
BASE_INSTRUCTION = "You are a banking research assistant. Answer the analyst's question from the provided document sources."

THREE_SHOTS = [
    ("What was the bank's CASA ratio at the end of FY24?",
     "[S1] Bank Annual Report FY24 p.18 (table)\n| Metric | FY23 | FY24 |\n|---|---|---|\n| CASA ratio (%) | 44.2 | 42.8 |",
     "The CASA ratio was 42.8% at the end of FY24, down from 44.2% in FY23 [S1]."),
    ("Why did the regulator raise the risk weight on unsecured consumer credit?",
     "[S1] RBI circular p.1 (text)\nThe Reserve Bank has observed high growth in certain components of consumer credit ... "
     "it has been decided to increase the risk weights by 25 percentage points to 125 per cent.",
     "Because consumer credit was growing rapidly, the RBI raised risk weights on it by 25 percentage points to 125% [S1]."),
    ("What does the chart show about digital transaction share?",
     "[S1] Investor Presentation Q2 FY25 p.9 (image)\nChart: Share of digital transactions\nChart data:\n| Category | Share % |\n|---|---|\n| FY22 | 87 |\n| FY25 H1 | 97 |",
     "The chart shows the share of digital transactions rising from 87% in FY22 to 97% in H1 FY25 [S1]."),
]


def source_label(c) -> str:
    m = c.meta
    inst = m.get("institution", "")
    return f"{inst + ' ' if inst and inst != 'unknown' else ''}{m.get('doc_type', '').replace('_', ' ')} " \
           f"{m.get('fiscal_year', '')} | {c.source.split('/')[-1]} p.{c.page} ({c.modality})".replace("  ", " ")


def sources_block(items) -> str:
    return "\n".join(f"[S{i}] {source_label(r.chunk)}\n{r.chunk.text}" for i, r in enumerate(items, 1))


def _hist(history) -> str:
    if not history:
        return ""
    t = history[-1]
    return f"Q: {t.rewritten} A: {t.answer[:200]}"


def zero_shot(q, items, route, history, **_):
    return [{"role": "user", "content": f"Answer the question using the context. Cite sources as [S#].\n\n"
             f"Context:\n{sources_block(items)}\n\nQuestion: {q}\nAnswer:"}]


def fstring(q, items, route, history, **_):
    h = f"\nConversation so far: {_hist(history)}\n" if history else ""
    system = (f"{BASE_INSTRUCTION}\nRules:\n1. Use only the numbered sources.\n2. Cite every claim like [S1].\n"
              f"3. Copy numbers and units exactly.\n4. If the answer is not in the sources reply: \"{REFUSE}\"\n"
              f"5. Maximum 3 sentences.")
    return [{"role": "system", "content": system},
            {"role": "user", "content": f"{h}Sources:\n{sources_block(items)}\n\nQuestion: {q}"}]


def three_shot(q, items, route, history, **_):
    msgs = fstring(q, items, route, history)
    shots = "\n\n".join(f"Example {i}\nSources:\n{ctx}\nQuestion: {qq}\nAnswer: {a}" for i, (qq, ctx, a) in enumerate(THREE_SHOTS, 1))
    msgs[0]["content"] += "\n\n" + shots
    return msgs


def jinja2(q, items, route, history, instruction: str = BASE_INSTRUCTION, demos=None, **_):
    out = _env.get_template("answer.j2").render(
        instruction=instruction, modalities={r.chunk.modality for r in items}, route=route, max_sentences=3,
        demos=demos or [], history=_hist(history), domain=DOMAIN, question=q,
        sources=[{"label": source_label(r.chunk), "text": r.chunk.text} for r in items])
    sys_part, user_part = out.split("<<<SPLIT>>>")
    return [{"role": "system", "content": sys_part.strip()}, {"role": "user", "content": user_part.strip()}]


def create(q, items, route, history, **_):
    system = ("C - Character: You are a senior credit and regulatory analyst at an Indian bank.\n"
              "R - Request: Answer the analyst's question using only the numbered sources.\n"
              f"E - Examples: \"{THREE_SHOTS[0][2]}\"\n"
              "A - Adjustments: copy figures exactly with units; mention the fiscal year; "
              f"if evidence is missing reply \"{REFUSE}\"\n"
              "T - Type of output: 1-3 plain sentences, each ending with source ids like [S1].\n"
              "E - Extras: prefer table sources for numbers and image/chart sources for trends.")
    return [{"role": "system", "content": system},
            {"role": "user", "content": f"Sources:\n{sources_block(items)}\n\nRequest: {q}"}]


REACT_SYSTEM = (
    f"{BASE_INSTRUCTION}\nYou can use one tool: search[<query>] which returns more numbered sources.\n"
    "Use this format:\nThought: <reasoning about what is missing>\nAction: search[<query>]   (optional, at most 2 times)\n"
    "Observation: <tool output, provided to you>\n...\nThought: I can answer now.\n"
    "Answer: <1-3 sentences with citations like [S1]>\n"
    f"If the sources never contain the answer, give Answer: {REFUSE}")


def react(q, items, route, history, **_):
    return [{"role": "system", "content": REACT_SYSTEM},
            {"role": "user", "content": f"Sources:\n{sources_block(items)}\n\nQuestion: {q}"}]


def load_optimized(path: Path) -> dict:
    if Path(path).exists():
        return json.loads(Path(path).read_text())
    return {"instruction": BASE_INSTRUCTION, "demos": []}


def jinja2_optimized(q, items, route, history, optimized: dict | None = None, **_):
    o = optimized or {"instruction": BASE_INSTRUCTION, "demos": []}
    return jinja2(q, items, route, history, instruction=o["instruction"], demos=o.get("demos", []))


VARIANTS = {"zero_shot": zero_shot, "fstring": fstring, "three_shot": three_shot, "jinja2": jinja2,
            "create": create, "react": react, "jinja2_optimized": jinja2_optimized}

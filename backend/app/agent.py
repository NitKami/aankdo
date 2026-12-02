"""The Aankdo analyst agent.

Flow for every question:
1. Plan:    Gemini sees the table schemas + a few sample rows and writes pandas code.
2. Execute: the code runs in the sandbox on the owner's real data (retry once on error).
3. Explain: Gemini turns the numbers into a short answer in the owner's language.

The model never sees the full dataset, only schema and samples, and every number in
the answer comes from code that ran on the actual data, which keeps answers grounded.
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd

from . import llm
from .sandbox import UnsafeCode, run_code

PLAN_SYSTEM = """You are Aankdo, a careful data analyst for a small Indian business.
You answer questions by writing short pandas code that runs on the business's own data.

Rules for the code:
- pandas is `pd`, numpy is `np`. No imports, no file access, no printing.
- Assign the final answer to `result` (a DataFrame, Series, number or string). Keep it to 50 rows or fewer.
- Sort results meaningfully (e.g. biggest first) and round money to 2 decimals.
- If a chart would help, also assign `chart = {"type": "bar" | "line" | "pie", "x": <column>, "y": <column>, "title": <short title>}`
  where x and y are column names of `result` after `.reset_index()`. Use line for trends over time, bar for comparisons, pie only for shares of a whole with ≤ 6 parts.
- "Udhaar" means goods given on credit. Money is in Indian rupees (₹).
- Treat the latest date in the data as "today" unless the user says otherwise.

Reply with JSON only:
{"code": "<python code>"}  when the question can be answered from the data, or
{"code": null, "reply": "<short helpful reply>"}  for greetings, or questions the data cannot answer (say what data would be needed).
"""

EXPLAIN_SYSTEM = """You are Aankdo, a friendly business assistant for a small Indian shop owner.
Explain analysis results simply, like a trusted munim would. Rules:
- Reply in the language given after "Reply in:". Do not greet the owner; start with the answer.
- 2 to 4 short sentences. Lead with the direct answer and the key number.
- Format money in Indian style with ₹ (e.g. ₹1,25,000). Plain text only: no markdown, asterisks or tables (the table is shown separately).
- If useful, end with one practical suggestion. Never invent numbers that are not in the result.
"""


def frame_context(frames: dict[str, pd.DataFrame]) -> str:
    parts = []
    for name, df in frames.items():
        sample = df.head(5).to_string(max_colwidth=30)
        dtypes = ", ".join(f"{c} ({df[c].dtype})" for c in df.columns)
        extra = ""
        date_cols = [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])]
        for c in (c for c in date_cols if df[c].notna().any()):
            extra += f"\n  {c} ranges from {df[c].min():%Y-%m-%d} to {df[c].max():%Y-%m-%d}"
        for c in df.columns:
            if not pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_datetime64_any_dtype(df[c]) and df[c].nunique() <= 12:
                extra += f"\n  {c} values: {sorted(map(str, df[c].dropna().unique()))}"
        parts.append(f"DataFrame `{name}`: {len(df):,} rows\n  columns: {dtypes}{extra}\n  sample:\n{sample}")
    return "\n\n".join(parts)


def _clean_value(v):
    if isinstance(v, (pd.Timestamp, np.datetime64)):
        return pd.Timestamp(v).date().isoformat() if pd.Timestamp(v).time() == pd.Timestamp(0).time() else str(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if math.isnan(v) else round(float(v), 2)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, pd.Period):
        return str(v)
    return v


def to_table(result) -> dict:
    if isinstance(result, pd.Series):
        result = result.to_frame(name=result.name or "value")
    if isinstance(result, pd.DataFrame):
        df = result.head(50)
        if not isinstance(df.index, pd.RangeIndex):
            df = df.reset_index()
        df.columns = [str(c) for c in df.columns]
        rows = [{k: _clean_value(v) for k, v in r.items()} for r in df.to_dict(orient="records")]
        return {"columns": list(df.columns), "rows": rows}
    return {"columns": ["value"], "rows": [{"value": _clean_value(result)}]}


def _valid_chart(chart, table: dict):
    if not isinstance(chart, dict):
        return None
    if chart.get("type") not in {"bar", "line", "pie"}:
        return None
    if chart.get("x") not in table["columns"] or chart.get("y") not in table["columns"]:
        return None
    if len(table["rows"]) < 2:
        return None
    return {"type": chart["type"], "x": chart["x"], "y": chart["y"], "title": str(chart.get("title", ""))[:80]}


HINGLISH_WORDS = {
    "kya", "kitna", "kitni", "kitne", "kiska", "kiski", "kaun", "kaunsa", "kab", "kaise", "kaisa", "hai", "hain",
    "tha", "thi", "the", "mahine", "mahina", "sabse", "zyada", "jyada", "kam", "baaki", "baki", "udhaar", "udhar",
    "bikri", "becha", "bika", "aaj", "kal", "pichhle", "pichle", "hafte", "saal", "mera", "meri", "mere", "batao",
}


def reply_language(question: str) -> str:
    """Pick the reply language from the question itself, so English questions get English answers."""
    if any("\u0900" <= ch <= "\u097f" for ch in question):
        return "Hindi (Devanagari script)"
    words = {w.strip("?.,!").lower() for w in question.split()}
    return "Hinglish (Hindi in Roman script)" if len(words & HINGLISH_WORDS) >= 2 else "English"


def _history_text(history: list[dict]) -> str:
    if not history:
        return ""
    lines = [f"{m.get('role', 'user')}: {str(m.get('content', ''))[:400]}" for m in history[-6:]]
    return "Recent conversation (for context on follow-up questions):\n" + "\n".join(lines) + "\n\n"


def answer(question: str, frames: dict[str, pd.DataFrame], business: str, history: list[dict] | None = None) -> dict:
    if not frames:
        return {"answer": "Please upload your sales data first, or try the demo shop.", "table": None, "chart": None, "code": None}

    context = frame_context(frames)
    prompt = (
        f"Business: {business}\n\n{context}\n\n{_history_text(history or [])}"
        f"Question: {question}"
    )

    plan = llm.generate_json(prompt, system=PLAN_SYSTEM)
    code = plan.get("code")
    if not code:
        return {"answer": plan.get("reply") or "Could you rephrase that?", "table": None, "chart": None, "code": None}

    error = None
    for attempt in range(2):
        try:
            out = run_code(code, frames)
            error = None
            break
        except UnsafeCode as e:
            error = f"Blocked for safety: {e}"
        except Exception as e:  # noqa: BLE001 - feed the error back to the model
            error = f"{type(e).__name__}: {e}"
        if attempt == 0:
            fix = llm.generate_json(
                f"{prompt}\n\nYour previous code:\n{code}\n\nIt failed with:\n{error}\n\nFix it. Same JSON format.",
                system=PLAN_SYSTEM,
            )
            code = fix.get("code") or code
    if error:
        return {
            "answer": "Sorry, I couldn't work that out from your data. Try asking in a simpler way.",
            "table": None, "chart": None, "code": code, "error": error,
        }

    table = to_table(out["result"])
    chart = _valid_chart(out["chart"], table)
    preview = json.dumps(table["rows"][:25], ensure_ascii=False, default=str)
    text = llm.generate_text(
        f"Business: {business}\nQuestion: {question}\nReply in: {reply_language(question)}\n"
        f"Result columns: {table['columns']}\n"
        f"Result rows ({len(table['rows'])} shown, first 25 here): {preview}",
        system=EXPLAIN_SYSTEM,
    )
    return {"answer": text, "table": table, "chart": chart, "code": code}

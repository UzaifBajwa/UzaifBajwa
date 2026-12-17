"""Week 1 project: turn messy bug reports into structured, triage-ready JSON.

Usage:
    python triage.py samples/checkout_crash.txt
    python triage.py samples/*.txt
    echo "login button does nothing" | python triage.py -
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Literal

import anthropic
from pydantic import BaseModel

MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = """You are a senior QA engineer triaging incoming bug reports.

Turn the bug report into a structured ticket. Rules:
- Use only facts stated in the report. Never invent steps, versions or environments.
  When a field is not stated, write "unknown" and list it under missing_info.
- severity: blocker (no workaround, core flow down, data or revenue loss),
  critical (major feature broken, painful workaround), major (feature partly broken),
  minor (cosmetic or edge case with easy workaround), trivial (typos, polish).
- If the report mentions more than one problem, triage the most severe one and put
  the others in secondary_issues.
- missing_info lists the questions a developer would need answered to reproduce it.
- confidence reflects how complete the report is, not how severe it is.
"""

# Hand-written JSON Schema for structured outputs: every property required,
# additionalProperties false, so the API guarantees valid JSON of this shape.
TRIAGE_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "summary": {"type": "string"},
        "severity": {
            "type": "string",
            "enum": ["blocker", "critical", "major", "minor", "trivial"],
        },
        "severity_reason": {"type": "string"},
        "component": {"type": "string"},
        "environment": {
            "type": "object",
            "properties": {
                "platform": {"type": "string"},
                "browser": {"type": "string"},
                "app_version": {"type": "string"},
            },
            "required": ["platform", "browser", "app_version"],
            "additionalProperties": False,
        },
        "steps_to_reproduce": {"type": "array", "items": {"type": "string"}},
        "expected_result": {"type": "string"},
        "actual_result": {"type": "string"},
        "secondary_issues": {"type": "array", "items": {"type": "string"}},
        "missing_info": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
    },
    "required": [
        "title", "summary", "severity", "severity_reason", "component",
        "environment", "steps_to_reproduce", "expected_result", "actual_result",
        "secondary_issues", "missing_info", "confidence",
    ],
    "additionalProperties": False,
}


class Environment(BaseModel):
    platform: str
    browser: str
    app_version: str


class BugTriage(BaseModel):
    """Mirrors TRIAGE_SCHEMA; validates the model's JSON on our side too."""

    title: str
    summary: str
    severity: Literal["blocker", "critical", "major", "minor", "trivial"]
    severity_reason: str
    component: str
    environment: Environment
    steps_to_reproduce: list[str]
    expected_result: str
    actual_result: str
    secondary_issues: list[str]
    missing_info: list[str]
    confidence: Literal["low", "medium", "high"]


class TriageError(RuntimeError):
    pass


def triage(report: str, client: anthropic.Anthropic | None = None) -> BugTriage:
    if not report.strip():
        raise TriageError("Bug report is empty.")
    client = client or anthropic.Anthropic()

    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        # Extraction is a simple task: low effort keeps it fast and cheap.
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": TRIAGE_SCHEMA},
        },
        # If a safety classifier declines, the API retries on a fallback model.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[
            {"role": "user", "content": f"<bug_report>\n{report}\n</bug_report>"}
        ],
    )

    if response.stop_reason == "refusal":
        raise TriageError("Claude declined to process this report.")
    if response.stop_reason == "max_tokens":
        raise TriageError("Response was cut off (max_tokens reached).")

    text = next((b.text for b in response.content if b.type == "text"), None)
    if text is None:
        raise TriageError("No text block in response.")
    return BugTriage.model_validate_json(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", help="bug report files, or - for stdin")
    args = parser.parse_args(argv)

    client = anthropic.Anthropic()
    exit_code = 0
    for path in args.files:
        report = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
        try:
            result = triage(report, client)
            print(json.dumps({"file": path, **result.model_dump()}, indent=2))
        except (TriageError, anthropic.APIError) as exc:
            print(f"{path}: {exc}", file=sys.stderr)
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())

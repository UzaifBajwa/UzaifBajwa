# Week 1: Bug report triage with Claude

Turns messy, real-world bug reports ("app slow", angry Slack messages) into
structured tickets: severity, component, environment, repro steps and the
questions a developer still needs answered.

## What it shows
- Calling the Claude API from Python (`anthropic` SDK)
- **Structured outputs**: a JSON Schema the API is guaranteed to follow, plus
  Pydantic validation on our side
- A system prompt that forbids invented facts ("unknown" + `missing_info`)
- Handling `refusal` / `max_tokens` stop reasons and server-side fallbacks
- Offline tests with a fake client (no API key or spend needed)

## Run it
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...        # from console.anthropic.com
python triage.py samples/*.txt
pytest -q
```

## Things to try (this is the actual learning)
1. Run all 3 samples. Does `vague_slow.txt` get `confidence: low` and a
   long `missing_info` list, or does Claude invent details?
2. Write 5 of your own reports from real bugs you've filed. Where does the
   severity call disagree with yours? Change the severity rubric in
   `SYSTEM_PROMPT` and re-run.
3. Change `effort` from `low` to `high`. Does quality change enough to justify
   the cost? Check `response.usage` to compare token counts.
4. Keep a `results.md` of what you changed and what happened. That log
   becomes the start of your week 6 eval.

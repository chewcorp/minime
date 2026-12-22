---
name: deterministic-gates
description: Use when a step has one right answer from its inputs and would burn tokens in prose - calculation, conversion, counting, regex or vault matching, or a mechanical check. Hand it to a script that prints a JSON report. Scripts report; they never edit without confirmation.
---

# deterministic-gates

A step with one right answer from its inputs belongs in a script. Doing it in prose burns tokens and drifts (A8). This skill names when to offload and how to read the report. It does not restate the calculation.

## Recognise

Offload calculation, conversion, counting, checksums, regex or full-vault matching, and any other check whose pass or fail is mechanical. Keep judgement, ranking and writing in the model.

## Run

1. Reuse a repo script that already does the job. Otherwise copy [`assets/report-template.py`](assets/report-template.py) and fill `check`.
2. Run the script. Take the answer from its JSON report. Do not re-derive the numbers in prose.
3. Scripts report, never edit without confirmation. If the report lists `proposed_edits`, show them and wait. Apply only after that confirmation.

Done when the step's answer comes from the script report and no file was edited without confirmation.

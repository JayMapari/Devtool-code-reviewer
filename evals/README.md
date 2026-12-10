# Review evaluation set

Keep one JSON object per line in `cases.jsonl` with this shape:

```json
{"id":"py-null-check-001","description":"None handling regression","diff":"diff --git ...","expected_findings":[{"file":"src/example.py","line":12,"title":"Handle missing value"}]}
```

Use synthetic or explicitly approved diffs only. Evaluate exact changed-line validity, precision (reported findings matched to expected defects), and recall (expected defects found). Review additions to this set with a maintainer and run it whenever the prompt, provider adapter, or model changes. The first acceptance target is that every emitted finding maps to an added Python line and no fixture regression is silently accepted.

Run the model-backed set from the backend directory with `python ../evals/evaluate.py`. The runner prints case-level counts and aggregate precision/recall; it exits nonzero if a provider call or fixture is invalid. Expected findings are matched by file and line so wording changes do not hide location regressions.

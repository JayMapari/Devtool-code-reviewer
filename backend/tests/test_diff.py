from app.diff import changed_lines_by_file, retain_changed_python_findings
from app.schemas import Finding, Severity

DIFF = """diff --git a/pkg/example.py b/pkg/example.py
--- a/pkg/example.py
+++ b/pkg/example.py
@@ -2,2 +2,3 @@
 keep = True
-old = 1
+new = 2
+extra = 3
"""


def test_maps_added_lines_only():
    assert changed_lines_by_file(DIFF) == {"pkg/example.py": {3, 4}}


def test_discards_non_python_and_unchanged_line_findings():
    valid = Finding(
        severity=Severity.high,
        confidence=0.9,
        file="pkg/example.py",
        line=3,
        title="Bug",
        rationale="Reason",
    )
    unchanged = valid.model_copy(update={"line": 2})
    other_language = valid.model_copy(update={"file": "pkg/example.js"})
    assert retain_changed_python_findings([valid, unchanged, other_language], DIFF) == [valid]

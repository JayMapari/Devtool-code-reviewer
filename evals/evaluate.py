"""Run synthetic pull-request fixtures against the configured review provider."""

import json
from pathlib import Path

from app.diff import retain_changed_python_findings
from app.providers import get_provider


def main() -> None:
    cases_path = Path(__file__).with_name("cases.jsonl")
    cases = [json.loads(line) for line in cases_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    provider = get_provider()
    true_positive = false_positive = false_negative = 0

    for case in cases:
        result = provider.review(case["diff"], case["description"])
        findings = retain_changed_python_findings(result.findings, case["diff"])
        expected = {(item["file"], item["line"]) for item in case["expected_findings"]}
        actual = {(item.file, item.line) for item in findings}
        matched = expected & actual
        true_positive += len(matched)
        false_positive += len(actual - expected)
        false_negative += len(expected - actual)
        print(f"{case['id']}: expected={len(expected)} found={len(actual)} matched={len(matched)}")

    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 1.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 1.0
    print(f"aggregate: precision={precision:.3f} recall={recall:.3f} tp={true_positive} fp={false_positive} fn={false_negative}")


if __name__ == "__main__":
    main()

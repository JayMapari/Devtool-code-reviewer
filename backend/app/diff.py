import re

HUNK = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def changed_lines_by_file(diff: str) -> dict[str, set[int]]:
    """Map each diff path to added-line numbers; removed and context lines are excluded."""
    result: dict[str, set[int]] = {}
    current_file: str | None = None
    new_line = 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[4:].split("\t", 1)[0]
            current_file = None if path == "/dev/null" else path.removeprefix("b/")
            if current_file is not None:
                result.setdefault(current_file, set())
        elif line.startswith("@@"):
            match = HUNK.search(line)
            if match:
                new_line = int(match.group(3))
        elif current_file is not None and line.startswith("+") and not line.startswith("+++"):
            result[current_file].add(new_line)
            new_line += 1
        elif current_file is not None and line.startswith(" "):
            new_line += 1
        elif current_file is not None and line.startswith("-") and not line.startswith("---"):
            continue
    return result


def retain_changed_python_findings(findings: list, diff: str) -> list:
    changed = changed_lines_by_file(diff)
    return [
        item
        for item in findings
        if item.file.endswith(".py") and item.file in changed and item.line in changed[item.file]
    ]

#!/usr/bin/env python3

import ast
import json
import subprocess
import sys
from pathlib import Path


REPORT_PATH = Path("syntax-check-report.md")


def run(command):
    return subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
    )


def main():
    tracked = run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    )
    if tracked.returncode != 0:
        print(tracked.stderr, file=sys.stderr)
        return tracked.returncode

    checked = []
    skipped = []
    errors = []

    for raw_path in tracked.stdout.split("\0"):
        if not raw_path:
            continue

        path = Path(raw_path)
        if not path.is_file():
            continue

        if path.suffix.lower() == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8"), filename=raw_path)
                checked.append((raw_path, "python"))
            except (SyntaxError, UnicodeDecodeError) as error:
                errors.append((raw_path, str(error)))
            continue

        info = run(["prettier", "--file-info", raw_path])
        if info.returncode != 0:
            errors.append((raw_path, info.stderr.strip() or "Unable to inspect file"))
            continue

        try:
            parser = json.loads(info.stdout).get("inferredParser")
        except (json.JSONDecodeError, AttributeError):
            errors.append((raw_path, "Prettier returned invalid file information"))
            continue

        if parser is None:
            skipped.append(raw_path)
            continue

        result = run(["prettier", "--", raw_path])
        if result.returncode == 0:
            checked.append((raw_path, parser))
        else:
            errors.append(
                (raw_path, result.stderr.strip() or "Syntax parsing failed")
            )

    lines = [
        "# Repository syntax check",
        "",
        f"- Files checked: {len(checked)}",
        f"- Unsupported files skipped: {len(skipped)}",
        f"- Syntax errors: {len(errors)}",
        "",
    ]

    if errors:
        lines.extend(["## Errors", ""])
        for path, message in errors:
            lines.extend([f"### `{path}`", "", "```text", message, "```", ""])
    else:
        lines.extend(["No syntax errors found in supported files.", ""])

    if checked:
        lines.extend(["## Checked files", ""])
        lines.extend(f"- `{path}` ({parser})" for path, parser in checked)
        lines.append("")

    if skipped:
        lines.extend(["## Skipped files (unsupported syntax)", ""])
        lines.extend(f"- `{path}`" for path in skipped)
        lines.append("")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

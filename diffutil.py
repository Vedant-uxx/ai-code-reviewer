import hashlib
import re

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def annotate_patch(patch: str) -> tuple[str, dict[int, str]]:
    """Prefix lines with their new-file line number.

    Returns the annotated text and {line_number: source_text} for added lines.
    """
    out: list[str] = []
    added: dict[int, str] = {}
    new_line = None
    for raw in patch.splitlines():
        m = HUNK.match(raw)
        if m:
            new_line = int(m.group(1))
            out.append(raw)
            continue
        if new_line is None:
            continue
        if raw.startswith("+"):
            out.append(f"{new_line}: {raw}")
            added[new_line] = raw[1:]
            new_line += 1
        elif raw.startswith("-"):
            out.append(f"    {raw}")
        elif raw.startswith("\\"):
            out.append(raw)
        else:
            out.append(f"{new_line}: {raw}")
            new_line += 1
    return "\n".join(out), added


def fingerprint(path: str, category: str, line_text: str) -> str:
    """Stable ID for a finding, independent of line-number shifts."""
    key = f"{path}|{category}|{line_text.strip()}"
    return hashlib.sha1(key.encode()).hexdigest()[:12]
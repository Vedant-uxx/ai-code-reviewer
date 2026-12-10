import json
import os
import re

from dotenv import load_dotenv
from groq import AsyncGroq

from diffutil import annotate_patch, fingerprint

load_dotenv()

client = AsyncGroq()  # reads GROQ_API_KEY
MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")

SKIP_NAMES = ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock")
SKIP_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".pdf",
                 ".lock", ".min.js", ".map")
MAX_PATCH_CHARS = 12000
MIN_CONFIDENCE = 0.6
MAX_COMMENTS = 10
SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}

SYSTEM_PROMPT = """You are a senior engineer reviewing a pull request diff.

Each diff line is prefixed with its line number in the new file, like "12: +code".
Lines without a number were removed.

Rules:
- Only comment on ADDED lines (lines whose text starts with '+').
- Look for: SQL injection, hardcoded passwords or secrets, command injection,
  unsafe deserialization, missing error handling, null/None dereferences, and logic bugs.
- Report each real problem you find. Do NOT report formatting or style nitpicks.
- If there are genuinely no problems, return an empty list.

Respond with ONLY a JSON array, no markdown fences, no extra text.
Each item:
{"line": <the number prefix of the added line, integer>,
 "severity": "high" | "medium" | "low",
 "category": "bug" | "security" | "style" | "performance",
 "comment": "<what is wrong and why, 1-2 sentences>",
 "suggestion": "<how to fix it, short>",
 "confidence": <number from 0 to 1>}"""


def should_review(file: dict) -> bool:
    name = file["filename"]
    if not file.get("patch") or file["status"] == "removed":
        return False
    if name.endswith(SKIP_SUFFIXES) or name.split("/")[-1] in SKIP_NAMES:
        return False
    return True


def parse_json_array(text: str) -> list:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        data = json.loads(text)
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


async def review_file(filename: str, patch: str) -> list[dict]:
    annotated, added = annotate_patch(patch)
    response = await client.chat.completions.create(
        model=MODEL,
        max_tokens=1500,
        temperature=0,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"File: {filename}\n\nDiff:\n{annotated[:MAX_PATCH_CHARS]}",
            },
        ],
    )
    text = response.choices[0].message.content or ""
    

    findings = []
    for item in parse_json_array(text):
        if not isinstance(item, dict):
            continue
        conf = item.get("confidence")
        line = item.get("line")
        if not isinstance(conf, (int, float)) or conf < MIN_CONFIDENCE:
            continue
        if not isinstance(line, int) or line not in added:
            continue
        item["path"] = filename
        item["fp"] = fingerprint(filename, str(item.get("category", "")), added[line])
        findings.append(item)
    return findings


async def review_pr(files: list[dict]) -> list[dict]:
    findings = []
    for f in files:
        if should_review(f):
            findings.extend(await review_file(f["filename"], f["patch"]))
    findings.sort(key=lambda x: SEVERITY_RANK.get(x.get("severity"), 3))
    return findings[:MAX_COMMENTS]
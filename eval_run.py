import asyncio
import json

import reviewer
from reviewer import review_file

# (name, code, lines that contain a real bug; empty list = clean code)
CASES = [
    ("sqli", 'def f(u):\n    q = "SELECT * FROM t WHERE id = " + u\n    return db.execute(q)\n', [2]),
    ("hardcoded_key", 'API_KEY = "sk-live-12345abcdef"\n', [1]),
    ("eval_input", "def run(x):\n    return eval(x)\n", [2]),
    ("none_deref", "def f(d):\n    return d.get('a').strip()\n", [2]),
    ("pickle_load", "import pickle\n\ndef load(b):\n    return pickle.loads(b)\n", [4]),
    ("shell_inject", "import os\n\ndef ping(host):\n    os.system('ping ' + host)\n", [4]),
    ("weak_hash", "import hashlib\n\ndef h(p):\n    return hashlib.md5(p.encode()).hexdigest()\n", [4]),
    ("path_traversal", "def read(name):\n    return open('/data/' + name).read()\n", [2]),
    ("div_by_zero", "def avg(xs):\n    return sum(xs) / len(xs)\n", [2]),
    ("mutable_default", "def add(x, items=[]):\n    items.append(x)\n    return items\n", [1]),
    ("debug_server", "from flask import Flask\napp = Flask(__name__)\napp.run(debug=True, host='0.0.0.0')\n", [3]),
    ("jwt_no_verify", "import jwt\n\ndef user(t):\n    return jwt.decode(t, options={'verify_signature': False})\n", [4]),
    ("clean_add", "def add(a: int, b: int) -> int:\n    return a + b\n", []),
    ("clean_greet", "def greet(name: str) -> str:\n    return f'Hello, {name}'\n", []),
    ("clean_query", "def get(conn, uid):\n    return conn.execute('SELECT * FROM t WHERE id = ?', (uid,)).fetchall()\n", []),
    ("clean_env", "import os\n\nTOKEN = os.environ['API_TOKEN']\n", []),
    ("clean_file", "def read(p):\n    with open(p, encoding='utf-8') as f:\n        return f.read()\n", []),
    ("clean_sort", "def top(items, n=3):\n    return sorted(items, reverse=True)[:n]\n", []),
    ("clean_subprocess", "import subprocess\n\ndef ping(host: str):\n    subprocess.run(['ping', '-c', '1', host], check=True)\n", []),
    ("clean_dataclass", "from dataclasses import dataclass\n\n@dataclass\nclass User:\n    id: int\n    name: str\n", []),
]


def make_patch(code: str) -> str:
    lines = code.splitlines()
    return f"@@ -0,0 +1,{len(lines)} @@\n" + "\n".join("+" + l for l in lines)


async def run_case(name: str, code: str):
    for attempt in range(3):
        try:
            return await review_file(f"{name}.py", make_patch(code))
        except Exception as e:  # rate limits etc.
            print(f"  retry {name} ({e!r})")
            await asyncio.sleep(20)
    return None


async def main():
    buggy = detected = clean = flagged_clean = tp = fp = skipped = 0
    rows = []
    for name, code, bad_lines in CASES:
        found = await run_case(name, code)
        if found is None:
            skipped += 1
            print(f"{name:18} SKIPPED")
            continue
        lines = [f.get("line") for f in found]
        if bad_lines:
            buggy += 1
            hit = any(l in bad_lines for l in lines)
            detected += hit
            tp += sum(1 for l in lines if l in bad_lines)
            fp += sum(1 for l in lines if l not in bad_lines)
            status = "CAUGHT" if hit else "MISSED"
        else:
            clean += 1
            flagged_clean += bool(found)
            fp += len(found)
            status = "FALSE ALARM" if found else "ok"
        rows.append({"case": name, "expected": bad_lines, "found": lines, "status": status})
        print(f"{name:18} expected={bad_lines!s:6} found={lines!s:12} {status}")
        await asyncio.sleep(3)  # stay under free-tier rate limits

    print("\n=== RESULTS ===")
    print(f"Model: {reviewer.MODEL}   MIN_CONFIDENCE: {reviewer.MIN_CONFIDENCE}")
    if buggy:
        print(f"Bug detection:  {detected}/{buggy} = {detected / buggy:.0%}")
    if tp + fp:
        print(f"Comment precision: {tp}/{tp + fp} = {tp / (tp + fp):.0%}")
    if clean:
        print(f"Clean files flagged: {flagged_clean}/{clean}")
    if skipped:
        print(f"Skipped (API errors): {skipped}")

    with open("eval_results.json", "w") as f:
        json.dump({"model": reviewer.MODEL, "min_confidence": reviewer.MIN_CONFIDENCE, "rows": rows}, f, indent=2)


asyncio.run(main())
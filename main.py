import hashlib
import hmac
import os
import re

import httpx
from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request

from github_api import get_pr_files, get_review_comments, post_comment, post_review
from github_auth import get_installation_token
from reviewer import review_pr

load_dotenv()

app = FastAPI()
WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]
ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}
MARKER = re.compile(r"<!-- aicr:([0-9a-f]+) -->")


def verify_signature(body: bytes, signature: str | None) -> bool:
    if not signature:
        return False
    expected = "sha256=" + hmac.new(
        WEBHOOK_SECRET.encode(), body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def inline_body(f: dict) -> str:
    return (
        f"{ICON.get(f.get('severity'), '⚪')} **{f.get('category', 'issue')}** "
        f"({f.get('severity', '?')})\n\n{f.get('comment', '')}\n\n"
        f"💡 {f.get('suggestion', '')}\n\n<!-- aicr:{f['fp']} -->"
    )


async def handle_pull_request(payload: dict) -> None:
    try:
        action = payload["action"]
        repo = payload["repository"]["full_name"]
        pr = payload["pull_request"]["number"]
        head_sha = payload["pull_request"]["head"]["sha"]
        token = await get_installation_token(payload["installation"]["id"])

        files = await get_pr_files(token, repo, pr)
        print(f"PR #{pr} ({action}): {len(files)} file(s), reviewing...")
        findings = await review_pr(files)

        existing = set()
        for c in await get_review_comments(token, repo, pr):
            existing.update(MARKER.findall(c.get("body", "")))
        new = [f for f in findings if f["fp"] not in existing]
        print(f"  {len(findings)} finding(s), {len(new)} new")

        if not new:
            if action == "opened":
                await post_comment(
                    token, repo, pr, "✅ **AI review:** no significant issues found."
                )
            return

        comments = [
            {"path": f["path"], "line": f["line"], "side": "RIGHT", "body": inline_body(f)}
            for f in new
        ]
        summary = f"🤖 **AI review:** {len(new)} new issue(s) found. See inline comments."
        try:
            await post_review(token, repo, pr, head_sha, summary, comments)
        except httpx.HTTPStatusError as e:
            print(f"  inline post failed ({e.response.status_code}), using fallback")
            text = "\n".join(
                f"- `{f['path']}` line {f['line']}: {f.get('comment', '')}" for f in new
            )
            await post_comment(token, repo, pr, f"{summary}\n\n{text}")
        print("Review posted.")
    except Exception as e:
        print(f"ERROR handling PR: {e!r}")


@app.get("/")
def health():
    return {"status": "running"}


@app.post("/webhook")
async def webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: str | None = Header(default=None),
    x_github_event: str | None = Header(default=None),
):
    body = await request.body()
    if not verify_signature(body, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="Invalid signature")

    payload = await request.json()
    if x_github_event == "pull_request" and payload.get("action") in (
        "opened", "synchronize", "reopened",
    ):
        background_tasks.add_task(handle_pull_request, payload)
    return {"ok": True}
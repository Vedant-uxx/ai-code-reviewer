import httpx

API = "https://api.github.com"


def _headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


async def _get_all(client: httpx.AsyncClient, url: str, token: str) -> list[dict]:
    items, page = [], 1
    while True:
        r = await client.get(
            url, headers=_headers(token), params={"per_page": 100, "page": page}
        )
        r.raise_for_status()
        batch = r.json()
        items.extend(batch)
        if len(batch) < 100:
            return items
        page += 1


async def get_pr_files(token: str, repo: str, pr: int) -> list[dict]:
    async with httpx.AsyncClient(timeout=30) as client:
        return await _get_all(client, f"{API}/repos/{repo}/pulls/{pr}/files", token)


async def get_review_comments(token: str, repo: str, pr: int) -> list[dict]:
    async with httpx.AsyncClient(timeout=30) as client:
        return await _get_all(client, f"{API}/repos/{repo}/pulls/{pr}/comments", token)


async def post_comment(token: str, repo: str, pr: int, body: str) -> None:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            f"{API}/repos/{repo}/issues/{pr}/comments",
            headers=_headers(token),
            json={"body": body},
        )
        r.raise_for_status()


async def post_review(
    token: str, repo: str, pr: int, commit_id: str, body: str, comments: list[dict]
) -> None:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            f"{API}/repos/{repo}/pulls/{pr}/reviews",
            headers=_headers(token),
            json={
                "commit_id": commit_id,
                "body": body,
                "event": "COMMENT",
                "comments": comments,
            },
        )
        r.raise_for_status()
import os
import time

import httpx
import jwt
from dotenv import load_dotenv

load_dotenv()

APP_ID = os.environ["APP_ID"]


def load_private_key() -> str:
    # On Render: the key text is in PRIVATE_KEY. Locally: read the file at PRIVATE_KEY_PATH.
    key = os.environ.get("PRIVATE_KEY")
    if key:
        return key.replace("\\n", "\n")
    with open(os.environ["PRIVATE_KEY_PATH"], "r") as f:
        return f.read()


def create_jwt() -> str:
    now = int(time.time())
    payload = {"iat": now - 60, "exp": now + 9 * 60, "iss": APP_ID}
    return jwt.encode(payload, load_private_key(), algorithm="RS256")


async def get_installation_token(installation_id: int) -> str:
    url = f"https://api.github.com/app/installations/{installation_id}/access_tokens"
    headers = {
        "Authorization": f"Bearer {create_jwt()}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(url, headers=headers)
        response.raise_for_status()
        return response.json()["token"]
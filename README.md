# AI Code Reviewer

A GitHub App that reviews pull requests with an LLM and posts inline comments on the exact changed lines.

## How it works
PR event -> webhook (HMAC verified) -> GitHub App auth -> fetch diff -> number added lines
-> Groq LLM -> validate lines + confidence filter -> de-duplicate -> inline review comments

## Setup
1. Create a GitHub App: Pull requests (read/write), Contents (read), event "Pull request".
2. Copy `.env.example` to `.env` and fill in the values.
3. `pip install -r requirements.txt`, then `uvicorn main:app --reload --port 8000`.
4. Expose the server and set the app's Webhook URL to `https://<your-url>/webhook`.

## Privacy
Diffs are sent to an LLM provider. Don't use this on code you aren't allowed to share.
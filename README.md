# Recruit-AI

Recruit-AI is an agentic recruitment platform for working with candidate resumes and profiles. It combines resume search, shortlist management, and candidate-specific research/chat flows backed by FastAPI, SQLite, Chroma, and Azure OpenAI.

## What It Does

- Searches resumes in `data/resumes` using hybrid retrieval and reranking.
- Stores shortlisted candidates in a local SQLite database.
- Exposes candidate workspace, chat, and research endpoints for recruiter workflows.
- Uses Azure OpenAI for LLM and embedding calls.
- Integrates optional GitHub and LeetCode research tools for candidate enrichment.

## Project Layout

- `src/recruit_ai/app/main.py` - FastAPI application entrypoint.
- `src/recruit_ai/app/mcp_server.py` - MCP server exposing the recruiting tools to AI clients.
- `src/recruit_ai/app/api/routes/` - HTTP routes for search, shortlist, and candidate workflows.
- `src/recruit_ai/app/services/` - Business logic for search, workspace, chat, and research.
- `src/recruit_ai/app/agents/` - Supervisor and specialist agent graph components.
- `src/recruit_ai/app/rag/` - Resume ingestion, embeddings, retrieval, and reranking.
- `src/recruit_ai/app/db/` - SQLite database setup and SQLAlchemy models.
- `frontend/` - React and Vite user interface that proxies API calls to the backend.
- `data/` - Runtime data, including resumes, GitHub profile exports, Chroma storage, and the SQLite database.

## Requirements

- Python 3.14 or newer.
- Node.js 20.19 or newer for the frontend.
- An Azure OpenAI resource with chat and embedding deployments.
- A GitHub token if you want the GitHub integration to work.
- Resume files placed in `data/resumes`.

## Environment Variables

Create a `.env` file in the repository root with the values your environment needs:

- `AZURE_OPENAI_API_KEY`
- `AZURE_OPENAI_ENDPOINT`
- `AZURE_OPENAI_API_VERSION`
- `AZURE_OPENAI_CHAT_DEPLOYMENT`
- `AZURE_OPENAI_EMBEDDING_DEPLOYMENT`
- `GITHUB_TOKEN` (optional, for GitHub research tools)
- `PDL_API_KEY` (optional, for the LinkedIn lookup in Research; a [People Data Labs](https://www.peopledatalabs.com) key. LinkedIn blocks direct access, so profiles are fetched from this licensed provider; without a key Research shows the resume's LinkedIn URL only)
- `SMTP_HOST`, `SMTP_PORT` (default 587), `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` (required to send interview emails; `SMTP_STARTTLS=false` disables STARTTLS, port 465 uses SSL)
- `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN`, `GOOGLE_CALENDAR_ID` (default `primary`) (optional, for Google Meet links and calendar invites; see below)

### Google Meet and calendar invites

For video interviews, Recruit-AI creates a Google Calendar event with a Google Meet link and invites the candidate. Google emails them the invitation, it appears on their Google Calendar, and the Meet link is also placed in your email.

1. In [Google Cloud Console](https://console.cloud.google.com), enable the **Google Calendar API**, configure the OAuth consent screen, and create an **OAuth client ID of type Desktop app**.
2. Put the client ID and secret in `.env` as `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`.
3. Run `uv run python -m recruit_ai.app.tools.google_auth`, sign in with the Google account that should host the interviews, and copy the printed `GOOGLE_REFRESH_TOKEN=...` line into `.env`.
4. Restart the API.

The event is created on the signed-in account's calendar, so that account is the organizer. Without these settings, interviews can still be emailed with a link you provide yourself.

## Setup

Install the base project dependencies with `uv`, then add the runtime packages used by the app if they are not already present in your environment.

```bash
uv sync
uv add python-dotenv uvicorn
```

1. Create a `.env` file and populate the Azure OpenAI values listed above.

2. Add resume documents to `data/resumes`.

3. Initialize the local SQLite database.

```bash
uv run python -m recruit_ai.app.db.init_db
```

4. Start the API with an ASGI server.

```bash
uv run uvicorn recruit_ai.app.main:app --reload
```

The app creates `data/recruit_ai.db` automatically when the database layer is initialized, and Chroma persistence is stored under `data/chroma`.

### Run the Frontend

Start the backend first. The frontend proxies `/search`, `/shortlist`, `/candidates`, and `/health` to `http://127.0.0.1:8000`.

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Other scripts:

- `npm run build` - Type-check and create a production build.
- `npm run preview` - Serve the production build locally.

## MCP Server

Recruit-AI ships an [MCP](https://modelcontextprotocol.io) server, so AI clients such as VS Code Copilot (agent mode) or Claude Desktop can search candidates, read profiles, manage role shortlists and email candidates. It uses the same database, resumes and `.env` as the API, and works from any working directory.

| Tool | What it does |
| --- | --- |
| `search_candidates` | Hybrid search and reranking over the resumes |
| `get_candidate_profile` | Structured profile (extracted on first use, then cached) |
| `get_resume_text` | Raw resume text |
| `list_roles`, `create_role` | Manage the roles being hired for |
| `get_role_shortlist`, `shortlist_candidates` | Per-role shortlists |
| `get_github_profile`, `get_leetcode_profile`, `get_linkedin_profile` | Public coding profiles and LinkedIn (via a data provider, needs `PDL_API_KEY`) |
| `send_email_to_candidate` | Emails a candidate about anything (interview, clarification, follow-up, rejection). Previews first, sends only with `confirm=true`. For video interviews it also creates a Google Meet link and a Google Calendar invite |

It also provides three prompts: `screen_candidates_for_role`, `schedule_interview` and `email_candidate`.

**VS Code:** [.vscode/mcp.json](.vscode/mcp.json) is already configured. Open the file and choose Start above the `recruit-ai` entry, then use the tools in agent mode.

**Other clients (stdio):** run the server as a subprocess.

```json
{
  "mcpServers": {
    "recruit-ai": {
      "command": "C:/path/to/recruit_ai/.venv/Scripts/python.exe",
      "args": ["-m", "recruit_ai.app.mcp_server"]
    }
  }
}
```

**HTTP:** `python -m recruit_ai.app.mcp_server --transport streamable-http --port 8765` serves `http://127.0.0.1:8765/mcp`. There is no authentication, so keep it on localhost.

Emails are real. `send_email_to_candidate` always returns a preview unless `confirm=true`, and always uses the address in the candidate's profile.

## API Endpoints

- `GET /` - Basic health response confirming the API is running.
- `GET /health` - Simple health check.
- `POST /search` - Search candidates from resumes.
- `POST /shortlist` - Add candidates to a role's shortlist (`role_id` required); `GET /shortlist?role_id=` lists it.
- `GET /roles`, `POST /roles` - List or create roles.
- `GET /candidates/{candidate_id}` - Fetch a candidate workspace.
- `POST /candidates/{candidate_id}/chat` - Chat with a candidate profile.
- `POST /candidates/{candidate_id}/research` - Run research against the candidate profile.

### Search Example

```bash
curl -X POST http://127.0.0.1:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query":"Python backend engineer with data experience", "top_k": 5}'
```

### Shortlist Example

```bash
curl -X POST http://127.0.0.1:8000/shortlist \
  -H "Content-Type: application/json" \
  -d '{"role_id":1,"candidates":[{"candidate_id":"cand-001","file_name":"alice_smith.pdf"}]}'
```

## Notes

- The repo currently uses local files for resume data and persistence, so make sure the `data/` directory is writable.
- If you add new resume documents, rerun your ingestion or search workflow so they are available to the retriever.
- The database schema is intentionally small and centered on shortlisted candidates and their profile data.

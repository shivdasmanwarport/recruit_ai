# Recruit-AI

Recruit-AI is a recruiter workspace for finding candidates in a resume collection, evaluating their profiles, organizing role-specific shortlists, researching public profiles, and preparing candidate emails. It includes a React web app, a FastAPI backend, and an MCP server for AI clients.

## Initial Demo Link : https://drive.google.com/file/d/1h54uN-Isae0hQ5MISfP0oOWYi986ZLpV/view?usp=sharing
## Features

- **Resume search:** Search in natural language. Hybrid semantic and keyword retrieval combines results with reciprocal-rank fusion, then reranks candidates by relevance. Search returns ranked resume excerpts and supports up to 20 results.
- **Resume formats:** Load PDF, DOCX, DOC, and TXT resumes from `src/recruit_ai/data/resumes`.
- **Roles and shortlists:** Create hiring roles and maintain a separate shortlist for each. Add one candidate or all search results, switch between roles, and open shortlisted profiles.
- **Candidate profiles:** Extract and cache structured candidate details, including contact information, skills, experience, projects, education, and certifications. The workspace also displays the original resume filename and profile links when available.
- **Candidate chat:** Ask questions grounded in the structured candidate profile. Chat history is saved per candidate.
- **Candidate research:** Ask questions that use public GitHub, LeetCode, and LinkedIn information when those integrations are available. Research history is saved separately from chat history.
- **Email drafting and delivery:** Draft interview, clarification, follow-up, rejection, or other emails with AI, or write them manually. Review and edit the recipient, subject, and body before sending through SMTP.
- **Interview scheduling:** Optionally create a Google Meet link and Google Calendar invitation as part of an interview email.
- **MCP tools and prompts:** Make candidate search, profile lookup, role management, public-profile research, and approval-gated email sending available to compatible AI clients.

## How It Fits Together

- `frontend/` - React 19 and Vite recruiter interface.
- `src/recruit_ai/app/main.py` - FastAPI application and health endpoints.
- `src/recruit_ai/app/api/routes/` - Search, role, shortlist, and candidate APIs.
- `src/recruit_ai/app/services/` - Search, candidate workspace, chat, research, email, and role workflows.
- `src/recruit_ai/app/agents/` - LangGraph supervisor and specialist agent components.
- `src/recruit_ai/app/rag/` - Resume extraction, chunking, embeddings, hybrid retrieval, and reranking.
- `src/recruit_ai/app/mcp_server.py` - MCP tools and prompts for AI clients.
- `src/recruit_ai/app/db/` - SQLAlchemy models and SQLite initialization.

Runtime data is stored locally. Resumes and Chroma persistence are under `src/recruit_ai/data/`; the SQLite application database is `data/recruit_ai.db` at the repository root. The database tables are initialized when the API starts.

## Requirements

- Python 3.14 or newer and [uv](https://docs.astral.sh/uv/).
- Node.js 20.19 or newer and npm for the web app.
- An Azure OpenAI-compatible endpoint with chat and embedding deployments.
- Resume files in `src/recruit_ai/data/resumes`.
- Optional credentials for GitHub, LinkedIn profile lookup, SMTP email, and Google Calendar/Meet.

## Configuration

Create a `.env` file in the repository root. The Azure OpenAI values are required by the LLM and embedding features:

```dotenv
AZURE_OPENAI_API_KEY=
AZURE_OPENAI_ENDPOINT=
AZURE_OPENAI_CHAT_DEPLOYMENT=
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=
```

Optional integrations:

```dotenv
# GitHub public-profile enrichment; improves API rate limits
GITHUB_TOKEN=

# LinkedIn lookup through People Data Labs
PDL_API_KEY=

# Outbound email; SMTP_FROM falls back to SMTP_USERNAME
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM=
# Set false to disable STARTTLS; port 465 uses SSL
SMTP_STARTTLS=true

# Google Calendar and Meet interview invites
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REFRESH_TOKEN=
GOOGLE_CALENDAR_ID=primary
```

LinkedIn blocks direct automated access, so profile enrichment uses a licensed [People Data Labs](https://www.peopledatalabs.com/) API key. Without `PDL_API_KEY`, the candidate's LinkedIn URL remains available, but profile lookup is unavailable. GitHub and LeetCode research use public profile data; `GITHUB_TOKEN` is optional and helps avoid unauthenticated API rate limits.

### Connect Google Calendar

1. In [Google Cloud Console](https://console.cloud.google.com), enable the Google Calendar API, configure the OAuth consent screen, and create an OAuth client ID for a Desktop app.
2. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env`.
3. Run `uv run python -m recruit_ai.app.tools.google_auth`, sign in with the account that will host interviews, and add the printed `GOOGLE_REFRESH_TOKEN` to `.env`.
4. Restart the API.

The connected account owns the event and is its organizer. When an interview email is sent with scheduling enabled, Recruit-AI creates the Meet event and Google sends the candidate a calendar invitation. Without Calendar configuration, send an email without the generated invite or provide a meeting link in the email body.

## Run Locally

1. Install the project dependencies and add the API server/runtime packages if they are not already available:

   ```bash
   uv sync
   uv add python-dotenv uvicorn
   ```

2. Create `.env` with the required Azure OpenAI settings and place supported resume files in `src/recruit_ai/data/resumes`.

3. Build the Chroma resume index. Run this from `src/recruit_ai` because the ingestion module reads `data/resumes` relative to its working directory:

   ```bash
   cd src/recruit_ai
   uv run --project ../.. python -m recruit_ai.app.rag.vectorstore
   cd ../..
   ```

   Run the ingestion command again when adding new resumes. Existing candidate IDs are skipped by the current ingestion routine.

4. Start the API from the repository root:

   ```bash
   uv run uvicorn recruit_ai.app.main:app --reload
   ```

5. In another terminal, start the frontend:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

Open http://localhost:5173. The Vite development server proxies API requests to `http://127.0.0.1:8000`. The API is also available at http://127.0.0.1:8000, with interactive documentation at http://127.0.0.1:8000/docs.

Frontend scripts:

- `npm run build` - Type-check and create the production build.
- `npm run preview` - Serve the production build locally.

## Web App Workflows

1. Create or select a role in the role switcher.
2. Search with a natural-language description of the candidate you're looking for, then open a result to inspect its profile.
3. Shortlist individual candidates or all unshortlisted search results for the active role.
4. In a candidate workspace, use **Chat** for profile questions, **Research** for public-profile comparisons, and **Email** to draft or compose a message.
5. Review and edit the email before sending. For interview invites, choose a date, duration, and time zone; Google Meet and Calendar are optional.

## REST API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | API status message |
| `GET` | `/health` | Health check |
| `POST` | `/search` | Search resumes with `query` and optional `top_k` |
| `GET` | `/roles` | List roles |
| `POST` | `/roles` | Create a role |
| `GET` | `/shortlist?role_id={id}` | List one role's shortlist |
| `POST` | `/shortlist` | Add candidates to a role's shortlist |
| `GET` | `/candidates/{candidate_id}` | Get a candidate workspace/profile |
| `GET` | `/candidates/{candidate_id}/history?channel=chat\|research` | Get saved chat or research history |
| `POST` | `/candidates/{candidate_id}/chat` | Ask a profile-grounded question |
| `POST` | `/candidates/{candidate_id}/research` | Ask a research question |
| `POST` | `/candidates/{candidate_id}/email/draft` | Generate an email draft |
| `POST` | `/candidates/{candidate_id}/email/send` | Send a reviewed email, optionally with an interview invite |

Example search:

```bash
curl -X POST http://127.0.0.1:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query":"Python backend engineer with data experience","top_k":5}'
```

## MCP Server

The [Model Context Protocol](https://modelcontextprotocol.io) server uses the same resumes, database, and environment configuration as the API. It supports stdio by default and streamable HTTP as an alternative.

Available tools:

| Tool | Purpose |
| --- | --- |
| `search_candidates` | Hybrid resume search and relevance reranking |
| `get_candidate_profile` | Extract or retrieve a cached structured profile |
| `get_resume_text` | Read a candidate's resume text |
| `list_roles`, `create_role` | List and create hiring roles |
| `get_role_shortlist`, `shortlist_candidates` | View or update a role-specific shortlist |
| `get_github_profile`, `get_leetcode_profile`, `get_linkedin_profile` | Retrieve public-profile research; LinkedIn requires `PDL_API_KEY` |
| `send_email_to_candidate` | Preview and, after explicit approval, send a candidate email; can create a Meet link and Calendar invite |

Prompts: `screen_candidates_for_role`, `schedule_interview`, and `email_candidate`.

Run the MCP server over stdio:

```bash
uv run recruit-ai-mcp
```

Run it over streamable HTTP:

```bash
uv run recruit-ai-mcp --transport streamable-http --host 127.0.0.1 --port 8765
```

The MCP endpoint is `http://127.0.0.1:8765/mcp`. The HTTP transport has no authentication; keep it bound to localhost unless you add an appropriate authenticated deployment layer.

**Email safety:** These actions contact real people. `send_email_to_candidate` returns a preview and sends nothing by default. Show the preview to the user and call it again with `confirm=true` only after the user explicitly approves. It uses the email address in the candidate profile unless the profile has no address.

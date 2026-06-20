# Mining Cadastre — Email Agent

A simple AI agent that reads a customer email, classifies it into one of the
office's categories, optionally searches reference documents (RAG), drafts a
reply, and then waits for a **human officer to approve before anything is
sent**. A React dashboard is the officer's review screen.

## Flow (the architecture)

```
Email  ->  Agent: classify -> (RAG search) -> draft  ->  stored (pending review)
                                                              |
                                              Officer reviews in dashboard
                                                              |
                                                  Approve  ->  send
```

The agent stops after drafting. Sending only happens after a human approves —
that is the safety gate, important for a government office.

## Files

**backend/**
- `config.py` — settings from `.env` + logging
- `categories.py` — the 11 categories (single source of truth)
- `llm.py` — one helper to call the model (OpenAI or Groq)
- `rag.py` — **you fill this in** with your document search
- `store.py` — MongoDB (records) + optional S3 (attachments)
- `agent.py` — the LangGraph workflow (classify → rag → draft)
- `main.py` — FastAPI endpoints the dashboard calls

**frontend/** — React (Vite) dashboard: category sidebar, email list, review panel.

## Run it

**1. Backend**
```bash
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # then fill in your LLM key + Mongo URI
uvicorn main:app --reload   # runs on http://localhost:8000
```
You need MongoDB running (local or MongoDB Atlas) and one LLM key.

**2. Frontend**
```bash
cd frontend
npm install
npm run dev                 # runs on http://localhost:5173
```

Open the dashboard, click **+ Test an email**, paste a sample message, and
watch it get categorized and drafted. Then review and approve it.

## Adding your RAG documents

Open `backend/rag.py` and replace the body of `search()` with your real
retrieval (load your files into a vector store, return the top matching
chunks). Nothing else needs to change — the agent already calls `search()`
for the categories where documents help.

## Plugging in real Gmail

This build receives emails through `POST /emails/process`. To go live, write a
small Gmail poller (or a Gmail push notification handler) that calls that same
endpoint for each new email. The send step lives in `main.py` under
`/emails/{id}/approve` — add your Gmail send call there.

## Note on secrets
`.env`, `credentials.json`, and `token.json` are git-ignored. Never commit
real keys or the office email credentials.

Here's the full startup sequence.Here's the full startup sequence. The order matters — index first, then the three running pieces.
Step 0 — one-time setup (only the first time):
powershellcd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        

then open .env and fill in your LLM key + Mongo URI
Step 1 — build the document index (run once, re-run only when docs change):
powershellpython create_index.py
Wait for "Indexed N chunks." This creates chroma_db/ so rag.py has something to search.
Step 2 — start the running pieces. These are long-running, so each needs its own terminal (they don't stop):
Terminal 1 — the backend (the agent + API):
powershellcd backend
venv\Scripts\activate
uvicorn main:app --reload
Terminal 2 — the frontend (the dashboard):
powershellcd frontend
npm install        # first time only
npm run dev

Terminal 3 — the Gmail poller (only if you want live email intake):
powershellcd backend
venv\Scripts\activate
python gmail_poller.py
You also need MongoDB running (local service or a MongoDB Atlas URI in .env).
Then open http://localhost:5173 — that's your dashboard.
The easy alternative — Docker does it all in one command:
powershelldocker compose up --build

This starts Mongo + backend + frontend together (open http://localhost:8080). You'd still run create_index.py and the poller separately, and backend/.env must exist first.
Quick mental model: index once → then backend + frontend (+ poller) each in its own terminal → open the dashboard. Without Docker that's 3 terminals; with Docker it's one command for the core three.
If you want to test without setting up Gmail at all, skip Terminal 3 and just use the "+ Test an email" button in the dashboard.
Which route are you taking — the 3-terminal way or Docker? I can give you a single copy-paste block for whichever you pick.
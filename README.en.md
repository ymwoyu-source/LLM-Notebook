# LLM Notebook · A Self-Hosted AI Blog that Treats Jupyter as a Service

> Read this in other languages: [中文](README.md) · [English](README.en.md)

A **self-hosted** personal blog system. What sets it apart is the combination of three capabilities:

1. **AI Writing Assistant** — Start from an *Idea* and stream out a structured Markdown blog post (title / summary / tags / body / code). Then polish, expand, condense, continue, or translate it, and publish in one click.
2. **In-browser Jupyter execution** — Posts can embed Notebook blocks. Readers and the author can **run Python code live** in the browser and see rich outputs (text / HTML / images / SVG / error tracebacks), powered by an in-process IPython kernel pool managed directly by the backend.
3. **A complete blog experience** — Home, post detail (TOC / reading progress / prev-next), archive, tags, search, light/dark themes, responsive layout, plus a full admin console (dashboard / posts / Idea Studio / Notebook workbench / settings / import-export).

> Single-blogger + anonymous-reader model — this is **not** a multi-tenant SaaS. When no LLM key is configured, it automatically falls back to **Mock mode**, so the system is demo-able and testable out of the box.

---

## Tech Stack

| Layer | Choice |
| --- | --- |
| Backend | Python 3.12 · FastAPI · SQLAlchemy 2.0 · Pydantic v2 · JWT (PyJWT) · bcrypt |
| LLM | OpenAI-compatible protocol via `httpx` streaming; built-in Mock fallback |
| Kernel | `jupyter_client` (AsyncKernelManager) + `nbformat` + `ipykernel`, in-process kernel pool |
| Streaming | SSE (`StreamingResponse`), 15s heartbeat |
| Frontend | React 18 · TypeScript · Vite · TailwindCSS · react-router · zustand · react-markdown · CodeMirror |
| Database | SQLite (default; switch to PostgreSQL via `DATABASE_URL`) |
| Testing | pytest (incl. real-kernel slow cases) + in-process HTTP smoke test + Playwright E2E |

---

## Quick Start

### Requirements
- Python 3.12+
- Node.js 18+ (with npm)

### Option 1 — Development mode (separate frontend/backend with hot reload)

```powershell
# 1) Install backend dependencies
cd server
python -m pip install -r requirements.txt

# 2) Start backend (8000) + frontend Vite (5173) in one shot
cd ..
pwsh -File scripts/dev.ps1
```

- Frontend: <http://localhost:5173> (Vite proxies `/api` → 8000)
- Backend: <http://localhost:8000> (Swagger docs at `/docs`)
- Default admin: **admin / admin12345**

### Option 2 — Production mode (single port 8000 serves frontend + backend)

```powershell
pwsh -File scripts/start.ps1
```

The script first builds the frontend into `server/static`, then the backend serves everything from a single port. Open <http://localhost:8000>.

### Option 3 — Docker

```bash
# Build and run (Mock mode by default)
docker compose up --build
# Open http://localhost:8000 ; data is persisted to ./data in the current directory
```

To plug in a real model, create a `.env` at the project root (or inject environment variables):

```bash
LLM_PROVIDER=openai
LLM_API_KEY=sk-xxxx
LLM_MODEL=gpt-4o-mini
SECRET_KEY=<a-long-random-string>
ADMIN_PASSWORD=<your-admin-password>
```

---

## Configuration

Every backend setting can be overridden via environment variables or `server/.env`. See [`server/.env.example`](server/.env.example). Key options:

- `LLM_PROVIDER=mock|openai`: Mock mode needs no key — the system generates from local templates, guaranteeing it is demo-able and testable.
- `ALLOW_GUEST_EXEC`: when `true`, front-end visitors can click to run embedded code; default `false` (read-only display of saved outputs).
- `KERNEL_*`: kernel name, max concurrency, exec/idle timeouts, safe mode.
- `SECRET_KEY` / `ADMIN_PASSWORD`: **must be changed in production**.
- `DATABASE_URL`: SQLite by default, switchable to PostgreSQL.

> Secrets are stored server-side only; the settings API masks `api_key` on the way out (`sk-****abcd`). HTML in Notebook output is rendered inside an iframe with `sandbox="allow-scripts"` (and **no** `allow-same-origin`).

---

## Testing

```powershell
# Backend pytest (incl. real-kernel slow cases) + HTTP smoke test
pwsh -File scripts/test.ps1
# Skip the slow kernel cases
pwsh -File scripts/test.ps1 -SkipSlow
```

- **pytest**: run `python -m pytest` under `server/`; covers auth / posts / notebooks / ideas / export / kernel.
- **HTTP smoke test**: `scripts/smoke_test.py` drives the full ASGI app (with table creation, seeding, and the kernel pool) through FastAPI's `TestClient`, asserting 35 checks (health, auth, post CRUD, AI generate → save, kernel execution, settings masking, static SPA fallback, and more).
- **Playwright E2E**: `cd web && npx playwright test` (requires a desktop environment that can run Chromium).

> Note: in restricted sandboxes (no usable Chromium renderer), browser E2E fails with `Target crashed`; in that case the **HTTP smoke test** is the reliable end-to-end substitute, and it passes fully in such environments.

---

## Project Structure

```
llm-notebook/
├── docs/                     # Requirements / technical design / test report
├── server/                   # FastAPI backend
│   ├── app/
│   │   ├── api/routers/      # auth / posts / notebooks / ideas / settings / health / import_export
│   │   ├── core/             # config / security / errors / logging
│   │   ├── db/               # models / session / seed
│   │   ├── schemas/          # Pydantic models
│   │   ├── services/         # llm_service / kernel_manager / notebook_service / export_service
│   │   └── main.py           # entrypoint (lifespan: create tables / seed / kernel pool)
│   ├── static/               # frontend build output (served by the backend in production)
│   ├── data/                 # SQLite data file
│   └── requirements.txt
├── web/                      # React frontend
│   ├── src/
│   │   ├── api/              # client (incl. SSE) / posts / notebooks / ideas / settings / types
│   │   ├── components/       # ui / layout / markdown / blog / notebook
│   │   ├── pages/            # public (reader-facing) / admin (console)
│   │   ├── store/            # authStore / themeStore / toastStore
│   │   └── hooks/ lib/
│   └── e2e/                  # Playwright specs
├── scripts/                  # dev / build / start / test / smoke_test
├── Dockerfile
└── docker-compose.yml
```

---

## Core Design Notes

- **Unified response envelope** `{code, message, data}`; admin write endpoints share the `/api/admin/*` prefix + `require_admin` dependency; public read endpoints are unprefixed.
- **Notebooks are stored as a single full nbformat JSON column** (`notebooks.content`) — no per-cell relational table; posts reference them via an inline placeholder block `:::notebook{id=N}`.
- **In-process kernel pool**: kernels are started lazily per notebook, reclaimed when idle, and support restart/interrupt — no Jupyter Server / Kernel Gateway dependency.
- **SSE streaming**: both generation and execution output are pushed over SSE, with a heartbeat to defeat proxy buffering.

For more details, see [`docs/01-requirements.md`](docs/01-requirements.md) and [`docs/02-technical-design.md`](docs/02-technical-design.md).

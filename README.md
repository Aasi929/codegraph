# CODEGRAPH

Local-first Python code intelligence: repository scanning, AST parsing, dependency graphs, architecture metrics, and change-impact analysis.

## Requirements
- Python 3.11+
- Node.js 20+
- npm

## Quick start (macOS)

### 1. Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (new terminal)
```bash
cd frontend
npm install
npm run dev
```
Open http://127.0.0.1:5173. API docs: http://127.0.0.1:8000/docs.

### 3. Analyse the included demo
In the dashboard, use:
`../sample_repositories/demo_project`
This is resolved relative to the backend working directory only if it is inside the configured scan root. For the easiest setup, set `CODEGRAPH_SCAN_ROOT` to the absolute path of the extracted `CODEGRAPH` folder in `backend/.env`, for example:
`CODEGRAPH_SCAN_ROOT=/Users/yourname/path/to/CODEGRAPH`

Then enter:
`sample_repositories/demo_project`

## Security model
CODEGRAPH does not execute analysed source code. The API only scans paths under `CODEGRAPH_SCAN_ROOT`. Do not expose this development server to an untrusted network. The starter deliberately limits analysis to Python source files and skips common generated/vendor directories.

Public GitHub repositories can be analysed by entering a URL such as:

```text
https://github.com/pallets/flask
```

CODEGRAPH validates the URL, shallow-fetches the repository into a temporary server directory, analyses it, and removes the fetched clone when the request completes. Credentials and private SSH cloning are not supported.

## Current capabilities
- Public GitHub URLs (`https://github.com/owner/repo`, including a branch, commit, or directory) are cloned shallowly and analysed without executing the source
- Safe directory traversal constrained to an explicitly configured root
- Python AST extraction: modules, classes, functions, imports and function calls
- Basic internal import resolution
- Directed module dependency graph
- Fan-in/fan-out and strongly connected component cycle detection
- Direct and transitive change-impact lookup
- Interactive React dashboard with a dependency graph

## Known limitations
- Python only; dynamic imports and runtime-generated dependencies cannot be resolved statically.
- Function call resolution is conservative and may not resolve aliases, dynamic dispatch, or all method calls.
- Cyclomatic complexity and test coverage are not yet implemented.
- The impact result is structural exposure, not a probability of defects.
- The starter uses in-memory analysis results; persistent history and background jobs are future milestones.

## Development
Backend tests:
```bash
cd backend
source .venv/bin/activate
pytest
```

Frontend:
```bash
cd frontend
npm run build
```

## Deploy the frontend to Vercel

Import `Aasi929/codegraph` into Vercel and set:

```text
Framework Preset: Vite
Build Command: cd frontend && npm install && npm run build
Output Directory: frontend/dist
VITE_API_URL=https://YOUR-CODEGRAPH-API-URL/api/v1
```

The repository includes `vercel.json` for SPA routing. The FastAPI backend must remain separately deployed with Git installed and access to temporary disk storage.

## License
MIT

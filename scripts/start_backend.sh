#!/bin/bash
set -e
cd "$(dirname "$0")/../backend"
if [ ! -d .venv ]; then python3 -m venv .venv; fi
source .venv/bin/activate
pip install -r requirements.txt
export CODEGRAPH_SCAN_ROOT="$(cd .. && pwd)"
uvicorn app.main:app --reload --port 8000

#!/bin/sh
set -eu
cd "$(dirname "$0")"
printf '%s\n' 'Cloud Telemetry Lab: http://127.0.0.1:5001' 'If port 5001 is in use, stop the previous project server with Ctrl+C first.'
exec .venv/bin/python -m uvicorn service:app --app-dir src --host 127.0.0.1 --port 5001 --reload --reload-dir src

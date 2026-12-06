#!/bin/sh
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  printf '%s\n' 'The project virtual environment is missing. Follow HOW_TO_RUN.md to install it.'
  read -r reply
  exit 1
fi
.venv/bin/python src/start_demo.py
status=$?
if [ "$status" -ne 0 ]; then
  printf '%s\n' 'Press Enter to close this window.'
  read -r reply
fi
exit "$status"

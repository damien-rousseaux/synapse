#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"
if [ ! -x .knowledge-venv/bin/python ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv .knowledge-venv --python python3
  else
    python3 -m venv .knowledge-venv || {
      printf 'Installez uv ou le paquet python3-venv puis relancez.\\n' >&2
      exit 1
    }
  fi
fi
if command -v uv >/dev/null 2>&1; then
  uv pip install --python .knowledge-venv/bin/python -q -e '.[dev]'
else
  .knowledge-venv/bin/python -m pip install --disable-pip-version-check -q -e '.[dev]'
fi
exec .knowledge-venv/bin/knowledge start --source .. --ingest

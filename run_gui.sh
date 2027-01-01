#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

PY_CMD=""
FAST_READY=0
for candidate in python3.12 python3.13 python3.11 python3.14 python3.10 python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    if "$candidate" -c "import importlib.util as u; raise SystemExit(0 if (u.find_spec('requests') and u.find_spec('PIL') and u.find_spec('UnityPy') and u.find_spec('cryptography')) else 1)" >/dev/null 2>&1; then
      PY_CMD="$candidate"
      FAST_READY=1
      break
    fi
  fi
done

if [ -z "$PY_CMD" ]; then
  for candidate in python3.12 python3.13 python3.11 python3.14 python3.10 python3 python; do
    if command -v "$candidate" >/dev/null 2>&1; then
      PY_CMD="$candidate"
      break
    fi
  done
fi

if [ -z "$PY_CMD" ]; then
  echo "[ERROR] Python 3 was not found. Please install Python 3.12 or 3.13 first."
  exit 1
fi

if [ "$FAST_READY" -eq 0 ]; then
  echo "[INFO] Using $PY_CMD ($("$PY_CMD" -V 2>&1))"

  if ! "$PY_CMD" -c "import importlib.util as u; raise SystemExit(0 if (u.find_spec('requests') and u.find_spec('PIL')) else 1)" >/dev/null 2>&1; then
    echo "[INFO] Installing core packages (requests, Pillow)..."
    "$PY_CMD" -m pip install "requests>=2.31.0" "Pillow>=10.0.0"
  fi

  if ! "$PY_CMD" -c "import importlib.util as u; raise SystemExit(0 if u.find_spec('cryptography') else 1)" >/dev/null 2>&1; then
    echo "[INFO] Installing cryptography for official 0003.cdb files..."
    if ! "$PY_CMD" -m pip install "cryptography>=42.0.0" || ! "$PY_CMD" -c "import cryptography"; then
      echo "[WARNING] Official 0003.cdb decryption requires cryptography>=42.0.0. Continuing without it." >&2
    fi
  fi

  if ! "$PY_CMD" -c "import importlib.util as u; raise SystemExit(0 if u.find_spec('UnityPy') else 1)" >/dev/null 2>&1; then
    echo "[INFO] Installing UnityPy..."
    if ! "$PY_CMD" -m pip install "UnityPy==1.25.4"; then
      echo "[WARNING] UnityPy installation failed (Python 3.12/3.13 is recommended). Launching Kyouka Asset Explorer in Raw Download mode..."
    fi
  fi
fi

if [ "$#" -eq 0 ]; then
  exec "$PY_CMD" kyouka_asset_explorer.py --gui
fi
exec "$PY_CMD" kyouka_asset_explorer.py "$@"

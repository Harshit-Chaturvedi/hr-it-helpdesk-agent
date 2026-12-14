#!/bin/bash
set -euo pipefail

# Seed bundled demo policies into the persistent policies volume without overwriting uploads
python - <<'PY'
import shutil
from pathlib import Path

src_root = Path("/app/bundled_policies")
dst_root = Path("/app/data/policies")
dst_root.mkdir(parents=True, exist_ok=True)
if src_root.is_dir():
    for src_file in src_root.rglob("*"):
        if src_file.is_file():
            rel = src_file.relative_to(src_root)
            dst_file = dst_root / rel
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            if not dst_file.exists():
                shutil.copy2(src_file, dst_file)
PY

# Index all company policies into ChromaDB on startup
python -m src.helpdesk.rag.ingest

exec uvicorn src.helpdesk.api.app:create_app --factory --host 0.0.0.0 --port 8000

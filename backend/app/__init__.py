"""EmotiTrack FastAPI backend.

The AI packages (``emotion``, ``triggers``, ``analytics``, ``rag``, ``ai``) live
at the project root so they can be reused outside the API (evaluation, scripts).
Adding the root to ``sys.path`` lets ``uvicorn app.main:app`` run from ``backend/``.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

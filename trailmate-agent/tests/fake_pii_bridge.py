"""Re-export Phase 1's synthetic test values, so personal data lives in exactly one file."""

import importlib.util
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "trailmate-workflow/tests/fake_pii.py"
_spec = importlib.util.spec_from_file_location("phase1_fake_pii", _path)
assert _spec is not None and _spec.loader is not None
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
FAKE_EMAIL: str = _module.FAKE_EMAIL

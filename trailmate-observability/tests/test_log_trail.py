"""log_trail.py: one id's lines from several files, in time order, ignoring non-JSON."""

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/log_trail.py"
spec = importlib.util.spec_from_file_location("log_trail", SCRIPT)
assert spec and spec.loader
log_trail = importlib.util.module_from_spec(spec)
spec.loader.exec_module(log_trail)


def write(path: Path, *records: dict[str, object]) -> Path:
    lines = ["INFO:     Started server process", *(json.dumps(r) for r in records)]
    path.write_text("\n".join(lines))
    return path


def test_merges_files_by_time_and_keeps_only_the_id(tmp_path: Path) -> None:
    agent = write(
        tmp_path / "agent.log",
        {
            "timestamp": "2026-01-01T00:00:03Z",
            "service": "agent",
            "event": "chat",
            "request_id": "r1",
        },
        {"timestamp": "2026-01-01T00:00:01Z", "service": "agent", "event": "x", "request_id": "r2"},
    )
    search = write(
        tmp_path / "search.log",
        {
            "timestamp": "2026-01-01T00:00:02Z",
            "service": "search",
            "event": "search",
            "request_id": "r1",
        },
    )
    records = log_trail.trail("r1", [agent, search])
    assert [r["event"] for r in records] == ["search", "chat"]
    assert "search" in log_trail.render(records[0])

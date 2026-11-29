"""Print one request's log trail across services, in time order.

    uv run python scripts/log_trail.py <request_id> ../logs/*.log

Each service writes JSON lines (see trailmate_observability.logs). Point this at their log
files; it keeps the lines whose request_id matches, sorts them by timestamp, and prints
time, service, event and the remaining fields. Works the same on macOS and Windows.
"""

import json
import sys
from pathlib import Path
from typing import Any

SKIP = {"timestamp", "service", "event", "request_id", "level", "logger"}


def trail(request_id: str, paths: list[Path]) -> list[dict[str, Any]]:
    records = []
    for path in paths:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.startswith("{"):
                continue  # startup banners, tracebacks: not JSON lines
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("request_id") == request_id:
                records.append(record)
    return sorted(records, key=lambda r: str(r.get("timestamp", "")))


def render(record: dict[str, Any]) -> str:
    extra = " ".join(f"{k}={v}" for k, v in record.items() if k not in SKIP)
    when = str(record.get("timestamp", ""))[11:23]
    return f"{when}  {record.get('service', '?'):<19} {record.get('event', '')}  {extra}"


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    request_id, paths = sys.argv[1], [Path(p) for p in sys.argv[2:]]
    records = trail(request_id, paths)
    for record in records:
        print(render(record))
    print(f"\n{len(records)} lines for request {request_id}")


if __name__ == "__main__":
    main()

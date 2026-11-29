"""The Langfuse secret generator: complete, well-formed, never overwrites."""

import importlib.util
import re
import shutil
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "infra/langfuse/make_env.py"


def load(tmp_path: Path):  # type: ignore[no-untyped-def]
    copy = tmp_path / "make_env.py"
    shutil.copy(SCRIPT, copy)  # run a copy, so the real infra/langfuse is never touched
    spec = importlib.util.spec_from_file_location("make_env", copy)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def parse(path: Path) -> dict[str, str]:
    return dict(line.split("=", 1) for line in path.read_text().splitlines())


def test_writes_every_compose_variable_and_matching_app_keys(tmp_path: Path) -> None:
    load(tmp_path).main()
    env, app = parse(tmp_path / ".env"), parse(tmp_path / "app.env")
    compose = (SCRIPT.parent / "docker-compose.yml").read_text()
    needed = set(re.findall(r"\$\{([A-Z_]+):\?", compose))
    assert needed <= env.keys()
    assert re.fullmatch(r"[0-9a-f]{64}", env["ENCRYPTION_KEY"])
    assert app["LANGFUSE_PUBLIC_KEY"] == env["LANGFUSE_PUBLIC_KEY"]
    assert app["LANGFUSE_SECRET_KEY"] == env["LANGFUSE_SECRET_KEY"]
    assert app["LANGFUSE_BASE_URL"] == "http://localhost:3000"


def test_never_overwrites(tmp_path: Path) -> None:
    module = load(tmp_path)
    module.main()
    before = (tmp_path / ".env").read_text()
    with pytest.raises(SystemExit):
        module.main()
    assert (tmp_path / ".env").read_text() == before

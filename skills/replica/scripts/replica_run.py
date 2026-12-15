#!/usr/bin/env python3
"""Self-locating Replica runner for Agent Skills (stdlib-only, zero PYTHONPATH needed)."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _bootstrap_replica_src() -> None:
    bundled = Path(__file__).resolve().parent / 'src'
    if (bundled / 'replica' / 'cli.py').is_file():
        sys.path.insert(0, str(bundled))
        return

    try:
        import replica.cli  # noqa: F401
        return
    except ImportError:
        pass

    env_src = os.environ.get("REPLICA_SRC", "").strip()
    candidates: list[Path] = []
    if env_src:
        candidates.append(Path(env_src).expanduser())

    here = Path(__file__).resolve()
    # In repo checkout: <root>/skills/replica/scripts/replica_run.py -> <root>/src
    for ancestor in here.parents:
        src_candidate = ancestor / "src"
        if (src_candidate / "replica" / "cli.py").is_file():
            candidates.append(src_candidate)
            break

    candidates.extend(
        [
            Path.home() / "Projects" / "replica" / "src",
            Path.home() / "replica" / "src",
        ]
    )

    for cand in candidates:
        if (cand / "replica" / "cli.py").is_file():
            sys.path.insert(0, str(cand))
            return

    sys.stderr.write(
        "Replica package not found. Install once with:\n"
        "  pip install --no-deps git+https://github.com/iridyne/replica.git\n"
    )
    raise SystemExit(2)


def main() -> int:
    _bootstrap_replica_src()
    from replica.cli import main as replica_main

    return replica_main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())

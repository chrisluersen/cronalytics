"""Cronalytics — plugin configuration.

Static settings and path resolution. No user-editable config file yet (v0.2);
all values are hardcoded defaults.
"""

from __future__ import annotations

import logging
from pathlib import Path

try:
    from hermes_constants import get_hermes_home
    _HERMES_HOME = Path(get_hermes_home())
except Exception:
    import os
    hermes_home = os.environ.get("HERMES_HOME", "")
    if hermes_home:
        _HERMES_HOME = Path(hermes_home)
    else:
        _HERMES_HOME = Path.home() / ".hermes"

# ---------------------------------------------------------------------------
# Polling / retry schedule
# ---------------------------------------------------------------------------

RETRY_DELAYS: list[float] = [3.0, 8.0, 15.0]  # seconds before each attempt
JITTER_MAX: float = 2.0                            # random(0, JITTER_MAX) added
MAX_RETRIES: int = len(RETRY_DELAYS)             # 3 attempts total

# ---------------------------------------------------------------------------
# Path resolution
# ---------------------------------------------------------------------------

HERMES_HOME: Path = _HERMES_HOME

# Operational session store (Hermes core) — the source of truth for cost data.
STATE_DB: Path = HERMES_HOME / "state.db"

# The plugin's own source directory (read-only inputs).
PLUGIN_DIR: Path = HERMES_HOME / "plugins" / "cronalytics"

# Plugin-owned runtime state lives OUTSIDE the source directory.
#
# Hermes' package manager treats this plugin directory as a uv workspace member and
# folds the bytes of every non-ignored file under it into the venv dependency stamp
# (pm.workspace.members_stamp). facts.db / watermark.json / pending.jsonl are written
# on every ingested session, so keeping them in the member tree made that stamp change
# on every write: `pm.venv_is_current()` never converged and each Hermes launch (gateway
# boot, cron run, CLI) rebuilt the whole dependency environment. Use the host's
# per-plugin data directory instead — same convention as bundled plugins.
DATA_DIR: Path = HERMES_HOME / "plugin-data" / "cronalytics"

# Plugin-owned fact DB  —  stores derived cron run data.
FACT_DB: Path = DATA_DIR / "facts.db"

# Watermark file for reconciliation scanner (Phase 2).
WATERMARK_FILE: Path = DATA_DIR / "watermark.json"

# Pending queue backing file — survives gateway restarts.
PENDING_FILE: Path = DATA_DIR / "pending.jsonl"

_LEGACY_STATE_FILES: tuple[tuple[Path, Path], ...] = (
    (PLUGIN_DIR / "facts.db", FACT_DB),
    (PLUGIN_DIR / "facts.db-wal", Path(str(FACT_DB) + "-wal")),
    (PLUGIN_DIR / "facts.db-shm", Path(str(FACT_DB) + "-shm")),
    (PLUGIN_DIR / "watermark.json", WATERMARK_FILE),
    (PLUGIN_DIR / "pending.jsonl", PENDING_FILE),
)


def _migrate_legacy_state() -> None:
    """Move state written by older versions out of the source tree, once.

    Best-effort: a file still held open (a running gateway) is left alone — it is
    no longer written by this version, so it stops destabilising the venv stamp
    either way, and the next import retries the move.
    """
    moved_any = False
    for source, target in _LEGACY_STATE_FILES:
        try:
            if source.is_file() and not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                source.replace(target)
                moved_any = True
        except OSError:
            continue
    if moved_any:
        logging.getLogger("cronalytics").info(
            "cronalytics: migrated legacy runtime state from %s to %s", PLUGIN_DIR, DATA_DIR
        )


_migrate_legacy_state()

# Cron output directory — no_agent jobs write .md artifacts here.
OUTPUT_DIR: Path = HERMES_HOME / "cron" / "output"

"""LOB agent package. PROFILE is loaded from agent_profile.yaml at the repository root."""
from __future__ import annotations

from pathlib import Path

import yaml

PROFILE = yaml.safe_load((Path(__file__).resolve().parent.parent / "agent_profile.yaml").read_text())

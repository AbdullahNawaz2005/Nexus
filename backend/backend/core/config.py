"""Application configuration."""
from __future__ import annotations

import os
import shutil
from pathlib import Path


class Settings:
    API_V1_PREFIX: str = "/api/v1"
    PROJECT_NAME: str = "TRAFFIC.AI Backend"
    SUMO_BINARY: str = os.environ.get("SUMO_BINARY", "sumo")
    SUMO_STEP_LENGTH: float = 0.1
    DEFAULT_NETWORK_ID: str = "junction-v1"
    DEFAULT_PLAN_ID: str = "plan-v1"
    DEFAULT_RULE_SET_ID: str = "ruleset-v1"
    MAX_SIMULATION_DURATION_S: float = 600.0
    PAGE_SIZE_FRAMES: int = 100
    STORAGE_DIR: Path = Path(__file__).resolve().parent.parent.parent / "temp_simulations"
    SUMO_HOME: str = os.environ.get("SUMO_HOME", "")

    def find_sumo_tool(self, name: str) -> str:
        found = shutil.which(name)
        if found:
            return found
        homes = (os.environ.get("SUMO_HOME"), self.SUMO_HOME,
                 str(Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "SUMO"))
        for home in filter(None, homes):
            for binary in (name, f"{name}.exe"):
                candidate = Path(home) / "bin" / binary
                if candidate.is_file():
                    return str(candidate)
        raise FileNotFoundError(f"Cannot find {name}. Set SUMO_HOME or add its bin directory to PATH.")

    def sumo_available(self) -> bool:
        try:
            self.find_sumo_tool(self.SUMO_BINARY)
            self.find_sumo_tool("netconvert")
        except FileNotFoundError:
            return False
        return True


settings = Settings()

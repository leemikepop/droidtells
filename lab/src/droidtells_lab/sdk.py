from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Sdk:
    root: Path
    adb: Path
    emulator: Path
    avdmanager: Path

    @classmethod
    def locate(cls) -> "Sdk":
        root: Path | None = None
        for var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
            if os.environ.get(var):
                root = Path(os.environ[var])
                break
        if root is None:
            local = os.environ.get("LOCALAPPDATA")
            if not local:
                raise RuntimeError("Android SDK not found: set ANDROID_HOME")
            root = Path(local) / "Android" / "Sdk"
        win = sys.platform == "win32"
        return cls(
            root=root,
            adb=root / "platform-tools" / ("adb.exe" if win else "adb"),
            emulator=root / "emulator" / ("emulator.exe" if win else "emulator"),
            avdmanager=root / "cmdline-tools" / "latest" / "bin"
            / ("avdmanager.bat" if win else "avdmanager"),
        )

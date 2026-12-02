from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from .proc import Runner
from .sdk import Sdk

MAIN_ACTIVITY = "io.leemikepop.droidtells.MainActivity"
REPORT_PATH = "files/reports/latest.json"


class Device:
    def __init__(self, sdk: Sdk, runner: Runner, serial: str,
                 poll_interval: float = 1.0, sleep=time.sleep, clock=time.monotonic) -> None:
        self.sdk = sdk
        self.runner = runner
        self.serial = serial
        self._poll_interval = poll_interval
        self._sleep = sleep
        self._clock = clock

    def _adb(self, *args: str, timeout: float | None = 60) -> subprocess.CompletedProcess:
        res = self.runner([str(self.sdk.adb), "-s", self.serial, *args], timeout=timeout, check=False)
        if res.returncode != 0:
            raise RuntimeError(
                f"adb {' '.join(args)} failed ({res.returncode}): {(res.stderr or '').strip()}"
            )
        return res

    def install(self, apk: Path) -> None:
        self._adb("install", "-r", str(apk), timeout=300)

    def shell(self, *args: str) -> str:
        return (self._adb("shell", *args).stdout or "").strip()

    def getprop(self, name: str) -> str:
        return self.shell("getprop", name)

    def run_headless(self, app_id: str, timeout: float = 120) -> dict:
        # Never return a report left over from an earlier run.
        self._adb("shell", "run-as", app_id, "rm", "-f", REPORT_PATH)
        self._adb("shell", "am", "start", "-W", "-n", f"{app_id}/{MAIN_ACTIVITY}",
                  "--ez", "headless", "true")
        deadline = self._clock() + timeout
        while True:
            try:
                res = self.runner(
                    [str(self.sdk.adb), "-s", self.serial, "exec-out", "run-as", app_id,
                     "cat", REPORT_PATH],
                    timeout=30, check=False,
                )
            except subprocess.TimeoutExpired:
                res = None  # a hung adb read is "not ready yet"; the overall deadline still applies
            if res is not None and res.returncode == 0:
                try:
                    data = json.loads(res.stdout)
                    if isinstance(data, dict):
                        return data
                except (ValueError, TypeError):
                    pass
            if self._clock() >= deadline:
                raise TimeoutError(f"no valid report from {app_id} within {timeout}s")
            self._sleep(self._poll_interval)

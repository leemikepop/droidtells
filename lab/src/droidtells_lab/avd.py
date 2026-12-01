from __future__ import annotations

import subprocess
import tempfile
import time
from pathlib import Path

from .proc import Runner
from .sdk import Sdk

NAME_PREFIX = "droidtells-"


class PortBusyError(RuntimeError):
    pass


class BootTimeoutError(RuntimeError):
    pass


class ThrowawayAvd:
    """Creates, boots and always deletes one `droidtells-*` AVD (only one it created itself)."""

    ADB_POLL_TIMEOUT = 10.0

    def __init__(
        self,
        sdk: Sdk,
        runner: Runner,
        image_package: str,
        name: str,
        port: int = 5600,
        boot_timeout: float = 300,
        popen=subprocess.Popen,
        poll_interval: float = 2.0,
        sleep=time.sleep,
        clock=time.monotonic,
    ) -> None:
        if not name.startswith(NAME_PREFIX):
            raise ValueError(f"refusing AVD name {name!r}: must start with {NAME_PREFIX!r}")
        self.sdk = sdk
        self.runner = runner
        self.image_package = image_package
        self.name = name
        self.port = port
        self.boot_timeout = boot_timeout
        self._popen = popen
        self._poll_interval = poll_interval
        self._sleep = sleep
        self._clock = clock
        self._created = False
        self._proc = None
        self._log_file = None
        self.log_path: Path | None = None

    @property
    def serial(self) -> str:
        return f"emulator-{self.port}"

    def __enter__(self) -> "ThrowawayAvd":
        out = self.runner([str(self.sdk.adb), "devices"], check=False).stdout or ""
        if any(line.split("\t")[0].strip() == self.serial for line in out.splitlines()):
            raise PortBusyError(f"{self.serial} is already attached; pick another port")
        self.runner(
            [str(self.sdk.avdmanager), "create", "avd", "-n", self.name, "-k", self.image_package],
            input="no\n",
        )
        self._created = True
        try:
            log_dir = Path(tempfile.mkdtemp(prefix="droidtells-emu-"))
            self.log_path = log_dir / "emulator.log"
            self._log_file = open(self.log_path, "wb")
            self._proc = self._popen(
                [
                    str(self.sdk.emulator), "-avd", self.name, "-port", str(self.port),
                    "-no-window", "-no-audio", "-no-boot-anim", "-no-snapshot", "-wipe-data",
                ],
                stdout=self._log_file,
                stderr=subprocess.STDOUT,
            )
            self._wait_boot()
        except BaseException:
            self._cleanup()
            raise
        return self

    def _wait_boot(self) -> None:
        deadline = self._clock() + self.boot_timeout
        while True:
            try:
                res = self.runner(
                    [str(self.sdk.adb), "-s", self.serial, "shell", "getprop", "sys.boot_completed"],
                    timeout=self.ADB_POLL_TIMEOUT, check=False,
                )
            except subprocess.TimeoutExpired:
                res = None  # adb can hang while the device is still coming up: not ready yet
            if res is not None and (res.stdout or "").strip() == "1":
                return
            if self._clock() >= deadline:
                raise BootTimeoutError(
                    f"{self.serial} not booted within {self.boot_timeout}s (log: {self.log_path})"
                )
            self._sleep(self._poll_interval)

    def _cleanup(self) -> None:
        if self._proc is not None:
            try:
                self.runner([str(self.sdk.adb), "-s", self.serial, "emu", "kill"],
                            timeout=30, check=False)
            except Exception:
                pass
            try:
                self._proc.wait(timeout=30)
            except Exception:
                try:
                    self._proc.terminate()
                    self._proc.wait(timeout=10)
                except Exception:
                    try:
                        self._proc.kill()
                        self._proc.wait(timeout=10)
                    except Exception:
                        pass
            self._proc = None
        if self._log_file is not None:
            try:
                self._log_file.close()
            except Exception:
                pass
            self._log_file = None
        if self._created:
            self._created = False
            self.runner([str(self.sdk.avdmanager), "delete", "avd", "-n", self.name], check=False)

    def __exit__(self, exc_type, exc, tb) -> None:
        self._cleanup()

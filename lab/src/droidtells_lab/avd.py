from __future__ import annotations

import socket
import subprocess
import sys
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


def tcp_port_in_use(host: str, port: int) -> bool:
    """True if something accepts TCP connections on host:port."""
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def _warn(message: str) -> None:
    print(f"warning: {message}", file=sys.stderr)


class ThrowawayAvd:
    """Creates, boots and always deletes one `droidtells-*` AVD (only one it created itself)."""

    ADB_POLL_TIMEOUT = 10.0
    DETACH_TIMEOUT = 30.0  # after teardown, how long to wait for adb to stop listing the serial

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
        port_probe=tcp_port_in_use,
        windows: bool | None = None,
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
        self._port_probe = port_probe
        self._windows = sys.platform == "win32" if windows is None else windows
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
        # Another emulator (or anything else) may hold the console/adb ports without adb listing it.
        for port in (self.port, self.port + 1):
            if self._port_probe("127.0.0.1", port):
                raise PortBusyError(f"127.0.0.1:{port} is in use; pick another port")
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
            code = self._proc.poll()
            if code is not None:
                raise BootTimeoutError(
                    f"{self.serial}: emulator exited with code {code} before booting "
                    f"(see log: {self.log_path})"
                )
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
        """Stop the emulator, then always delete the AVD, even if stopping fails or is interrupted."""
        try:
            try:
                self._stop_emulator()
            finally:
                if self._log_file is not None:
                    try:
                        self._log_file.close()
                    except Exception:
                        pass
                    self._log_file = None
        finally:
            if self._created:
                self._created = False
                self._delete_avd()

    def _stop_emulator(self) -> None:
        if self._proc is None:
            return
        proc, self._proc = self._proc, None
        try:
            self.runner([str(self.sdk.adb), "-s", self.serial, "emu", "kill"], timeout=30, check=False)
        except Exception:
            pass
        if not self._exited(proc, 30):
            # On Windows terminate()/kill() reach only the emulator.exe launcher; its qemu child would
            # survive, so kill the whole tree first.
            if self._windows and getattr(proc, "pid", None) is not None:
                try:
                    self.runner(["taskkill", "/T", "/F", "/PID", str(proc.pid)], timeout=30, check=False)
                except Exception:
                    pass
            if not (self._windows and self._exited(proc, 10)):
                for stop in (proc.terminate, proc.kill):
                    try:
                        stop()
                    except Exception:
                        continue
                    if self._exited(proc, 10):
                        break
        self._wait_detached()

    @staticmethod
    def _exited(proc, timeout: float) -> bool:
        try:
            proc.wait(timeout=timeout)
            return True
        except Exception:
            return False

    def _wait_detached(self) -> None:
        """Wait (bounded) until `adb devices` no longer lists our serial; warn if it still does."""
        deadline = self._clock() + self.DETACH_TIMEOUT
        while True:
            try:
                out = self.runner([str(self.sdk.adb), "devices"], timeout=self.ADB_POLL_TIMEOUT,
                                  check=False).stdout or ""
                listed = any(line.split("	")[0].strip() == self.serial for line in out.splitlines())
            except Exception:
                listed = True  # unknown: keep waiting until the deadline
            if not listed:
                return
            if self._clock() >= deadline:
                _warn(f"{self.serial} is still listed by adb {self.DETACH_TIMEOUT:.0f}s after teardown; "
                      "an emulator process may still be running")
                return
            self._sleep(self._poll_interval)

    def _delete_avd(self) -> None:
        cmd = [str(self.sdk.avdmanager), "delete", "avd", "-n", self.name]
        try:
            res = self.runner(cmd, check=False)
        except Exception as e:
            _warn(f"could not delete AVD {self.name} ({type(e).__name__}: {e}); delete it by hand")
            return
        if res.returncode != 0:
            _warn(f"deleting AVD {self.name} failed ({res.returncode}): "
                  f"{(res.stderr or '').strip()}; delete it by hand")

    def __exit__(self, exc_type, exc, tb) -> None:
        self._cleanup()

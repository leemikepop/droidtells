from __future__ import annotations

import subprocess
from typing import Protocol


class Runner(Protocol):
    def __call__(
        self,
        args: list[str],
        *,
        timeout: float | None = None,
        check: bool = True,
        input: str | None = None,
    ) -> subprocess.CompletedProcess: ...


def real_runner(
    args: list[str],
    *,
    timeout: float | None = None,
    check: bool = True,
    input: str | None = None,
) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=check,
        input=input,
    )

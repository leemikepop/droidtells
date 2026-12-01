import json
import subprocess
from pathlib import Path

import pytest

from droidtells_lab.avd import BootTimeoutError, PortBusyError, ThrowawayAvd
from droidtells_lab.device import Device
from droidtells_lab.sdk import Sdk

PKG = "system-images;android-36;google_apis_playstore;x86_64"
APP = "io.leemikepop.droidtells"


class FakeRunner:
    """Records calls; returns the scripted stdout of the first key found in the joined args."""

    def __init__(self, scripted, returncodes=None):
        self.scripted = scripted
        self.returncodes = returncodes or {}
        self.calls = []  # (args, kwargs)

    def __call__(self, args, *, timeout=None, check=True, input=None):
        self.calls.append((list(args), {"timeout": timeout, "check": check, "input": input}))
        joined = " ".join(str(a) for a in args)
        out, rc = "", 0
        for key, val in self.scripted.items():
            if key in joined:
                out = val
                break
        for key, val in self.returncodes.items():
            if key in joined:
                rc = val
                break
        return subprocess.CompletedProcess(args, rc, stdout=out, stderr="boom" if rc else "")

    def called_with(self, *words):
        return any(all(w in args for w in words) for args, _ in self.calls)

    def joined(self):
        return [" ".join(str(a) for a in args) for args, _ in self.calls]


class FakePopen:
    instances = []
    pid = 4242
    exit_code = None  # what poll() reports while the emulator should be booting

    def __init__(self, args, **kwargs):
        self.args = args
        self.kwargs = kwargs
        self.waited = False
        self.terminated = False
        FakePopen.instances.append(self)

    def poll(self):
        return self.exit_code

    def wait(self, timeout=None):
        self.waited = True
        return 0

    def terminate(self):
        self.terminated = True


# No test may probe the host's real ports: every ThrowawayAvd gets this probe ("nothing listening").
FREE = {"port_probe": lambda host, port: False}


@pytest.fixture
def sdk(tmp_path):
    return Sdk(root=tmp_path, adb=tmp_path / "adb", emulator=tmp_path / "emulator",
               avdmanager=tmp_path / "avdmanager")


def tiny(runner, sdk, name, **kw):
    kw = {**FREE, **kw}
    return ThrowawayAvd(sdk, runner, PKG, name, popen=kw.pop("popen", FakePopen), poll_interval=0.0,
                        sleep=lambda s: None, **kw)


def test_refuses_busy_port(sdk):
    runner = FakeRunner({"devices": "List of devices attached\nemulator-5600\tdevice\n"})
    with pytest.raises(PortBusyError):
        with tiny(runner, sdk, "droidtells-t1"):
            pass
    assert not runner.called_with("create")
    assert not runner.called_with("delete")


def test_cleans_up_on_boot_timeout(sdk):
    runner = FakeRunner({"devices": "List of devices attached\n", "getprop sys.boot_completed": ""})
    with pytest.raises(BootTimeoutError):
        with tiny(runner, sdk, "droidtells-t2", boot_timeout=0.01):
            pass
    assert runner.called_with("emu", "kill") and runner.called_with("delete", "avd", "-n", "droidtells-t2")


def test_cleans_up_on_exception_inside_block(sdk):
    runner = FakeRunner({"devices": "List of devices attached\n", "getprop sys.boot_completed": "1\n"})
    with pytest.raises(RuntimeError, match="inside"):
        with tiny(runner, sdk, "droidtells-t3"):
            raise RuntimeError("inside")
    assert runner.called_with("emu", "kill") and runner.called_with("delete", "avd", "-n", "droidtells-t3")
    assert FakePopen.instances[-1].waited


def test_refuses_non_droidtells_name(sdk):
    with pytest.raises(ValueError):
        ThrowawayAvd(sdk, FakeRunner({}), PKG, "API36.0-GAPPS")


def test_create_uses_input_no_and_emulator_flags_and_log_file(sdk):
    runner = FakeRunner({"devices": "List of devices attached\n", "getprop sys.boot_completed": "1\n"})
    with tiny(runner, sdk, "droidtells-t4") as avd:
        assert avd.serial == "emulator-5600"
        assert avd.log_path is not None and avd.log_path.parent.exists()
    create = next(kw for args, kw in runner.calls if "create" in args)
    assert create["input"] == "no\n"
    emu_args = FakePopen.instances[-1].args
    for flag in ("-no-window", "-no-audio", "-no-boot-anim", "-no-snapshot", "-wipe-data"):
        assert flag in emu_args
    assert emu_args[emu_args.index("-avd") + 1] == "droidtells-t4"
    assert FakePopen.instances[-1].kwargs["stdout"] is not subprocess.PIPE


def test_does_not_delete_avd_when_create_fails(sdk):
    runner = FakeRunner({"devices": "List of devices attached\n"})

    def failing(args, **kw):
        if "create" in args:
            raise subprocess.CalledProcessError(1, args)
        return runner(args, **kw)

    with pytest.raises(subprocess.CalledProcessError):
        with ThrowawayAvd(sdk, failing, PKG, "droidtells-t5", popen=FakePopen, **FREE):
            pass
    assert not runner.called_with("delete")


def test_all_adb_calls_carry_serial(sdk, tmp_path):
    runner = FakeRunner({"devices": "List of devices attached\n",
                         "getprop sys.boot_completed": "1\n",
                         "cat files/reports": json.dumps({"ok": 1})})
    with tiny(runner, sdk, "droidtells-t6") as avd:
        dev = Device(sdk, runner, avd.serial, poll_interval=0.0, sleep=lambda s: None)
        dev.install(tmp_path / "a.apk")
        dev.getprop("ro.kernel")
        dev.shell("id")
        dev.run_headless(APP)
    adb_calls = [a for a, _ in runner.calls if a[0] == str(sdk.adb)]
    assert adb_calls
    for args in adb_calls:
        if args[1:] == ["devices"]:
            continue
        assert args[1] == "-s" and args[2] == "emulator-5600", args


def test_run_headless_deletes_stale_report_first(sdk):
    runner = FakeRunner({"cat files/reports": json.dumps({"schema": 1})})
    dev = Device(sdk, runner, "emulator-5600", poll_interval=0.0, sleep=lambda s: None)
    assert dev.run_headless(APP) == {"schema": 1}
    cmds = runner.joined()
    rm = next(i for i, c in enumerate(cmds) if "rm -f files/reports/latest.json" in c)
    start = next(i for i, c in enumerate(cmds) if "am start -W" in c and "--ez headless true" in c)
    cat = next(i for i, c in enumerate(cmds) if "exec-out run-as" in c)
    assert rm < start < cat


def test_run_headless_times_out_on_invalid_json(sdk):
    runner = FakeRunner({"cat files/reports": "not json"})
    now = [0.0]

    def clock():
        now[0] += 1.0
        return now[0]

    dev = Device(sdk, runner, "emulator-5600", poll_interval=0.0, sleep=lambda s: None, clock=clock)
    with pytest.raises(TimeoutError):
        dev.run_headless(APP, timeout=3)


def test_adb_failure_raises_with_stderr(sdk):
    runner = FakeRunner({}, returncodes={"getprop": 1})
    dev = Device(sdk, runner, "emulator-5600")
    with pytest.raises(RuntimeError, match="boom"):
        dev.getprop("x")


def test_sdk_locate_prefers_android_home(monkeypatch, tmp_path):
    monkeypatch.setenv("ANDROID_HOME", str(tmp_path))
    s = Sdk.locate()
    assert s.root == Path(tmp_path)
    assert s.adb.parent == tmp_path / "platform-tools"


class StuckPopen(FakePopen):
    """An emulator process that ignores `emu kill` and terminate(); only kill() ends it."""

    def __init__(self, args, **kwargs):
        super().__init__(args, **kwargs)
        self.killed = False

    def wait(self, timeout=None):
        self.waited = True
        if not self.killed:
            raise subprocess.TimeoutExpired(self.args, timeout)
        return -9

    def kill(self):
        self.killed = True


def test_exit_escalates_to_kill_when_terminate_does_not_stop_emulator(sdk):
    runner = FakeRunner({"devices": "List of devices attached\n", "getprop sys.boot_completed": "1\n"})
    with ThrowawayAvd(sdk, runner, PKG, "droidtells-t7", popen=StuckPopen, poll_interval=0.0,
                      sleep=lambda s: None, **FREE):
        pass
    proc = FakePopen.instances[-1]
    assert proc.terminated and proc.killed
    assert runner.called_with("delete", "avd", "-n", "droidtells-t7")


def test_boot_poll_uses_timeout_and_survives_adb_hang(sdk):
    runner = FakeRunner({"devices": "List of devices attached\n", "getprop sys.boot_completed": "1\n"})
    hangs = [2]

    def flaky(args, **kw):
        if "sys.boot_completed" in args and hangs[0]:
            hangs[0] -= 1
            runner.calls.append((list(args), kw))
            raise subprocess.TimeoutExpired(args, kw.get("timeout"))
        return runner(args, **kw)

    with ThrowawayAvd(sdk, flaky, PKG, "droidtells-t8", popen=FakePopen, poll_interval=0.0,
                      sleep=lambda s: None, **FREE):
        pass
    polls = [kw for args, kw in runner.calls if "sys.boot_completed" in args]
    assert len(polls) == 3
    assert all(kw["timeout"] is not None and kw["timeout"] <= 30 for kw in polls)


def test_boot_poll_hang_still_hits_boot_timeout(sdk):
    runner = FakeRunner({"devices": "List of devices attached\n"})

    def hanging(args, **kw):
        if "sys.boot_completed" in args:
            raise subprocess.TimeoutExpired(args, kw.get("timeout"))
        return runner(args, **kw)

    now = [0.0]

    def clock():
        now[0] += 1.0
        return now[0]

    with pytest.raises(BootTimeoutError):
        with ThrowawayAvd(sdk, hanging, PKG, "droidtells-t9", popen=FakePopen, poll_interval=0.0,
                          sleep=lambda s: None, clock=clock, boot_timeout=3, **FREE):
            pass
    assert runner.called_with("delete", "avd", "-n", "droidtells-t9")


def test_run_headless_keeps_polling_after_cat_timeout(sdk):
    runner = FakeRunner({"cat files/reports": json.dumps({"schema": 1})})
    hangs = [1]

    def flaky(args, **kw):
        if "cat" in args and hangs[0]:
            hangs[0] -= 1
            raise subprocess.TimeoutExpired(args, kw.get("timeout"))
        return runner(args, **kw)

    dev = Device(sdk, flaky, "emulator-5600", poll_interval=0.0, sleep=lambda s: None)
    assert dev.run_headless(APP) == {"schema": 1}
    assert hangs[0] == 0


def test_run_headless_cat_timeouts_end_in_timeout_error(sdk):
    runner = FakeRunner({})

    def hanging(args, **kw):
        if "cat" in args:
            raise subprocess.TimeoutExpired(args, kw.get("timeout"))
        return runner(args, **kw)

    now = [0.0]

    def clock():
        now[0] += 1.0
        return now[0]

    dev = Device(sdk, hanging, "emulator-5600", poll_interval=0.0, sleep=lambda s: None, clock=clock)
    with pytest.raises(TimeoutError):
        dev.run_headless(APP, timeout=3)


# --- I2: Windows teardown kills the tree, waits for adb, always deletes ------------------------------

DEVICES_EMPTY = "List of devices attached\n"
DEVICES_LISTED = "List of devices attached\nemulator-5600\tdevice\n"


def test_windows_teardown_kills_process_tree_when_launcher_survives(sdk):
    runner = FakeRunner({"devices": DEVICES_EMPTY, "getprop sys.boot_completed": "1\n"})

    def run(args, **kw):
        if args[0] == "taskkill":
            FakePopen.instances[-1].killed = True  # the tree kill ends the launcher (and qemu)
        return runner(args, **kw)

    with ThrowawayAvd(sdk, run, PKG, "droidtells-w1", popen=StuckPopen, poll_interval=0.0,
                      sleep=lambda s: None, windows=True, **FREE):
        pass
    calls = [a for a, _ in runner.calls]
    assert ["taskkill", "/T", "/F", "/PID", "4242"] in calls
    proc = FakePopen.instances[-1]
    assert proc.killed and not proc.terminated  # the tree kill was enough
    cmds = runner.joined()
    assert cmds.index("taskkill /T /F /PID 4242") < next(i for i, c in enumerate(cmds) if "delete avd" in c)


def test_windows_no_tree_kill_when_launcher_exits(sdk):
    runner = FakeRunner({"devices": DEVICES_EMPTY, "getprop sys.boot_completed": "1\n"})
    with tiny(runner, sdk, "droidtells-w2", windows=True):
        pass
    assert not any(a[0] == "taskkill" for a, _ in runner.calls)


def test_posix_never_calls_taskkill(sdk):
    runner = FakeRunner({"devices": DEVICES_EMPTY, "getprop sys.boot_completed": "1\n"})
    with ThrowawayAvd(sdk, runner, PKG, "droidtells-w3", popen=StuckPopen, poll_interval=0.0,
                      sleep=lambda s: None, windows=False, **FREE):
        pass
    assert not any(a[0] == "taskkill" for a, _ in runner.calls)
    assert FakePopen.instances[-1].killed


def _devices_sequence(listings):
    """A runner whose successive `adb devices` calls return `listings` (the last one repeats)."""
    runner = FakeRunner({"getprop sys.boot_completed": "1\n"})
    seq = list(listings)

    def run(args, **kw):
        if args[1:] == ["devices"]:
            runner.calls.append((list(args), kw))
            out = seq.pop(0) if len(seq) > 1 else seq[0]
            return subprocess.CompletedProcess(args, 0, stdout=out, stderr="")
        return runner(args, **kw)

    return runner, run


def test_teardown_waits_until_adb_no_longer_lists_serial(sdk):
    runner, run = _devices_sequence([DEVICES_EMPTY, DEVICES_LISTED, DEVICES_LISTED, DEVICES_EMPTY])
    with ThrowawayAvd(sdk, run, PKG, "droidtells-w4", popen=FakePopen, poll_interval=0.0,
                      sleep=lambda s: None, **FREE):
        pass
    cmds = runner.joined()
    devices = [i for i, c in enumerate(cmds) if c.endswith(" devices")]
    assert len(devices) == 4
    assert next(i for i, c in enumerate(cmds) if "delete avd" in c) > devices[-1]


def test_teardown_adb_wait_is_bounded_and_warns(sdk, capsys):
    runner, run = _devices_sequence([DEVICES_EMPTY, DEVICES_LISTED])
    now = [0.0]

    def clock():
        now[0] += 1.0
        return now[0]

    with ThrowawayAvd(sdk, run, PKG, "droidtells-w5", popen=FakePopen, poll_interval=0.0,
                      sleep=lambda s: None, clock=clock, **FREE):
        pass
    polls = [c for c in runner.joined() if c.endswith(" devices")]
    assert 2 < len(polls) <= 40  # bounded by the 30 s teardown wait
    err = capsys.readouterr().err
    assert "warning" in err and "emulator-5600" in err
    assert runner.called_with("delete", "avd", "-n", "droidtells-w5")


def test_delete_runs_even_if_teardown_is_interrupted(sdk):
    runner = FakeRunner({"devices": DEVICES_EMPTY, "getprop sys.boot_completed": "1\n"})

    def run(args, **kw):
        if "kill" in args:
            raise KeyboardInterrupt
        return runner(args, **kw)

    with pytest.raises(KeyboardInterrupt):
        with ThrowawayAvd(sdk, run, PKG, "droidtells-w6", popen=FakePopen, poll_interval=0.0,
                          sleep=lambda s: None, **FREE):
            pass
    assert runner.called_with("delete", "avd", "-n", "droidtells-w6")


def test_failed_delete_warns_with_avd_name(sdk, capsys):
    runner = FakeRunner({"devices": DEVICES_EMPTY, "getprop sys.boot_completed": "1\n"},
                        returncodes={"delete avd": 1})
    with tiny(runner, sdk, "droidtells-w7"):
        pass
    err = capsys.readouterr().err
    assert "warning" in err and "droidtells-w7" in err


# --- M3: an emulator that exits ends the boot wait at once ------------------------------------------

class ExitedPopen(FakePopen):
    exit_code = 1


def test_boot_wait_stops_when_emulator_exits(sdk):
    runner = FakeRunner({"devices": DEVICES_EMPTY, "getprop sys.boot_completed": ""})
    now = [0.0]

    def clock():  # without the exit check the loop would only end at the 50 s boot timeout
        now[0] += 1.0
        return now[0]

    with pytest.raises(BootTimeoutError, match=r"exited with code 1.*log"):
        with tiny(runner, sdk, "droidtells-m3", popen=ExitedPopen, boot_timeout=50, clock=clock):
            pass
    assert len([c for c in runner.joined() if "sys.boot_completed" in c]) <= 1
    assert runner.called_with("delete", "avd", "-n", "droidtells-m3")


# --- M4: the console/adb ports themselves are probed --------------------------------------------------

@pytest.mark.parametrize("busy", [5600, 5601])
def test_refuses_port_in_use_by_another_process(sdk, busy):
    probed = []

    def probe(host, port):
        probed.append((host, port))
        return port == busy

    runner = FakeRunner({"devices": DEVICES_EMPTY})
    now = [0.0]

    def clock():  # a regression that boots anyway ends at the boot timeout instead of hanging
        now[0] += 1.0
        return now[0]

    with pytest.raises(PortBusyError, match=str(busy)):
        with tiny(runner, sdk, "droidtells-m4", port_probe=probe, clock=clock, boot_timeout=5):
            pass
    assert ("127.0.0.1", busy) in probed
    assert not runner.called_with("create")


def test_default_port_probe_sees_a_listener():
    import socket

    from droidtells_lab.avd import tcp_port_in_use

    with socket.socket() as srv:
        srv.bind(("127.0.0.1", 0))
        srv.listen()
        port = srv.getsockname()[1]
        assert tcp_port_in_use("127.0.0.1", port) is True
    assert tcp_port_in_use("127.0.0.1", port) is False

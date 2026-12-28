"""No network or browsers. A stand-in executable checks the actual exec handoff."""
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from swg_test_studio.web_fleet import transport as t


REQUEST = dict(port=48001, wasm_sha256="b" * 64, server="10.23.0.7:45001",
               clients=2, seconds=30, stagger_ms=1500, timeout_s=180)
RULES = dict(port=48001, wasm_sha256="b" * 64, slots=2, max_seconds=30,
             min_stagger_ms=1500, max_timeout_s=180)
POLICY = dict(enabled=True, server=REQUEST["server"], modes={"login": RULES})
LINE = (json.dumps(REQUEST) + "\n").encode()


class TransportTests(unittest.TestCase):
    def test_only_matching_canonical_private_ipv4_pins_are_admitted(self):
        with self.assertRaises(ValueError):
            t._authorize("login", {"enabled": True, "modes": POLICY["modes"]}, REQUEST)
        for server in ("127.0.0.1:1024", "100.64.0.1:45001", "100.127.255.254:65535",
                       "172.16.1.1:2000", "172.31.255.254:4200", "192.168.2.1:5000"):
            with self.subTest(server=server):
                policy = POLICY | {"server": server}
                with self.assertRaises(ValueError):
                    t._authorize("login", policy, REQUEST)
                t._authorize("login", policy, REQUEST | {"server": server})
        for server in (None, False, [], 14, "8.8.8.8:45001", "172.32.0.1:45001", "172.15.0.1:45001",
                       "100.63.0.1:45001", "100.128.0.1:45001", "169.254.0.1:45001", "0.0.0.0:45001",
                       "127.1:45001", "[::1]:45001", "localhost:45001", "10.002.1.1:45001", "10.1.2.300:45001",
                       "10.2.2.2:045001", "10.2.2.2:1023", "10.2.2.2:65536", "10.2.2.2:45001\n",
                       "http://10.2.2.2:45001", "10.2.2.2:45001/path", ""):
            with self.subTest(server=server), self.assertRaises(ValueError):
                t._authorize("login", POLICY | {"server": server}, REQUEST | {"server": server})

    def test_binding_is_explicit_complete_and_ordered_like_plan(self):
        bindings = ["operator=local", "linux_01=lab-west", "linux_02=lab_east2"]
        hosts = ["linux_01", "operator", "linux_02"]
        mapped = t.parse_targets(bindings, hosts)
        self.assertEqual(list(mapped), hosts)
        self.assertEqual(list(mapped.values()), ["lab-west", "local", "lab_east2"])
        for targets, names in [
            ([], []), ([], ["worker"]), (["worker=local"], ["worker", "worker"]),
            (["worker=local", "worker=remote"], ["worker", "other"]),
            (["worker=local", "other=local"], ["worker", "other"]),
            (["worker=lab", "other=lab"], ["worker", "other"]),
            (["worker=local", "other=one"], ["worker"]), (["bad-id=lab"], ["bad-id"]),
            (["wo=local"], ["wo"]), (["worker"], ["worker"]), (["worker=x=y"], ["worker"]),
            (["worker=local"], ["another"]), ([None], ["worker"]), (None, ["worker"]),
            ("worker=local", ["worker"]), (["worker=local"], "worker"),
        ]:
            with self.subTest(targets=targets, names=names), self.assertRaises(ValueError):
                t.parse_targets(targets, names)

    def test_command_has_fixed_executable_inputs_and_no_inherited_forwarding(self):
        for kind in ("login", "multi"):
            with patch.object(t.shutil, "which", return_value=sys.executable):
                node, module = t.command(kind, "local")
            self.assertEqual(node, sys.executable)
            self.assertEqual(Path(module), Path(t.__file__).resolve().with_name(kind + "_probe.mjs"))
            remote = t.command(kind, "lab-west")
            self.assertEqual(remote[0], "ssh")
            self.assertEqual(remote[-4:], ["--", "lab-west", "swg-test-web-worker", kind])
            for required in ("-T", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
                             "-oStdinNull=no", "-oForkAfterAuthentication=no", "-oUpdateHostKeys=no",
                             "-oClearAllForwardings=yes", "-oForwardAgent=no",
                             "-oForwardX11=no", "-oPermitLocalCommand=no", "-oControlPath=none"):
                self.assertIn(required, remote)
            self.assertNotIn("-n", remote)
        for exe in (None, "./node", "../node"):
            with patch.object(t.shutil, "which", return_value=exe), self.assertRaises(ValueError):
                t.command("login", "local")

    def test_injection_and_alias_ambiguity_rejected_by_both_entry_points(self):
        for value in ("", "Local", "lab-west\n", "lab West", "lab\t", "alias#hint", "127.0.0.1",
                      "alice@lab", "user:22", "ssh://lab", "-oProxyCommand=cmd", "foo/bar",
                      "lab.example", "lab;echo", "lócäl", "host$HOME", "x" * 64, "_leading"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    t.parse_targets(["worker=" + value], ["worker"])
                with self.assertRaises(ValueError):
                    t.command("login", value)
        for kind in (None, [], "", "login; false", "multi ", "login --help", "simulation"):
            for target in ("local", "lab-west"):
                with self.subTest(kind=kind, target=target), self.assertRaises(ValueError):
                    t.command(kind, target)

    def test_every_requested_value_is_limited_and_types_are_strict(self):
        t._authorize("login", POLICY, REQUEST)
        for key in REQUEST:
            removed = dict(REQUEST)
            removed.pop(key)
            with self.subTest(key=key), self.assertRaises(ValueError):
                t._authorize("login", POLICY, removed)
        for entry in (
            {"server": "10.23.0.7:45002"}, {"server": "localhost:45001"},
            {"port": 48002}, {"port": 48001.0}, {"port": True},
            {"wasm_sha256": "a" * 64}, {"wasm_sha256": "b" * 63}, {"clients": 3},
            {"clients": 0}, {"clients": True}, {"seconds": 31}, {"seconds": 1.5},
            {"seconds": 0}, {"stagger_ms": 1499}, {"stagger_ms": 60001},
            {"timeout_s": 181}, {"timeout_s": 1}, {"timeout_s": 31},
            {"timeout_s": 32, "stagger_ms": 2000}, {"command": "unused"},
        ):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                t._authorize("login", POLICY, REQUEST | entry)
        t._authorize("login", POLICY, REQUEST | {"timeout_s": 32, "stagger_ms": 1999})

    def test_budget_pair_is_optional_for_legacy_policies_but_cannot_be_split(self):
        t._authorize("login", POLICY, REQUEST)
        for reserve, rss in ((2048, 1), (4096, 1536), (2**31 - 1, 2**31 - 1)):
            budget = {"reserve_mib": reserve, "rss_per_client_mib": rss}
            t._authorize("login", POLICY, REQUEST | budget)
        for budget in ({"reserve_mib": 4096}, {"rss_per_client_mib": 1536},
                       {"reserve_mib": 2047, "rss_per_client_mib": 1},
                       {"reserve_mib": 2048, "rss_per_client_mib": 0},
                       {"reserve_mib": 2048, "rss_per_client_mib": True},
                       {"reserve_mib": 2048.0, "rss_per_client_mib": 1},
                       {"reserve_mib": 2048, "rss_per_client_mib": 1.0},
                       {"reserve_mib": None, "rss_per_client_mib": 1},
                       {"reserve_mib": 2**31, "rss_per_client_mib": 1},
                       {"reserve_mib": 2048, "rss_per_client_mib": 2**31}):
            with self.subTest(budget=budget):
                with self.assertRaises(ValueError):
                    t._authorize("login", POLICY, REQUEST | budget)
                floors = {"min_" + key: value for key, value in budget.items()}
                invalid = POLICY | {"modes": {"login": RULES, "multi": RULES | floors}}
                with self.assertRaises(ValueError):
                    t._authorize("login", invalid, REQUEST)

    def test_memory_floors_apply_to_only_the_selected_mode_and_prevent_omission(self):
        strict = RULES | {"min_reserve_mib": 4096, "min_rss_per_client_mib": 1536}
        policy = POLICY | {"modes": {"login": RULES, "multi": strict}}
        t._authorize("login", policy, REQUEST)
        for reserve, rss in ((4096, 1536), (4097, 1537), (2**31 - 1, 2**31 - 1)):
            t._authorize("multi", policy, REQUEST | {"reserve_mib": reserve, "rss_per_client_mib": rss})
        for budget in ({}, {"reserve_mib": 4095, "rss_per_client_mib": 1536},
                       {"reserve_mib": 4096, "rss_per_client_mib": 1535}):
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                t._authorize("multi", policy, REQUEST | budget)

    def test_entire_policy_must_be_valid_and_explicitly_enabled(self):
        for policy in ({}, None, {"modes": POLICY["modes"]}, POLICY | {"enabled": 1},
                       POLICY | {"enabled": False}, POLICY | {"extra": "reject"},
                       POLICY | {"modes": {"multi": RULES}}, POLICY | {"modes": []},
                       POLICY | {"modes": {"login": RULES, "other": RULES}}):
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                t._authorize("login", policy, REQUEST)
        for changes in (
            {"port": 1023}, {"port": 65536}, {"wasm_sha256": "C" * 64}, {"wasm_sha256": 0},
            {"slots": 129}, {"slots": False}, {"max_seconds": 1501}, {"max_timeout_s": 1741},
            {"min_stagger_ms": -1}, {"min_stagger_ms": 60001}, {"path": "no"},
        ):
            policy = POLICY | {"modes": {"login": RULES, "multi": RULES | changes}}
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                t._authorize("login", policy, REQUEST)


@unittest.skipUnless(os.name == "posix", "POSIX file descriptors")
class WorkerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        fake_bin = root / ".local/bin"
        fake_bin.mkdir(parents=True)
        (fake_bin / "python3").symlink_to(sys.executable)
        self.guard = fake_bin / "chromium-automation"
        self.guard.write_text("never executed")
        self.guard.chmod(0o700)
        if not os.access(self.guard, os.X_OK):
            self.skipTest("The temporary directory forbids executable files")
        # This process stands in for Node. It does not touch the browser.
        self.node = fake_bin / "node"
        self.node.write_text("""#!/usr/bin/env python3
import fcntl, json, os, signal, sys
from pathlib import Path
assert not ({"NODE_OPTIONS", "NODE_PATH", "SWG_WEB_WORKER_POLICY"} & os.environ.keys())
assert os.environ["SWG_CHROMIUM"] == str(Path.home()/".local/bin/chromium-automation")
assert os.environ["SWG_WEB_TEST_SERVER"] == "10.23.0.7:45001"
assert len(sys.argv) == 2
with (Path.home()/"policy").open() as p:
    try:
        fcntl.flock(p, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        pass
    else:
        raise AssertionError("lock lost across exec")
mode = os.environ.get("TEST_BEHAVIOR")
if mode == "silent":
    sys.exit(78)
def done(*_):
    print(json.dumps({"event":"complete","clean":True,"results":[]}), flush=True)
    sys.exit(0)
signal.signal(signal.SIGTERM, done)
print(json.dumps({"script":Path(sys.argv[1]).name, "request":json.load(sys.stdin),
                  "pid":os.getpid()}), flush=True)
if mode == "wait":
    signal.pause()
done()
""")
        self.node.chmod(0o700)
        self.policy = root / "policy"
        self.policy.write_text(json.dumps(POLICY))
        self.policy.chmod(0o600)
        # No system Node or SSH program is reachable through this PATH.
        self.env = dict(PATH=str(fake_bin), HOME=str(root), SWG_WEB_WORKER_POLICY=str(self.policy),
                        SWG_CHROMIUM="bad", NODE_OPTIONS="bad", NODE_PATH="bad", SWG_WEB_TEST_SERVER="bad")
        code = ("import sys; from swg_test_studio.web_fleet import transport as t; "
                "sys.platform='linux'; raise SystemExit(t.worker_main())")
        self.cmd = [sys.executable, "-B", "-c", code]
        self.root = Path(t.__file__).resolve().parents[2]

    def invoke(self, *args, data=LINE, **env):
        result = subprocess.run([*self.cmd, *args], input=data, capture_output=True,
                                env=self.env | env, cwd=self.root, timeout=8)
        self.assertEqual(result.stderr, b"")
        return result.returncode, [json.loads(x) for x in result.stdout.splitlines()]

    def refusal(self, *args, code=78, **kwargs):
        status, rows = self.invoke(*args, **kwargs)
        self.assertEqual(status, code)
        self.assertEqual(rows, [{"event": "complete", "clean": True, "results": [],
                                 "error": "worker already busy" if code == 75 else "worker admission refused",
                                 "guard_exit": code}])

    def test_both_modes_reach_exact_packaged_module_and_hold_the_worker_lock(self):
        self.policy.write_text(json.dumps(POLICY | {"modes": {"login": RULES, "multi": RULES}}))
        for mode in ("login", "multi"):
            code, (row, final) = self.invoke(mode)
            self.assertEqual(code, 0)
            self.assertEqual(row["script"], mode + "_probe.mjs")
            self.assertEqual(row["request"], REQUEST)
            self.assertEqual(final, {"event": "complete", "clean": True, "results": []})

    def test_guarded_handoff_forwards_exact_budget_and_refuses_understated_cost(self):
        rules = RULES | {"min_reserve_mib": 4096, "min_rss_per_client_mib": 1536}
        self.policy.write_text(json.dumps(POLICY | {"modes": {"login": rules}}))
        request = REQUEST | {"reserve_mib": 4096, "rss_per_client_mib": 1536}
        data = (json.dumps(request) + "\n").encode()
        code, (row, _) = self.invoke("login", data=data)
        self.assertEqual(code, 0)
        self.assertEqual(row["request"], request)
        self.refusal("login", data=data.replace(b"4096", b"4095"))
        self.refusal("login", data=data.replace(b"1536", b"1535"))
        self.refusal("login")

    def test_incomplete_or_multiple_requests_rejected_even_if_first_line_is_valid(self):
        for data in (b"", LINE[:-1], LINE + LINE, LINE + b" ", LINE + b"\n", b"\xff\n",
                     b" " * 4097 + LINE, b'{"x":NaN}\n', b'{"port":48001,' + LINE[1:],
                     b"[" * 1580 + b"]" * 1580 + b"\n", b'{"private":"DO_NOT_ECHO"}\n'):
            with self.subTest(length=len(data)):
                self.refusal("login", data=data)
        incoming, outgoing = os.pipe()
        try:
            os.write(outgoing, LINE)
            with self.assertRaisesRegex(ValueError, "timeout"):
                t._read_request(incoming, timeout=0.02)
        finally:
            os.close(incoming)
            os.close(outgoing)

    def test_rejects_invalid_invocations_even_when_request_would_pass(self):
        self.refusal()
        self.refusal("multi")
        self.refusal("login", "--help")
        self.refusal("login; bad")
        self.refusal("login", SWG_PULL_BOARD="active")
        self.refusal("login", SWG_WEB_WORKER_POLICY="")
        self.refusal("login", SWG_WEB_WORKER_POLICY="relative")
        self.refusal("login", data=LINE.replace(b"45001", b"45003"))
        self.node.unlink()
        self.refusal("login")

    def test_rejects_untrusted_files_and_does_not_leak_details(self):
        alias = self.policy.parent / "alias"
        alias.symlink_to(self.policy)
        self.refusal("login", SWG_WEB_WORKER_POLICY=str(alias))
        self.policy.chmod(0o620)
        self.refusal("login")
        self.policy.chmod(0o600)
        self.policy.write_text(" " * 4097 + json.dumps(POLICY))
        self.refusal("login")
        self.policy.write_text('{"private":"DO_NOT_ECHO"}')
        self.refusal("login")
        self.policy.write_text(json.dumps(POLICY))
        self.guard.chmod(0o777)
        self.refusal("login")
        self.guard.chmod(0o600)
        self.refusal("login")
        self.guard.unlink()
        self.refusal("login")
        self.guard.symlink_to(self.node)
        self.refusal("login")

    def test_worker_refusal_and_silent_exit_are_distinct_to_the_coordinator(self):
        from swg_test_studio.web_fleet.process import ProtocolError, exchange
        from swg_test_studio.web_fleet.proof import Proof

        with patch.dict(os.environ, self.env | {"PYTHONPATH": str(self.root)}, clear=True):
            proof = Proof("multi", REQUEST)
            code = exchange([*self.cmd, "multi"], REQUEST, threading.Event(), proof.receive)
            outcome = proof.outcome(code)
            self.assertTrue(outcome.clean)
            self.assertEqual(outcome.guard_exit, 78)
            self.assertEqual(outcome.error, "worker admission refused")
            self.assertEqual(outcome.valid, [])
            os.environ["TEST_BEHAVIOR"] = "silent"
            proof = Proof("login", REQUEST)
            with self.assertRaises(ProtocolError):
                exchange([*self.cmd, "login"], REQUEST, threading.Event(), proof.receive)
            self.assertIsNone(proof.terminal)

    def test_worker_keeps_pid_receives_signals_and_defers_second_cohort(self):
        with subprocess.Popen([*self.cmd, "login"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, cwd=self.root,
                              env=self.env | {"TEST_BEHAVIOR": "wait"}) as process:
            try:
                process.stdin.write(LINE)
                process.stdin.close()
                process.stdin = None
                self.assertTrue(select.select([process.stdout], [], [], 5)[0])
                row = json.loads(process.stdout.readline())
                self.assertEqual(row["pid"], process.pid)
                self.refusal("login", code=75)
                process.terminate()
                out, err = process.communicate(timeout=5)
                self.assertEqual(err, b"")
                self.assertEqual(process.returncode, 0)
                self.assertTrue(json.loads(out)["clean"])
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
        self.assertEqual(self.invoke("login")[0], 0)


if __name__ == "__main__":
    unittest.main()

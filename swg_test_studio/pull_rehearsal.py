"""Self-contained rehearsal for handover. All members, files and evidence are synthetic."""
from pathlib import Path
import tempfile
import time

from .legacy import OUTPOST_REQUEST
from .pull import RELEASE, operate
from .pull_board import fingerprint, initialize, make_key, pinned, snapshot, require
from .store import write_json


def profile(slot):
    number = str(("alpha", "beta", "gamma", "delta").index(slot) + 1)
    return {"username": "synthetic"+number, "characterId": number, "scene": "tatooine"}


def setup():
    return {"realm":"swg", "endpoint":"127.0.0.1:44453", "scenes":["tatooine"], "build": "a"*64, "setup": "b"*64,
            "slots": {slot: dict(actor="actor_"+slot, account="account_"+slot,
                                 profile=fingerprint(profile(slot)),
                                 roles=["fresh", "owner", "peer", "viewer", "actor", "first", "second"])
                      for slot in ("alpha", "beta", "gamma", "delta")},
            "surfaces": {"left": "mac", "same": "mac", "right": "independent"}}


class Sandbox:
    def __init__(self, folder, *, legacy=False, online=True):
        self.root = Path(folder).resolve() / "board"
        self.root.mkdir()
        self.keys = Path(folder).resolve() / "private"
        self.keys.mkdir(mode=0o700)
        if legacy:
            src = self.file(f"inbox/{OUTPOST_REQUEST}.md", "Existing case")
            self.file("INDEX.md", f"| [{OUTPOST_REQUEST}](inbox/{OUTPOST_REQUEST}.md) | "
                      + src["sha256"][:12] + " | running | old | held | return |")
        make_key(self.keys / "W1")
        self.manifest = snapshot(self.root)["manifest"]
        initialize(self.root, self.keys / "W1", self.manifest)
        self.call("W1", "configure", data=setup()) if not legacy else None
        for who in ("W2", "W3", "W7", "W8", "W5", "W6"):
            caps = ["health", "offline", "startup", "maintenance", "preflight", "manual", "gui", "protocol", "node", "world", "recovery", "outpost"]
            self.enroll(who, caps if who not in ("W5", "W6") else [])
        self.procedure = self.file("procedures/sample.md",
                                   "Offline rehearsal only. Read the sample value, then close the file.")
        self.clear = dict(manifest=self.manifest, no_untracked_operations=True,
                          record=self.file("approvals/cutover.md", "Synthetic, no live access"))
        if not legacy:
            self.call("W1", "resume", data=self.clear)
            if online:
                self.request("Controller-shared-realm", kind="startup", world=True)
                j = self.take("W2")
                self.inspect(j)
                self.accept(j)

    def proof(self, j, sample, **overrides):
        from .pull_board import fingerprint
        from .pull_realm import HEALTH, CHECKS
        values = {k:j[k] for k in ("id", "attempt", "tester")}
        values.update(j["baseline"], instance="c"*64, observed=int(time.time()))
        if sample == "before":
            values.update(dict.fromkeys(CHECKS, True), state="stopped")
        else:
            values.update(dict.fromkeys(HEALTH, True), starts=1, started_utc="2026-01-01T00:00:00Z")
            values.update(generation=fingerprint([values["instance"], values["started_utc"]]))
        values.update(overrides)
        return self.file(f'evidence/{j["attempt"]}/{sample}.json', values)

    def inspect(self, j, **kw):
        return self.call(j["tester"], "inspect-service", j["id"], attempt=j["attempt"],
                         data=self.proof(j, "before", **kw))

    def accept(self, j):
        report = self.report(j)
        report["evidence"] = self.proof(j, "after")
        done = self.call(j["tester"], "finish", j["id"], attempt=j["attempt"], data=report)
        return self.call("W1", "collect", j["id"], expected=done["report_sha256"],
                         reason="Synthetic service review")

    def file(self, path, value):
        dest = self.root / path
        if isinstance(value, str):
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(value)
        else:
            write_json(dest, value)
        return pinned(self.root, path)

    def enroll(self, actor, caps):
        ref = self.file(f"results/{actor}.md", "Synthetic tester " + actor)
        self.call("W1", "authorize", data=dict(actor=actor, **make_key(self.keys / actor),
                  capabilities=caps, slots=list(setup()["slots"]), surfaces=list(setup()["surfaces"]),
                  authorization=ref if caps else None))

    def call(self, who, action, key=None, **kwargs):
        return operate(self.root, who, self.keys / who, action, key=key, **kwargs)

    def request(self, key, **fields):
        src = self.file(f"inbox/{key}.md", "Synthetic request " + key + "\n" +
                        fields.get("interaction", "") + "\n" + fields.get("necessity",""))
        self.call("W1", "request", key, expected=src["sha256"])
        plan = dict(procedure=self.procedure, setup="b"*64, kind="manual",
                    roles={"owner": ["alpha"]}, requires=[], resources=[], surface=None,
                    world=False, depends=[], expires=int(time.time())+3600, node=None)
        if fields.get("kind") in ("startup", "preflight", "maintenance", "offline"):
            plan["roles"] = {}
        else:
            generation = self.call("W1", "status")["realm"]
            plan.update(generation=generation["generation"] if generation else None, scenes=["tatooine"])
        plan.update(fields)
        return self.call("W1", "ready", key, expected="1", data=plan)

    def assign(self, who, key):
        version = self.call("W1","show",key)["version"]
        return self.call("W1","assign",data={who:dict(id=key,version=version)})[who]

    def take(self, who):
        why = self.call("W1","why")[who]
        key = next(k for k, v in why.items() if v == "eligible")
        offer = self.assign(who, key)
        j = self.call(who, "claim", key, attempt=offer["attempt"])
        started = self.call(who, "start", j["id"], attempt=j["attempt"])
        if started["realm"]:
            return self.call(who, "refresh", j["id"], attempt=j["attempt"],data=self.proof(started,"refresh"))
        return started

    def report(self, job, *, clean=True, outcome="pass", tester=None):
        actor = tester or job["tester"]
        attempt = job["attempt"]
        prefix = "evidence/" + attempt + "/" + outcome
        cleanup = dict.fromkeys(RELEASE, True)
        cleanup["leases_clear"] = clean
        fields = dict(id=job["id"], attempt=attempt, tester=actor, bindings=job["bindings"],
                      build=job["baseline"]["build"], cleanup=cleanup)
        release = self.file(prefix+".json", dict(**fields, observations="Synthetic release " + attempt))
        evidence = self.file(prefix+".md", "Synthetic observation " + attempt + outcome)
        return dict(**fields, evidence=evidence, release=release, outcome=outcome,
                    summary="Synthetic observation", limits="Offline only")

    def finish(self, j, **kw):
        return self.call(j["tester"], "finish", j["id"], attempt=j["attempt"], data=self.report(j, **kw))


def rehearse():
    with tempfile.TemporaryDirectory(prefix="studio-rehearsal-") as folder:
        sim = Sandbox(folder, online=False)
        sim.request("W5-example", kind="preflight")
        job = sim.take("W2")
        sample = Path(folder) / "sample.txt"
        sample.write_text("ordinary")
        require(sample.read_text() == "ordinary", "Sample mismatch")
        done = sim.finish(job)
        delivery = sim.call("W1", "collect", job["id"], expected=done["report_sha256"],
                            reason="Synthetic receipts checked")
        require(sim.call("W5", "deliver", job["id"]) == delivery, "Wrong requester return")
        completed = sim.call("W1", "show", job["id"])
        return {"offline": True, "worker": job["tester"], "requester": delivery["requester"],
                "status": completed["status"], "live_clients": 0}

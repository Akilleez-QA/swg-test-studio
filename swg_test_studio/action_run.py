"""One fixed job per roster. Each assigned tester controls only the held resources."""
import json
import secrets
import time

from . import action_guard, actions, graphical, parity
from .actions import require
from .store import read_json, write_json


def wait_for(path, seconds, guard):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        guard()
        if path.exists():
            # The inbox uses an atomic create-only link. Its temporary
            # private name may still exist for one scheduling interval.
            if path.lstat().st_nlink != 1:
                time.sleep(.01)
                continue
            value = read_json(parity.private(path))
            guard()
            if time.monotonic() >= end:
                break
            return value
        time.sleep(.1)
    raise TimeoutError("Missing independent action evidence")


def same(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


class Attempt:
    def __init__(self, plan, window, emit):
        self.plan, self.window, self.emit = plan, window, emit
        self.folder = window.root / plan["job"]
        self.folder.mkdir(mode=0o700)
        self.expected = {k: plan[k] for k in ("job", "kind", "case", "build", "roles", "baseline")}
        self.expected.update(operation=window.root.name, attempt=secrets.token_hex(16))
        self.measured = {}
        write_json(self.folder / "action-request.json", self.expected)
        self.notify("action_bound")

    def notify(self, event, **data):
        self.emit(dict(event=event, attempt=str(self.folder), job=self.plan["job"], **data))

    def gate(self, stage, state):
        """Bind the next transition to a fresh operator observation, never a timed delay."""
        self.window.guard()
        ask = dict(self.expected, stage=stage, nonce=secrets.token_hex(16), state=state)
        write_json(self.folder / (stage + "-request.json"), ask)
        self.notify("verify_action_stage", stage=stage)
        reply = wait_for(self.folder / (stage + ".json"), 90, self.window.guard)
        proof = reply.pop("evidence_sha256", None)
        require(same(reply, ask),
                "Fresh, independently matched state required")
        self.window.claim_proof(proof)
        self.window.guard()
        return reply["state"]

    def finish(self, row):
        nonce = secrets.token_hex(16)
        challenge = dict(self.expected, stage="final", nonce=nonce)
        if self.plan["kind"] == "trade":
            # There might never have been a ready gate. Bind the original
            # balances even when the clients fail before their first step.
            challenge["initial_credits"] = self.plan["options"]["credits"]
        write_json(self.folder / "final-request.json", challenge)
        self.notify("verify_action_and_restoration")
        # Cancellation must still allow the operator to attest normal cleanup.
        try:
            receipt = wait_for(self.folder / "action-receipt.json", parity.RELEASE_SECONDS, lambda: None)
            require(receipt.pop("nonce",None) == nonce, "Wrong final challenge")
            proof = receipt.pop("evidence_sha256", None)
            self.window.claim_proof(proof)
            balances = True
            if self.plan["kind"] == "trade":
                balances = same(receipt.pop("credits", None), self.plan["options"]["credits"])
            restored = balances and action_guard.restored(receipt, self.expected)
            observed = action_guard.observed(receipt, self.expected)
            if observed:
                observed = all(same(receipt["action"].get(k), v) for k, v in self.measured.items())
        except (ValueError, TypeError, OSError, AttributeError, TimeoutError):
            restored = observed = False
        row.update(action_observed=observed, restored=restored,
                   cleanup_failed=row["cleanup_failed"] or not restored)
        row["passed"] = bool(row["passed"] and observed and not row["cleanup_failed"])
        try:
            self.window.guard()
        except (ValueError, OSError, KeyError):
            self.window.abort()
            row.update(passed=False, error="Window cancelled, expired or lost before final verification")
        if row["cleanup_failed"]:
            row.update(error="Unresolved action or client. Hold the realm lease.")
            self.window.abort()
        elif not row["passed"]:
            row.setdefault("error", "Action or independent evidence did not match")
        write_json(self.folder / "result.json", row)
        return row


class ActionTeam(parity.Team):
    """Only the leader drives the pipes after all members have joined the barrier."""

    def __init__(self, attempt, slots):
        super().__init__(actions.tasks(attempt.plan, attempt.window.expires), attempt.window)
        self.attempt, self.plan, self.slots = attempt, attempt.plan, slots
        self.leader = next(iter(self.tasks))
        self.peers = {}
        self.sent_ns = 0
        self.notified = False

    def abort(self):
        super().abort()
        with self.dispatch_lock:
            if self.notified:
                return
            self.notified = True
        write_json(self.attempt.folder/"reconcile.json",{"job":self.plan["job"]})
        self.attempt.notify("reconcile_bound_action", kind=self.plan["kind"])

    def arm(self, sender):
        # Both processes can retire the same one-use file. A receive-side
        # veto and the send-side commit cannot both win the atomic rename.
        token = secrets.token_hex(16)
        other = next(role for role in self.tasks if role != sender)
        write_json(self.window.root / (token + ".pending"), {"job":self.plan["job"]})
        require(self.call(other,"arm",token=token).get("armed") is True, "Partner not ready")
        return token

    def call(self, role, op, **data):
        peer = self.peers[role]
        if op in ("request", "join", "offer", "accept", "verify", "abort", "challenge", "attack", "end"):
            data["token"] = self.arm(role)
        with self.dispatch_lock:
            self.window.guard()
            require(not self.revoked and not self.barrier.broken, "Roster retired")
            peer.send("step " + json.dumps(dict(op=op, **data), separators=(",", ":")))
        reply = peer.receive("step", 5)
        if reply.get("failed") or (op == "ready" and not reply.get("ready")) or (
                op == "held" and not reply.get("held")):
            reason = reply.get("reason", "binding")
            if type(reason) is not str or not reason.isascii() or not reason.isidentifier() or len(reason)>64:
                reason = "binding"
            if getattr(peer, "last_block", None) != (op, reason):
                peer.record("action_blocked", step=op, reason=reason)
                peer.last_block = op, reason
        require(not reply.get("failed"), "Client lost action binding")
        if "sent" in reply:
            self.sent_ns = int(reply["sent_ns"])
            peer.record("action_sent", verb=reply["sent"], sequence=reply["sequence"], sent_ns=self.sent_ns)
        if reply.get("events"):
            stamps = reply["received_ns"]
            require(len(stamps) == len(reply["events"]) and all(int(t) > self.sent_ns for t in stamps),
                    "Response predates this dispatch")
            for event, when in zip(reply["events"], stamps):
                peer.record("action_event", kind=event["kind"], received_ns=int(when))
        return reply

    def until(self, condition, seconds=12):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.window.guard()
            observed = condition()
            self.window.guard()
            if time.monotonic() >= end:
                break
            if observed:
                return
            time.sleep(.05)
        raise TimeoutError("Missing action witness")

    def interact(self, peer):
        role = next(r for r, slot in self.slots.items() if slot == peer.slot)
        self.peers[role] = peer
        _, lower = peer.sample(0)
        self.sync()
        if role == self.leader:
            require(len({p.port for p in self.peers.values()}) == len(self.tasks), "Duplicate client port")
            self.until(lambda: all(self.call(r, "ready")["ready"] for r in self.tasks))
            if self.plan["kind"] != "equip":
                base = self.plan["baseline"]
                if self.plan["kind"] == "trade":
                    base = dict(owners=base, credits=self.plan["options"]["credits"])
                self.attempt.gate("ready", base)
            try:
                {"equip": self.equipment, "combat": self.combat, "trade": self.trade}[self.plan["kind"]]()
            except Exception:
                # No retransmission or blind command on a lost role. Reconcile
                # the exact pending pair/item under the original reservation.
                self.abort()
                raise
            self.quiet()
        self.barrier.wait(timeout=600)
        self.window.guard()
        upper, _ = peer.sample(1)
        self.sync()
        self.quiet((role,))
        peer.record("action_checked")
        return dict(passed=True, start_ns=lower, end_ns=upper)

    def quiet(self, roles=None):
        for role in roles or self.tasks:
            reply = self.call(role, "poll")
            require(not reply["events"] and reply["ack"] is None, "Unexpected additional game evidence")

    def command(self, role, verb, receive=None):
        self.quiet()
        response = self.call(role, verb)
        require(response.get("sent") == verb, "Command did not dispatch")
        def completed():
            done = False
            for name in self.tasks:
                reply = self.call(name, "poll")
                if receive:
                    receive(name, reply["events"])
                else:
                    require(not reply["events"], "Unexpected command event")
                if reply["ack"] is not None:
                    require(name == role and reply["ack"] == response["sequence"], "Unmatched response")
                    done = True
            return done
        self.until(completed)

    def equipment(self):
        role = "wearer"
        base = self.plan["baseline"][role]
        worn = dict(base, parent=base["actor"], arrangement=4, hold_r=[base["item"]])

        def evidence(stage, expected):
            snapshot = self.call(role, "view")
            view = {k:snapshot[k] for k in ("actor", "generation", "revision")}
            return self.attempt.gate(stage, dict(view=view, wearer=expected, complete=True,
                                                  hold_r=next(iter(expected["hold_r"]), None)))

        initial = evidence("ready", base)
        if self.plan["case"] == "occupied_preflight":
            require(self.call(role, "occupied", observation=initial)["occupied"],
                    "No independently verified occupant")
            return

        def transfer(verb, observation):
            response = self.call(role, verb, observation=observation)
            require(response.get("sent") == verb, "Equipment did not dispatch")
            self.until(lambda: self.call(role, "poll").get("candidate") == response["sequence"])

        transfer("equip", initial)
        transfer("restore", evidence("worn", worn))
        require(self.call(role, "settled", observation=evidence("stored",base))["settled"],
                "Equipment was not restored")

    def combat(self):
        ids = self.plan["roles"]
        base = self.plan["baseline"]
        opt = self.plan["options"]
        statuses, hits = {}, []
        phase = "clear"

        def collect(role, events):
            for event in events:
                require(event["actor"] == ids[role], "Misrouted event")
                if event["kind"] == "pvp":
                    require(phase in ("accept", "end") and role not in statuses,
                            "Additional or premature eligibility transition")
                    statuses[role] = event
                else:
                    require(phase == "attack" and event["kind"] == "combat" and
                            len(hits) < 2, "Additional combat interaction")
                    hits.append(event)

        def poll():
            for role in ids:
                reply = self.call(role, "poll")
                require(reply["ack"] is None, "Unexpected acknowledgement")
                collect(role, reply["events"])
                if phase == "clear" and reply.get("pvp"):
                    statuses[role] = reply["pvp"]
            return self.call("attacker", "eligibility", events=list(statuses.values()))["status"]

        require(poll() == "clear", "Pair not initially neutral")
        phase = "challenge"
        statuses.clear()
        self.command("attacker", "challenge", collect)
        self.attempt.gate("pending", dict(challenger=ids["attacker"], respondent=ids["target"],
                                          pending=1, mutual=False))
        statuses.clear()
        phase = "accept"
        self.command("target", "accept", collect)
        self.until(lambda: poll() == "mutual")
        phase = "steady"
        self.attempt.gate("mutual", dict(roles=ids, hp={r:v["hp"] for r,v in base.items()},
                                         only_this_duel=True, safety=opt))
        require(poll() == "mutual", "Lost mutual eligibility")
        if self.plan["case"] == "strike":
            phase = "attack"
            self.command("attacker", "attack", collect)
            self.until(lambda: poll() == "mutual" and len(hits) == 2)
            require(self.call("attacker", "hit", events=hits)["hit"] and
                    0 < hits[0]["damage"] <= opt["single_target_max_damage"], "Unverified bounded hit")
            self.attempt.measured.update(damage=hits[0]["damage"])
        phase = "end"
        statuses.clear()
        self.command("attacker", "end", collect)
        self.until(lambda: poll() == "clear")
        self.attempt.gate("recovered", base)

    def trade(self):
        case, base = self.plan["case"], self.plan["baseline"]
        swapped = dict(first=dict(base["first"], item=base["second"]["item"]),
                       second=dict(base["second"], item=base["first"]["item"]))
        self.until(self.custody)
        self.exchange(base, False)
        if case == "cancel_pre_accept":
            require(self.custody(), "Custody changed on abort")
            return
        # Completion can be reported even for failed transfers. Rebind only
        # after both completions AND independent proof of exact ownership.
        for i, state in enumerate((swapped, base)):
            self.attempt.gate(("received", "returned")[i], dict(owners=state, credits=self.plan["options"]["credits"]))
            self.quiet()
            for role in self.tasks:
                require(self.call(role, "next")["round"] == i+1, "Unexpected trade round")
            self.until(self.custody)
            if i == 0:
                self.exchange(state, True)

    def custody(self):
        return all(self.call(r, "held")["held"] for r in self.tasks)

    def exchange(self, state, returning):
        roles = {"a":"first", "b":"second"}
        if returning and self.plan["case"] == "gift":
            roles = {"a":"second", "b":"first"}
        def millis():
            return time.monotonic_ns() // 1000000
        start = millis()
        plan = dict(attempt=secrets.token_hex(16), case=self.plan["case"],
                    openedAt=start, expiresAt=start+30000)
        for side, role in roles.items():
            plan[side] = dict(actor=state[role]["actor"], item=state[role]["item"], approved=True)
        events = []
        def add(side, **event):
            events.append(dict(attempt=plan["attempt"], step=len(events)+1, at=millis(), role=side, **event))
            self.peers[roles[side]].record("trade_phase", kind=event["kind"], returning=returning)
        def count(kind):
            return sum(e["kind"] == kind for e in events)
        def advance():
            revisions = {}
            for side, role in roles.items():
                reply = self.call(role, "poll")
                revisions[side] = reply["revision"]
                require(reply["ack"] is None, "Unexpected trade acknowledgement")
                for event in reply["events"]:
                    add(side, **event)
            barriers = 2 * sum((count("begin") == 2, count("verification") == 2, count("verify") >= 1))
            if count("custody") < barriers and not count("abort"):
                for side, role in roles.items():
                    add(side, kind="custody", actor=plan[side]["actor"],
                        partner=plan["b" if side == "a" else "a"]["actor"], item=plan[side]["item"],
                        held=self.call(role, "held")["held"])
            decision = self.call(self.leader, "decide", plan=plan, events=events, now=millis())
            status = decision["state"]
            cancel = plan["case"] == "cancel_pre_accept"
            if status == "complete":
                require(not cancel, "Unexpected transfer")
                return True
            if status == "aborted":
                require(cancel and [e["role"] for e in events if e["kind"] == "offer"] == ["b","a"]
                        and len(events) == 14 and
                        all(e["item"] == plan["b" if e["role"] == "a" else "a"]["item"]
                            for e in events if e["kind"] == "offer") and
                        any(e.get("action") == "abort" for e in events), "Unplanned abort")
                return True
            if status in ("send", "abort"):
                side, verb = decision["role"], decision["kind"]
                # Final fence on both streams, then a synchronous check in the sender.
                self.quiet()
                # Read non-sender last. A notification since the decision
                # invalidates the revision, including on the parked role.
                opposite = "b" if side == "a" else "a"
                for key in (side, opposite):
                    verdict = self.call(roles[key], "held")
                    require(verdict["held"] and verdict["revision"] == revisions[key],
                            "Trade changed before dispatch")
                require(millis() < plan["expiresAt"] and
                        self.call(roles[side], verb).get("sent") == verb,
                        "Unbound trade dispatch")
                add(side, kind="sent", action=verb)
            else:
                require(status == "wait", "Trade did not settle")
            return False
        self.until(advance, 30)


def surface_job(attempt, slot, source):
    plan, folder, window = attempt.plan, attempt.folder, attempt.window
    options, row = plan["options"], plan["baseline"]["viewer"]
    result = dict(passed=False, cleanup_failed=True, folder=str(folder), case=plan["case"])
    try:
        attempt.gate("ready", plan["baseline"])
        for sha in filter(None, (row["panel"], options["overlay_sha256"])):
            name = sha + ".rgb"
            data = graphical.read_bytes(parity.private(source / name), sha, 50331648)
            with (folder / name).open("xb") as output:
                (folder / name).chmod(0o600)
                output.write(data)
        request = dict(nonce=secrets.token_hex(16), operation=window.root.name, options=options,
                       case=plan["case"], baseline=row, expires=min(window.expires, int(time.time())+180))
        path = folder / "surface-request.json"
        encoded = (json.dumps(request, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
        approval = graphical.digest(encoded)
        with path.open("xb") as output:
            path.chmod(0o600)
            output.write(encoded)

        def active():
            window.guard()
            require(time.time() < request["expires"] and parity.private(path).read_bytes() == encoded,
                    "Surface approval changed or expired")
        result["start_ns"] = time.monotonic_ns()
        active()
        if options["platform"] == "mac":
            comparison = graphical.inspect(request, folder, active)
        else:
            attempt.notify("verify_native_surface", approved_sha256=approval)
            claim = dict(nonce=request["nonce"], approved_sha256=approval)
            require(wait_for(folder / "surface-claimed.json", 150, active) == claim,
                    "Unmatched surface claim")
            active()
            write_json(folder / "surface-armed.json", claim)
            comparison = wait_for(folder / "surface-result.json", 30, active)
            require(read_json(parity.private(folder / "surface-armed.json")) == claim and
                    read_json(parity.private(folder / "surface-claimed.json")) == claim and
                    all(comparison.pop(k) == v for k,v in claim.items()), "Unmatched native surface")
        active()
        # Native completion is bound to the armed surface nonce. The local
        # capture is synchronous. Neither can make another input after stop.
        result["cleanup_failed"] = False
        result["end_ns"] = time.monotonic_ns()
        window.guard()
        change = plan["case"] == "escape"
        changed, total = comparison["changed"], comparison["pixels"]
        pixels = options["region"][2]*options["region"][3]
        require(time.time() < request["expires"] and comparison["passed"] is True and
                comparison["verdict"] == "match" and type(changed) is type(total) is int and
                type(comparison["input_pairs"]) is int and comparison["input_pairs"] == int(change) and
                total == pixels and 0 <= changed <= total and
                (changed >= options["min_changed"] if change else changed <= options["max_same"]),
                "Unverified graphical observation")
        result.update(passed=True, comparison={k:comparison[k] for k in ("verdict", "changed", "pixels")})
        if change:
            attempt.measured.update(changed=changed)
        else:
            attempt.measured.update(comparison=result["comparison"])
    except Exception as exc:
        result["error"] = type(exc).__name__ + " during scoped rendering check"
    finally:
        write_json(folder / "stop", {"operation":window.root.name})
        if result["cleanup_failed"]:
            window.abort()
    return result


def execute(job, plan, window, node, library, profiles, emit, source):
    attempt = Attempt(plan, window, emit)
    slots = job["env"]["bindings"]
    try:
        if plan["kind"] == "graphical":
            row = surface_job(attempt, slots["viewer"], source)
        else:
            team = ActionTeam(attempt, slots)
            row = parity.run_team(job, team.tasks, window, node, library, profiles, emit, team=team)
        return attempt.finish(row)
    except Exception:
        window.abort()
        attempt.notify("reconcile_bound_action", kind=plan["kind"])
        raise ValueError("Interrupted action. Preserve lease for independent reconciliation.") from None

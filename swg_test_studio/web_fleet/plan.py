"""Inert, bounded plans. Host bindings, commands and credentials are never plan data."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from ipaddress import IPv4Address, IPv4Network
import json
import os
from pathlib import Path
import re

from ..model import exact, identifier
from .capacity import recommend

SCHEMA = "swg-web-fleet-v1"
_TEST_RANGES = tuple(IPv4Network(network) for network in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "127.0.0.0/8",
))
MAX_BYTES = 256 * 1024
MAX_HOSTS = 128
MAX_SLOTS = 128
MAX_CLIENTS = 16384
_COMMON = {"schema", "id", "kind", "clients", "parallel", "hold_s", "timeout_s", "stagger_ms", "hosts"}
_BUDGET = {"slots", "cpu_cores", "available_mib", "reserve_mib", "rss_per_client_mib", "cpu_per_client"}


def validate_server(value):
    """A trusted deployment pin. A plan never supplies or overrides this value."""
    if isinstance(value, str) and len(value) <= 21:
        host, _, port = value.partition(":")
        if re.fullmatch(r"[1-9][0-9]{3,4}", port) and 1024 <= int(port) <= 65535:
            try:
                address = IPv4Address(host)
            except ValueError:
                pass
            else:
                if str(address) == host and any(address in network for network in _TEST_RANGES):
                    return value
    raise ValueError("Set a private IPv4 test server and port from 1024 to 65535")


def test_server():
    """Resolve local authorization only at runtime so offline tools need no settings."""
    if os.getenv("SWG_PULL_BOARD"):
        raise ValueError("Shared board forbids independent web clients")
    try:
        return validate_server(os.getenv("SWG_WEB_TEST_SERVER"))
    except ValueError:
        raise ValueError("Set SWG_WEB_TEST_SERVER to the approved private IPv4:port") from None


def unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _reject(_):
    raise ValueError("JSON numbers must be finite")


def decode(data):
    try:
        return json.loads(data, object_pairs_hook=unique, parse_constant=_reject)
    except (RecursionError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid JSON document") from exc


def count(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label} must be an integer from {low} to {high}")
    return value


@dataclass(frozen=True)
class Host:
    id: str
    port: int
    capacity: int
    slots: int
    limiting: str
    mode: str
    reserve_mib: int
    rss_per_client_mib: int


@dataclass(frozen=True)
class Cohort:
    host: Host
    wave: int
    number: int
    first: int
    clients: int

    @property
    def id(self):
        return f"cohort_{self.number:05d}"


@dataclass(frozen=True)
class Plan:
    id: str
    kind: str
    clients: int
    parallel: int
    hold_s: int
    timeout_s: int
    stagger_ms: int
    wasm_sha256: str
    sha256: str
    hosts: tuple[Host, ...]
    blocked: tuple[str, ...]

    @property
    def width(self):
        return min(self.parallel, self.clients, sum(h.capacity for h in self.hosts))

    def waves(self):
        """Round-robin by slot, rotating the first host each wave, one group per host."""
        if self.blocked:
            raise ValueError("Blocked plan. " + " ".join(self.blocked))
        sent = number = wave = offset = 0
        while sent < self.clients:
            groups = {}
            remaining = min(self.width, self.clients - sent)
            order = self.hosts[offset:] + self.hosts[:offset]
            while remaining:
                for host in order:
                    if groups.get(host, 0) >= host.capacity:
                        continue
                    groups[host] = groups.get(host, 0) + 1
                    remaining -= 1
                    if not remaining:
                        break
            wave += 1
            batch = []
            for host, size in groups.items():
                number += 1
                batch.append(Cohort(host, wave, number, sent + 1, size))
                sent += size
            yield tuple(batch)
            offset = (offset + 1) % len(self.hosts)

    def request(self, cohort):
        if self.kind == "simulation":
            raise ValueError("A rehearsal cannot produce browser requests")
        return {"port": cohort.host.port, "wasm_sha256": self.wasm_sha256,
                "server": test_server(), "seconds": self.hold_s, "clients": cohort.clients,
                "stagger_ms": self.stagger_ms, "timeout_s": self.timeout_s,
                "reserve_mib": cohort.host.reserve_mib,
                "rss_per_client_mib": cohort.host.rss_per_client_mib}

    def summary(self):
        cohorts = waves = 0
        if not self.blocked:
            for batch in self.waves():
                cohorts += len(batch)
                waves += 1
        return {"id": self.id, "kind": self.kind, "sha256": self.sha256,
                "clients": self.clients, "hold_s": self.hold_s, "cohorts": cohorts,
                "parallel_ceiling": 0 if self.blocked else self.width,
                "planned_waves": waves, "blocked": list(self.blocked),
                "hosts": [dict(id=h.id, mode=h.mode, slots=h.slots, capacity=h.capacity,
                               limiting=h.limiting) for h in self.hosts]}


def read_plan(path: Path) -> Plan:
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Select a regular plan file")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    return parse_plan(raw)


def parse_plan(raw: bytes) -> Plan:
    """Validate and fingerprint exactly the bytes shown by an editor or read from disk."""
    if not isinstance(raw, bytes):
        raise ValueError("Supply the UTF-8 web plan as bytes")
    if len(raw) > MAX_BYTES:
        raise ValueError("Plan must fit in 256 KiB")
    data = decode(raw.decode("utf-8"))
    kind = data.get("kind") if isinstance(data, dict) else None
    if kind not in ("login", "multi", "simulation"):
        raise ValueError("Expected login, multi or simulation")
    real = kind != "simulation"
    exact(data, _COMMON | ({"wasm_sha256"} if real else set()), "web plan")
    if data["schema"] != SCHEMA:
        raise ValueError("Unknown web plan version")
    pin = data.get("wasm_sha256", "")
    if real and (not isinstance(pin, str) or not re.fullmatch("[a-f0-9]{64}", pin)):
        raise ValueError("Supply the full lowercase SHA-256 of the approved WASM")
    clients = count(data["clients"], 1, MAX_CLIENTS, "clients")
    parallel = count(data["parallel"], 1, MAX_CLIENTS, "parallel")
    hold = count(data["hold_s"], 1, 1500, "hold_s")
    timeout = count(data["timeout_s"], 2, 1740, "timeout_s")
    stagger = count(data["stagger_ms"], 0, 60000, "stagger_ms")
    records = data["hosts"]
    if not isinstance(records, list) or not 1 <= len(records) <= MAX_HOSTS:
        raise ValueError(f"Supply 1 to {MAX_HOSTS} hosts")
    hosts, names, blocked = [], set(), []
    for row in records:
        exact(row, _BUDGET | {"id"} | ({"port"} if real else set()), "web host")
        name = identifier(row["id"])
        if name in names:
            raise ValueError(f"Duplicate host {name}")
        names.add(name)
        port = count(row["port"], 1024, 65535, "port") if real else 0
        count(row["slots"], 1, MAX_SLOTS, "slots")
        # Do not introduce CPU oversubscription from a supplied plan.
        budget = recommend(**{k: row[k] for k in _BUDGET}, cpu_headroom=1)
        cpu = Fraction(str(row["cpu_cores"])) // Fraction(str(row["cpu_per_client"]))
        size = min(cpu, budget["capacity"])
        limiting = "cpu" if cpu < budget["capacity"] else budget["limiting"]
        if not size:
            blocked.append(f"{name} has no available capacity under its {limiting} limit.")
        if real and row["reserve_mib"] < 2048:
            blocked.append(f"{name} must leave at least 2048 MiB free for the host.")
        reserve = count(row["reserve_mib"], 0, 2147483647, "reserve_mib")
        rss = count(row["rss_per_client_mib"], 1, 2147483647, "rss_per_client_mib")
        hosts.append(Host(name, port, size, row["slots"], limiting, kind, reserve, rss))
    plan = Plan(identifier(data["id"]), kind, clients, parallel, hold, timeout, stagger,
                pin, sha256(raw).hexdigest(), tuple(hosts), tuple(blocked))
    if not plan.blocked:
        biggest = max(group.clients for batch in plan.waves() for group in batch)
        if 1000 * hold + (biggest - 1) * stagger >= 1000 * timeout:
            raise ValueError("No startup time remains after launch spacing and hold")
    return plan


def plan_summary(path: Path) -> dict:
    return read_plan(path).summary()


def template():
    return {"schema": SCHEMA, "id": "example_fleet", "kind": "simulation", "clients": 48,
            "parallel": 16, "hold_s": 30, "timeout_s": 180, "stagger_ms": 1800,
            "hosts": [{"id": f"worker_{i:02d}", "slots": 8, "cpu_cores": 8,
                       "available_mib": 24576, "reserve_mib": 4096,
                       "rss_per_client_mib": 1536, "cpu_per_client": 1} for i in range(1, 3)]}

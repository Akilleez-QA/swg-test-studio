"""Structured fixture staging, normal-mode handoff gates, and rig preflight checks."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterable

_CMD_SAFE = re.compile(r"^/[A-Za-z][A-Za-z0-9 _.,:/-]{0,160}$")
_GODMODE_OFF = re.compile(r"^/setgodmode\s+0(?:\s|$)", re.IGNORECASE)
_GODMODE_ON = re.compile(r"^/setgodmode\s+[1-9]\d*(?:\s|$)", re.IGNORECASE)
_ALLOWED_QUEUE_EXT = (".in", ".working", ".tmp")

BAZAAR_CATEGORIES = (
    "weapons",
    "armor",
    "clothing",
    "misc_container",
    "resources",
    "deeds",
)

QA_SERVER_TUNING = {
    "idleLogoutTimeSec": "86400",
    "maxAuctionsPerPlayer": "250",
    "manufactureTimeOverride": "1",
    "adminGodToAll": "true",
}

EVENT_PROFILES = {
    "wave1": {
        "genericRaids": "true",
        "nashalAqualishRaid": "true",
        "endorEwokRaid": "true",
        "fanFaire2011": "true",
        "grantEsbAnniversaryRewards": "true",
        "grantMailOptInRewards": "true",
        "loveday": "false",
        "foolsDay": "false",
        "forceFoolsDay": "false",
        "seventhAnniversaryStage": "off",
        "bonusEverything": "off",
        "goldenTicket": "false",
        "restussEvent": "false",
    },
    "loveday": {
        "loveday": "true",
        "lovedayYear": "all",
        "foolsDay": "true",
        "forceFoolsDay": "true",
    },
    "anniv7": {
        "seventhAnniversaryStage": "all",
        "bonusEverything": "2011-07",
        "goldenTicket": "true",
        "restussEvent": "true",
    },
}


@dataclass(frozen=True)
class NormalModeProofPlan:
    """Enforce godmode-for-setup followed by an explicit /setgodmode 0 handoff."""

    setup_commands: tuple[str, ...]
    verify_actions: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.verify_actions:
            raise ValueError("Verification plan requires at least one normal-mode action.")
        for cmd in self.setup_commands:
            if not isinstance(cmd, str) or not _CMD_SAFE.fullmatch(cmd):
                raise ValueError(f"Unsafe setup command: {cmd!r}")
        for action in self.verify_actions:
            if not isinstance(action, str) or not action.strip():
                raise ValueError("Verification actions must be non-empty strings.")
            if _GODMODE_ON.match(action.strip()):
                raise ValueError("Cannot enable godmode during normal-mode verification.")

    def uses_godmode_setup(self) -> bool:
        return any(_GODMODE_ON.match(cmd) for cmd in self.setup_commands)

    def has_normal_mode_handoff(self) -> bool:
        if not self.uses_godmode_setup():
            return True
        last_on = max(i for i, cmd in enumerate(self.setup_commands) if _GODMODE_ON.match(cmd))
        last_off = max(
            (i for i, cmd in enumerate(self.setup_commands) if _GODMODE_OFF.match(cmd)),
            default=-1,
        )
        return last_off > last_on

    def require_normal_mode_handoff(self) -> list[str]:
        if not self.has_normal_mode_handoff():
            raise ValueError(
                "Godmode setup must conclude with '/setgodmode 0' before verification begins."
            )
        sequence = list(self.setup_commands)
        if not sequence or not _GODMODE_OFF.match(sequence[-1]):
            sequence.append("/setgodmode 0")
        return sequence


def bazaar_seed_manifest(
    categories: Iterable[str] = BAZAAR_CATEGORIES,
    *,
    min_listings_per_category: int = 3,
    planet: str = "tatooine",
    city: str = "Mos Eisley",
) -> dict:
    """Return a structured Bazaar seeding plan to unblock empty-market checks."""
    cats = list(categories)
    if not cats:
        raise ValueError("Select at least one Bazaar category.")
    if min_listings_per_category < 1 or min_listings_per_category > 25:
        raise ValueError("min_listings_per_category must be between 1 and 25.")
    if any(cat not in BAZAAR_CATEGORIES for cat in cats):
        unknown = [cat for cat in cats if cat not in BAZAAR_CATEGORIES]
        raise ValueError(f"Unknown Bazaar category: {unknown}")
    return {
        "schema": "swg-bazaar-seed-v1",
        "planet": planet,
        "city": city,
        "categories": cats,
        "min_listings_per_category": min_listings_per_category,
        "total_target_listings": len(cats) * min_listings_per_category,
        "handoff_command": "/setgodmode 0",
    }


def fixture_recipe(kind: str, **kwargs) -> dict:
    """Return a reusable staging recipe for a dedicated blocker-resolution rig."""
    if kind == "bazaar_seed":
        return bazaar_seed_manifest(**kwargs)
    if kind == "blue_frog_grant":
        profession = str(kwargs.get("profession", "")).strip()
        if not profession:
            raise ValueError("blue_frog_grant requires a profession label.")
        level = int(kwargs.get("level", 90))
        if level < 1 or level > 90:
            raise ValueError("level must be between 1 and 90.")
        credits = int(kwargs.get("credits", 100000))
        if credits < 0:
            raise ValueError("credits cannot be negative.")
        return {
            "schema": "swg-fixture-recipe-v1",
            "kind": kind,
            "terminal": "Character Builder Terminal",
            "profession": profession,
            "level": level,
            "credits": credits,
            "items": list(kwargs.get("items", ())),
            "setup_commands": ["/setgodmode 1"],
            "handoff_command": "/setgodmode 0",
        }
    if kind == "planet_warp":
        planet = str(kwargs.get("planet", "")).strip()
        x = int(kwargs.get("x", 0))
        z = int(kwargs.get("z", 0))
        if not planet or not re.fullmatch(r"[a-z0-9_]+", planet):
            raise ValueError("planet_warp requires a lowercase scene identifier.")
        return {
            "schema": "swg-fixture-recipe-v1",
            "kind": kind,
            "planet": planet,
            "coords": [x, z],
            "setup_commands": ["/setgodmode 1", f"/teleport {x} {z}"],
            "handoff_command": "/setgodmode 0",
        }
    if kind == "pair_actors":
        role = str(kwargs.get("role", "partner")).strip()
        return {
            "schema": "swg-fixture-recipe-v1",
            "kind": kind,
            "partner_role": role,
            "requires_two_clients": True,
            "handoff_command": "/setgodmode 0",
        }
    if kind == "event_profile":
        profile = str(kwargs.get("profile", "wave1"))
        if profile not in EVENT_PROFILES:
            raise ValueError(f"Unknown event profile {profile!r}; valid: {sorted(EVENT_PROFILES)}")
        return {
            "schema": "swg-fixture-recipe-v1",
            "kind": kind,
            "profile": profile,
            "overrides": dict(EVENT_PROFILES[profile]),
            "requires_server_restart": True,
        }
    raise ValueError(f"Unknown fixture recipe kind: {kind!r}")


def list_recipes() -> dict:
    """List supported fixture recipes, QA server defaults, and event profiles."""
    return {
        "schema": "swg-fixture-catalog-v1",
        "recipes": ("bazaar_seed", "blue_frog_grant", "planet_warp", "pair_actors", "event_profile"),
        "bazaar_categories": list(BAZAAR_CATEGORIES),
        "qa_server_tuning": dict(QA_SERVER_TUNING),
        "event_profiles": sorted(EVENT_PROFILES),
    }


def _check_seat_lock(seats_dir: Path, seat_dir: Path) -> str | None:
    """Return a reason string if seats/<seat>/manual-input.lock is stale, else None."""
    lock_file = seat_dir / "manual-input.lock"
    if not lock_file.is_file():
        return None
    raw = lock_file.read_text(encoding="utf-8", errors="replace").strip()
    if not raw:
        return None
    last_line = raw.splitlines()[-1].strip()
    try:
        entry = json.loads(last_line)
    except json.JSONDecodeError:
        return "malformed_json"
    if not isinstance(entry, dict):
        return "invalid_entry"
    if entry.get("open") is True:
        return "open_flag_set"
    entry_id = entry.get("id")
    if not isinstance(entry_id, str) or not entry_id:
        return "missing_id"
    done_candidates = (
        seats_dir / f"{entry_id}.in.done",
        seat_dir / f"{entry_id}.in.done",
    )
    out_candidates = (
        seats_dir / f"{entry_id}.in.out",
        seat_dir / f"{entry_id}.in.out",
    )
    has_done = any(p.is_file() for p in done_candidates)
    out_file = next((p for p in out_candidates if p.is_file()), None)
    if not has_done and out_file is None:
        return "unresolved_entry"
    if out_file is not None:
        try:
            payload = json.loads(out_file.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError:
            return "malformed_out"
        if isinstance(payload, dict) and payload.get("error"):
            return "error_in_out"
    return None


def preflight_rig_state(rig_dirs: Iterable[Path]) -> dict:
    """Inspect multi-rig seat directories for stale up.json, orphaned queues, and stale seat locks."""
    findings = []
    cleanup_paths = []
    for raw in rig_dirs:
        rig = Path(raw)
        seats_dir = rig / "seats"
        entry = {
            "rig": str(rig),
            "exists": seats_dir.is_dir(),
            "stale_up_json": False,
            "orphaned_queue_files": [],
            "stale_seat_locks": [],
        }
        if seats_dir.is_dir():
            up_file = seats_dir / "up.json"
            if up_file.exists() or up_file.is_symlink():
                entry["stale_up_json"] = True
                cleanup_paths.append(str(up_file))
            for child in sorted(seats_dir.iterdir()):
                if child.name.endswith(_ALLOWED_QUEUE_EXT):
                    entry["orphaned_queue_files"].append(str(child))
                    cleanup_paths.append(str(child))
                elif child.is_dir():
                    reason = _check_seat_lock(seats_dir, child)
                    if reason is not None:
                        lock_path = str(child / "manual-input.lock")
                        entry["stale_seat_locks"].append(
                            {"seat": child.name, "path": lock_path, "reason": reason}
                        )
                        cleanup_paths.append(lock_path)
        findings.append(entry)
    return {
        "schema": "swg-rig-preflight-v1",
        "clean": not cleanup_paths,
        "cleanup_count": len(cleanup_paths),
        "cleanup_paths": cleanup_paths,
        "rigs": findings,
    }


def validate_qa_local_options(cfg_path: Path) -> dict:
    """Check a localOptions.cfg file against recommended QA fleet tuning values."""
    text = Path(cfg_path).read_text(encoding="utf-8", errors="replace")
    parsed: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("["):
            continue
        if "=" in stripped:
            k, v = stripped.split("=", 1)
            parsed[k.strip()] = v.strip()
    checks = {}
    missing_or_mismatched = []
    for key, expected in QA_SERVER_TUNING.items():
        actual = parsed.get(key)
        ok = actual == expected
        checks[key] = {"expected": expected, "actual": actual, "ok": ok}
        if not ok:
            missing_or_mismatched.append(key)
    return {
        "schema": "swg-qa-cfg-check-v1",
        "path": str(cfg_path),
        "ready": not missing_or_mismatched,
        "missing_or_mismatched": missing_or_mismatched,
        "checks": checks,
    }

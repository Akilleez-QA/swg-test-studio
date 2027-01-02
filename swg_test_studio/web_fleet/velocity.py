"""Fleet velocity utilities: Tier-1/Tier-2 partitioning, recycle policy, and pass profiling."""
from __future__ import annotations

from collections import Counter, defaultdict
import re
from statistics import median
from typing import Iterable, Mapping

DEFAULT_OPERATOR_RECYCLE_POLICY = {
    "role": "operator",
    "max_batches": 5,
    "max_steps": 35,
    "max_tokens": 35_000,
    "stall_seconds": 180,
    "max_calls_per_batch": 5,
    "max_image_reads_per_batch": 3,
}

DEFAULT_COORDINATOR_RECYCLE_POLICY = {
    "role": "coordinator",
    "watchdog_interval_seconds": 900,
    "max_resolved": 15,
    "max_steps": 160,
    "max_tokens": 80_000,
    "stall_seconds": 360,
    "kill_before_spawn": True,
}

_CLOSED_AUDIT_STATES = frozenset({"closed_done", "verified_failed", "done", "failed"})

_TIER2_RE = re.compile(
    r"\b("
    r"pvp|gcw|squad|clon(?:e|ing)|guild\s*war|multi-?player|two\s*player|2\s*player|duel|"
    r"group\s*(?:member|invite|combat|test)|"
    r"fish(?:ing|pole)?|chum\s*bait|catch\s*rate|"
    r"quest\s*chain|storyline|theme\s*park|heroic|instance|dungeon|raid|boss|wave\s*event|escort|"
    r"incubat|dna\s*extract|extract\s*dna|enzyme|mutation|pet\s*combat|revive\s*pet|"
    r"space\s*(?:combat|flight|zone|mission|station|ship)|dogfight|hyperspace|ground-?to-?space|"
    r"starfighter|pob\s*ship|"
    r"calibrat|experimentation|multi-?step\s*craft|reverse\s*engineer|factory\s*run|harvester\s*cycle|"
    r"fatigue\s*ticks|20\s*fatigue|\d+\s*ticks|channel(?:ed|ing)?\s*\d|wait\s*\d+\s*min|"
    r"pr\s*workflow|git\s*workflow|parity-bug-bash|ci\s*pipeline|repo\s*policy"
    r")\b",
    re.IGNORECASE,
)

_STATIC_ITEM_RE = re.compile(
    r"\b("
    r"static\s*item|object\s*tool|schematic|draft\s*def|furniture|painting|poster|plaque|statue|"
    r"figurine|rug|chair|table|lamp|bed|decor|badge|reward\s*item|shared\s*mobile|template|iff|"
    r"appearance|wearable|hat|helmet|shirt|robe|jacket|pants|boots|armor|weapon|pistol|rifle|"
    r"carbine|loot\s*item|trophy|hologram|banner|sign|plant|tree|fountain|collection|reward|crate|"
    r"pack|device|token|coin|kit|tool|box|container|mount|vehicle|speeder|backdrop|floor|wall|"
    r"window|door|light|terminal|deed|gift|ornament|firework|costume|mask|cape|cloak|ring|"
    r"necklace|bracelet"
    r")\b",
    re.IGNORECASE,
)

_UI_CMD_RE = re.compile(
    r"\b("
    r"tooltip|expertise|command\s*browser|slash\s*command|/[a-z]{3,}|ui\b|window|panel|tab|button|"
    r"options?|hotkey|keybind|datapad|character\s*sheet|examine|description|label|string|message|"
    r"notification|system\s*message|error\s*message|dialog|menu|display|text|icon|color|name|"
    r"rename|radial|map|radar|waypoint|journal|macro|chat|buff\s*icon|cooldown|toolbar|hotbar|"
    r"skill|ability|command|title|biography|bio|mail|auction|bazaar|guild\s*ui|city\s*ui|status|"
    r"popup|modal|header|sort|filter|list|column|counter"
    r")\b",
    re.IGNORECASE,
)

_NPC_VENDOR_RE = re.compile(
    r"\b("
    r"vendor|merchant|npc|conversation|dialogue|dialog|terminal|kiosk|trainer|greeter|"
    r"blue\s*frog|shop|store|sell|buy|stock|price|cost|catalog|dealer|broker|clerk|"
    r"quartermaster|curator|recruiter"
    r")\b",
    re.IGNORECASE,
)

_SCREEN_ORDER = ("static_items", "ui_cmd", "npc_vendor")


def get_recycle_policies() -> dict:
    """Return default two-tier operator and coordinator recycle policies."""
    return {
        "schema": "swg-recycle-policy-v1",
        "operator": dict(DEFAULT_OPERATOR_RECYCLE_POLICY),
        "coordinator": dict(DEFAULT_COORDINATOR_RECYCLE_POLICY),
    }


def evaluate_recycle_policy(
    sessions: Iterable[Mapping[str, object]],
    *,
    role: str = "coordinator",
    policy: Mapping[str, object] | None = None,
) -> dict:
    """Evaluate active operator or coordinator sessions against context-bloat limits."""
    if role not in ("operator", "coordinator"):
        raise ValueError(f"Unknown role {role!r}; expected 'operator' or 'coordinator'.")
    base = (
        DEFAULT_OPERATOR_RECYCLE_POLICY
        if role == "operator"
        else DEFAULT_COORDINATOR_RECYCLE_POLICY
    )
    active_policy = dict(base)
    if policy is not None:
        active_policy.update(policy)

    quota_field = "completed_batches" if role == "operator" else "resolved_count"
    quota_limit = int(active_policy["max_batches" if role == "operator" else "max_resolved"])
    steps_limit = int(active_policy["max_steps"])
    tokens_limit = int(active_policy["max_tokens"])
    stall_limit = float(active_policy["stall_seconds"])

    due = []
    healthy = []
    for raw in sessions:
        sid = str(raw.get("id", ""))
        if not sid:
            raise ValueError("Each session entry requires a non-empty 'id'.")
        steps = int(raw.get("steps", 0) or 0)
        max_tokens = int(raw.get("max_tokens", 0) or 0)
        idle_seconds = float(raw.get("idle_seconds", 0.0) or 0.0)
        quota_val = int(raw.get(quota_field, 0) or 0)
        ready_signal = bool(raw.get("ready_for_recycle", False))

        reasons = []
        if ready_signal:
            reasons.append("self_signal")
        if quota_val >= quota_limit:
            reasons.append("work_quota")
        if steps >= steps_limit:
            reasons.append("steps_limit")
        if max_tokens >= tokens_limit:
            reasons.append("tokens_limit")
        if idle_seconds > stall_limit:
            reasons.append("stall_timeout")

        record = {
            "id": sid,
            "steps": steps,
            "max_tokens": max_tokens,
            "idle_seconds": idle_seconds,
            quota_field: quota_val,
            "reasons": reasons,
        }
        if reasons:
            due.append(record)
        else:
            healthy.append(record)

    return {
        "schema": "swg-recycle-eval-v1",
        "role": role,
        "policy": active_policy,
        "recycle_needed": bool(due),
        "due": due,
        "healthy": healthy,
    }


def _is_closed(item: Mapping[str, object]) -> bool:
    audit = str(item.get("audit_state") or "").strip().lower()
    status = str(item.get("status") or item.get("jira_status") or "").strip().lower()
    return audit in _CLOSED_AUDIT_STATES or status == "done"


def _item_text(item: Mapping[str, object]) -> tuple[str, str]:
    summary_hint = " ".join(
        str(x) for x in (item.get("summary", ""), item.get("check_hint", "")) if x
    )
    full = " ".join(
        str(x) for x in (summary_hint, item.get("description", ""), item.get("epic_summary", "")) if x
    )
    return summary_hint, full


def classify_ticket(
    item: Mapping[str, object],
    *,
    deferred_keys: Iterable[str] = frozenset(),
) -> tuple[str, str, int]:
    """Classify a test item into (TIER1|TIER2|DEFERRED, screen_group, priority)."""
    key = str(item.get("key", "")).strip()
    deferred = deferred_keys if isinstance(deferred_keys, (set, frozenset)) else set(deferred_keys)
    if key and key in deferred:
        return ("DEFERRED", "deferred_tail", 9)

    summary_hint, full = _item_text(item)
    if item.get("event_gated") and not _STATIC_ITEM_RE.search(summary_hint):
        return ("TIER2", "seasonal_event_gated", 4)
    if _TIER2_RE.search(summary_hint):
        return ("TIER2", "multi_step_gameplay", 3)
    if _STATIC_ITEM_RE.search(summary_hint) or _STATIC_ITEM_RE.search(full[:400]):
        return ("TIER1", "static_items", 0)
    if _UI_CMD_RE.search(summary_hint) or _UI_CMD_RE.search(full[:400]):
        return ("TIER1", "ui_cmd", 1)
    if _NPC_VENDOR_RE.search(summary_hint) or _NPC_VENDOR_RE.search(full[:400]):
        return ("TIER1", "npc_vendor", 2)
    return ("TIER2", "general_world", 3)


def partition_fleet_queue(
    items: Iterable[Mapping[str, object]],
    *,
    rigs: Iterable[str],
    tier2_rigs: Iterable[str] = (),
    deferred_keys: Iterable[str] = frozenset(),
    cluster_size: int = 4,
) -> dict:
    """Partition open items into disjoint rig queues with strict Tier-1/Tier-2 separation."""
    rig_list = [str(r).strip() for r in rigs if str(r).strip()]
    if not rig_list:
        raise ValueError("Provide at least one rig identifier.")
    if len(set(rig_list)) != len(rig_list):
        raise ValueError("Rig identifiers must be unique.")
    if cluster_size < 1 or cluster_size > 10:
        raise ValueError("cluster_size must be between 1 and 10.")

    t2_set = {str(r).strip() for r in tier2_rigs if str(r).strip()}
    unknown_t2 = sorted(t2_set - set(rig_list))
    if unknown_t2:
        raise ValueError(f"Unknown tier2_rigs: {unknown_t2}")

    fast_rigs = [r for r in rig_list if r not in t2_set]
    t2_rigs = [r for r in rig_list if r in t2_set]
    if not fast_rigs:
        fast_rigs = list(rig_list)

    deferred_set = set(deferred_keys)
    deduped: dict[str, dict] = {}
    skipped_closed = 0
    for raw in items:
        key = str(raw.get("key", "")).strip()
        if not key:
            continue
        if _is_closed(raw):
            skipped_closed += 1
            continue
        if key not in deduped:
            deduped[key] = dict(raw)

    t1_by_screen: dict[str, list[dict]] = defaultdict(list)
    tier2_items: list[dict] = []
    deferred_items: list[dict] = []
    tier_counts: Counter[str] = Counter()

    for key in sorted(deduped):
        entry = deduped[key]
        tier, screen, prio = classify_ticket(entry, deferred_keys=deferred_set)
        tier_counts[tier] += 1
        annotated = {
            **entry,
            "_tier": tier,
            "_screen": screen,
            "_prio": prio,
        }
        if tier == "DEFERRED":
            deferred_items.append(annotated)
        elif tier == "TIER1":
            t1_by_screen[screen].append(annotated)
        else:
            tier2_items.append(annotated)

    rig_buckets: dict[str, list[dict]] = {r: [] for r in rig_list}

    # Deal cohesive same-screen Tier-1 clusters strictly to fast-lane rigs.
    chunks: list[tuple[str, list[dict]]] = []
    for screen in _SCREEN_ORDER:
        grp = sorted(
            t1_by_screen[screen],
            key=lambda x: (str(x.get("epic") or "ZZZ"), str(x["key"])),
        )
        for i in range(0, len(grp), cluster_size):
            chunks.append((screen, grp[i : i + cluster_size]))
    for idx, (_screen, chunk) in enumerate(chunks):
        rig_buckets[fast_rigs[idx % len(fast_rigs)]].extend(chunk)

    # Route Tier-2 to dedicated specialist rigs first, then overflow to fast-lane tails.
    tier2_items.sort(key=lambda x: (x["_prio"], str(x.get("epic") or "ZZZ"), str(x["key"])))
    if t2_rigs:
        target_cap = max(1, (len(deduped) + len(rig_list) - 1) // len(rig_list))
        t2_idx = 0
        for item in tier2_items:
            placed = False
            for _ in range(len(t2_rigs)):
                cand = t2_rigs[t2_idx % len(t2_rigs)]
                t2_idx += 1
                if len(rig_buckets[cand]) < target_cap:
                    rig_buckets[cand].append(item)
                    placed = True
                    break
            if not placed:
                rig_buckets[fast_rigs[t2_idx % len(fast_rigs)]].append(item)
                t2_idx += 1
    else:
        for idx, item in enumerate(tier2_items):
            rig_buckets[fast_rigs[idx % len(fast_rigs)]].append(item)

    # Place deferred items strictly at the tail of balanced rigs.
    for idx, item in enumerate(deferred_items):
        rig_buckets[rig_list[idx % len(rig_list)]].append(item)

    fast_clusters: dict[str, list[dict]] = {r: [] for r in rig_list}
    queues: dict[str, list[dict]] = {}
    all_keys: list[str] = []

    for r in rig_list:
        bucket = rig_buckets[r]
        t1 = [x for x in bucket if x["_tier"] == "TIER1"]
        t2 = [x for x in bucket if x["_tier"] == "TIER2"]
        df = [x for x in bucket if x["_tier"] == "DEFERRED"]

        # Build pure Tier-1 clusters only.
        by_screen: dict[str, list[dict]] = defaultdict(list)
        for x in t1:
            by_screen[x["_screen"]].append(x)
        for screen in _SCREEN_ORDER:
            grp = by_screen[screen]
            for i in range(0, len(grp), cluster_size):
                chunk = grp[i : i + cluster_size]
                fast_clusters[r].append(
                    {
                        "cluster_id": f"{r}-t1-{len(fast_clusters[r]) + 1:02d}",
                        "tier": "TIER1",
                        "screen": screen,
                        "keys": [str(x["key"]) for x in chunk],
                    }
                )

        ordered = []
        for x in (*t1, *t2, *df):
            clean = {k: v for k, v in x.items() if not k.startswith("_")}
            clean["tier"] = x["_tier"]
            clean["screen"] = x["_screen"]
            clean["deferred"] = x["_tier"] == "DEFERRED"
            ordered.append(clean)
            all_keys.append(str(x["key"]))
        queues[r] = ordered

    return {
        "schema": "swg-fleet-queue-partition-v1",
        "skipped_closed": skipped_closed,
        "total_items": len(all_keys),
        "unique_items": len(set(all_keys)),
        "duplicates": len(all_keys) - len(set(all_keys)),
        "tier_counts": {
            "TIER1": tier_counts["TIER1"],
            "TIER2": tier_counts["TIER2"],
            "DEFERRED": tier_counts["DEFERRED"],
        },
        "fast_rigs": fast_rigs,
        "tier2_rigs": t2_rigs,
        "fast_clusters": fast_clusters,
        "queues": queues,
    }


def summarize_operator_profile(passes: Iterable[Mapping[str, object]]) -> dict:
    """Summarize operator pass telemetry and flag the dominant throughput bottleneck."""
    rows = list(passes)
    if not rows:
        raise ValueError("Provide at least one pass telemetry record.")

    walls = []
    tool_calls = []
    image_reads = []
    total_wall = 0.0
    total_llm = 0.0
    total_images = 0
    total_resolved = 0

    for row in rows:
        wall_s = float(row.get("wall_s", 0.0) or 0.0)
        llm_s = float(row.get("llm_s", 0.0) or 0.0)
        if wall_s < 0 or llm_s < 0:
            raise ValueError("wall_s and llm_s must be non-negative.")
        if llm_s > wall_s and wall_s > 0:
            llm_s = wall_s
        calls = int(row.get("tool_calls", 0) or 0)
        reads = int(row.get("image_reads", 0) or 0)
        resolved = int(row.get("resolved_tickets", 0) or 0)
        walls.append(wall_s)
        tool_calls.append(calls)
        image_reads.append(reads)
        total_wall += wall_s
        total_llm += llm_s
        total_images += reads
        total_resolved += resolved

    llm_share = round(total_llm / total_wall, 4) if total_wall > 0 else 0.0
    tool_share = round(max(0.0, 1.0 - llm_share), 4) if total_wall > 0 else 0.0
    med_wall = round(float(median(walls)), 2)
    med_calls = float(median(tool_calls))
    med_reads = float(median(image_reads))
    images_per_resolved = (
        round(total_images / total_resolved, 2) if total_resolved > 0 else None
    )
    cards_per_hour = (
        round(total_resolved / (total_wall / 3600.0), 2) if total_wall > 0 else 0.0
    )

    bottlenecks = []
    if med_calls > DEFAULT_OPERATOR_RECYCLE_POLICY["max_calls_per_batch"]:
        bottlenecks.append("uncapped_operator_slog")
    if med_reads > DEFAULT_OPERATOR_RECYCLE_POLICY["max_image_reads_per_batch"]:
        bottlenecks.append("image_read_ping_pong")
    if images_per_resolved is not None and images_per_resolved > 25:
        bottlenecks.append("low_yield_queue")
    if llm_share > 0.5:
        bottlenecks.append("llm_context_bloat")

    return {
        "schema": "swg-operator-profile-v1",
        "pass_count": len(rows),
        "total_resolved": total_resolved,
        "median_wall_s": med_wall,
        "llm_share": llm_share,
        "tool_share": tool_share,
        "median_tool_calls": med_calls,
        "median_image_reads": med_reads,
        "images_per_resolved": images_per_resolved,
        "cards_per_hour": cards_per_hour,
        "bottlenecks": bottlenecks,
    }

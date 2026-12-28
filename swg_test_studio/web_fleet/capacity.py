"""Plan a fixed web-client cohort from a host's *remaining* resources.

This is an advisory calculation. It never launches clients, raises a host
limit or changes a reservation. Keep the returned inputs with their source
(measured or estimated), the client build and the scene under test.
"""
from collections import deque
from collections.abc import Iterable
from fractions import Fraction
from math import ceil, floor, isfinite
from statistics import median_low
from sys import float_info


def _count(name, value, *, minimum=0):
    # Match the range of Studio's SQLite resource counters.
    if type(value) is not int or not minimum <= value < 2**63:
        raise ValueError(f"{name} must be an integer from {minimum} through {2**63 - 1}")


def _number(name, value, *, positive=False):
    if (type(value) not in (int, float) or not 0 <= value <= float_info.max
            or (positive and value == 0)):
        sign = "positive" if positive else "nonnegative"
        raise ValueError(f"{name} must be a finite {sign} number")
    # Use the decimal values shown in the plan. A float rounding error just
    # above a whole CPU bound could otherwise admit an extra client.
    return Fraction(str(value))


def estimate_cpu(samples: Iterable[tuple[float, float]], *, previous: float | None = None) -> float:
    """Estimate CPU per client for one host and one phase of execution.

    Each sample is (CPU seconds, busy client-seconds). For example, three
    clients active for two seconds contribute six busy client-seconds. Supply
    comparable consecutive windows in time order, excluding warm-up when
    measuring the steady state. Use previous only for the same build and load.

    The lower median of the last three windows reduces
    sensitivity to spikes. The previous estimate decays at most 0.5% per
    update, so a quiet window cannot abruptly increase the planned width.
    """
    recent = deque(maxlen=3)
    for cpu_seconds, client_seconds in samples:
        used = _number("cpu_seconds", cpu_seconds)
        busy = _number("client_seconds", client_seconds, positive=True)
        recent.append(used / busy)
    if not recent:
        raise ValueError("A CPU estimate requires at least one measured window")
    prior = 0 if previous is None else _number("previous", previous, positive=True)
    estimate = max(Fraction(1, 20), median_low(recent), prior * Fraction(995, 1000))
    if estimate > float_info.max:
        raise ValueError("CPU per client must be finite")
    return float(estimate)


def recommend(*, slots: int, cpu_cores: float, available_mib: float,
              reserve_mib: float, rss_per_client_mib: float, cpu_per_client: float,
              cpu_headroom: float = 1.25, memory_fraction: float = .75) -> dict:
    """Return additional client capacity and each independent bound.

    Use the smallest remaining host, display, account and operator limit for
    slots. Supply CPU entitlement in cores, after competing workloads. One CPU
    second per active client-second is one core. Use estimate_cpu for measured
    windows or supply a disclosed estimate. Account for pending launches and
    incremental resident MiB across the full browser process tree. For a
    container, pass min(max(0, host_available - host_reserve), container_free)
    in available_mib and zero in reserve_mib to avoid reserving memory twice.

    The occupancy estimate rounds CPU width up and memory width down.
    Here a CPU budget below one client's demand admits zero. Reserve host
    memory first and spend only memory_fraction of the remainder.
    """
    _count("slots", slots)
    cores = _number("cpu_cores", cpu_cores)
    available = _number("available_mib", available_mib)
    reserve = _number("reserve_mib", reserve_mib)
    rss = _number("rss_per_client_mib", rss_per_client_mib, positive=True)
    usage = _number("cpu_per_client", cpu_per_client, positive=True)
    multiplier = _number("cpu_headroom", cpu_headroom, positive=True)
    share = _number("memory_fraction", memory_fraction, positive=True)
    if share > 1:
        raise ValueError("memory_fraction cannot exceed 1")

    cpu_width = cores * multiplier / usage
    bounds = {
        "slots": slots,
        "cpu": ceil(cpu_width) if cpu_width >= 1 else 0,
        "memory": floor(max(0, available - reserve) * share / rss),
    }
    capacity = min(bounds.values())
    tied = [name for name, width in bounds.items() if width == capacity]
    return {
        "capacity": capacity, "limiting": tied[0], "bottlenecks": tied,
        "bounds": bounds,
        "inputs": {
            "slots": slots, "cpu_cores": cpu_cores, "available_mib": available_mib,
            "reserve_mib": reserve_mib, "rss_per_client_mib": rss_per_client_mib,
            "cpu_per_client": cpu_per_client, "cpu_headroom": cpu_headroom,
            "memory_fraction": memory_fraction,
        },
    }


def summarize_cohort(*, parallel: int, elapsed_s: float, correct: int,
                     p95_ms: float | None, failures: int, missing: int = 0) -> dict:
    """Compare measured runs of the same workload after warm-up.

    Count only verified outcomes in correct, including expected rejections.
    Count missing evidence separately. Use the observed peak overlap for
    parallel, wall time for elapsed_s and case latency for p95_ms. A cohort
    may complete many more cases than its concurrent width. An incomplete
    observation can be reported but cannot qualify a width for comparison.
    """
    _count("parallel", parallel, minimum=1)
    for name, count in (("correct", correct), ("failures", failures), ("missing", missing)):
        _count(name, count)
    _number("elapsed_s", elapsed_s, positive=True)
    if p95_ms is not None:
        _number("p95_ms", p95_ms)
    rate = correct / elapsed_s
    if not isfinite(rate):
        raise ValueError("correct / elapsed_s must be finite")
    return {
        "parallel": parallel, "elapsed_s": elapsed_s, "correct": correct,
        "p95_ms": p95_ms, "failures": failures, "missing": missing,
        "correct_per_second": rate,
        "eligible": correct > 0 and not failures and not missing and p95_ms is not None,
    }

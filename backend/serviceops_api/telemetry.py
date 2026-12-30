"""Small Prometheus text exporter with redacted, process-local counters."""

from collections import Counter
from threading import Lock

_counters: Counter[str] = Counter()
_lock = Lock()


def increment(name: str, value: int = 1, **labels: str) -> None:
    key = (
        name
        + "{"
        + ",".join(f'{k}="{v.replace(chr(34), "")}"' for k, v in sorted(labels.items()))
        + "}"
    )
    with _lock:
        _counters[key] += value


def prometheus_text() -> str:
    with _lock:
        return "\n".join(f"{key} {value}" for key, value in _counters.items()) + "\n"

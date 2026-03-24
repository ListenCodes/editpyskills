from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from statistics import mean


@dataclass(slots=True)
class TaskRecord:
    key: str
    payload: list[int]
    tags: tuple[str, ...] = ()
    metadata: dict[str, int] = field(default_factory=dict)

    def normalized(self) -> list[int]:
        cleaned = [value for value in self.payload if value >= 0]
        return sorted(cleaned)


class Orchestrator:
    def __init__(self, name: str) -> None:
        self.name = name
        self.metrics = {"processed": 0, "errors": 0}
        self.event_log: list[str] = []

    def orchestrate(self, items: list[int]) -> dict[str, int]:
        processed: list[int] = []
        for index, item in enumerate(items):
            try:
                prepared = self._prepare(item, index)
                # SAFE-EDIT-HOOK
                if prepared["status"] == "skip":
                    self.event_log.append(f"skip:{item}")
                    continue
                processed.append(prepared["value"])
            except ValueError as exc:
                self.metrics["errors"] += 1
                self.event_log.append(f"error:{item}:{exc}")
        self.metrics["processed"] += len(processed)
        summary = sum(processed)
        average = int(mean(processed)) if processed else 0
        return {"count": len(processed), "summary": summary, "average": average}

    def _prepare(self, item: int, index: int) -> dict[str, int | str]:
        if item < 0:
            raise ValueError("negative values are not supported")
        if item == 0:
            return {"status": "skip", "value": 0}
        multiplier = (index % 3) + 1
        return {"status": "ok", "value": item * multiplier}


@lru_cache(maxsize=16)
def helper_scale(value: int) -> int:
    return value * 2

if __name__ == "__main__":
    print(Orchestrator("demo").orchestrate([0, 1, 2, 3]))

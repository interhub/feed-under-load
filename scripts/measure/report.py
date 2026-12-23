"""Collected numbers: the console table and docs/measurements.json."""

import json
import statistics
import sys
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime

from stack import ROOT

OUTPUT_PATH = ROOT / "docs" / "measurements.json"


@dataclass(frozen=True)
class Record:
    metric: str
    value: float | None
    unit: str
    sample_size: int
    date: str
    error: str | None = None


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def percentile(samples: list[float], rank: int) -> float:
    return statistics.quantiles(samples, n=100, method="inclusive")[rank - 1]


@dataclass
class Report:
    records: list[Record] = field(default_factory=list)

    def add(self, metric: str, value: float, unit: str, sample_size: int) -> None:
        self.records.append(Record(metric, round(value, 1), unit, sample_size, _now()))

    def add_latency(self, metric: str, samples: list[float]) -> None:
        for rank in (50, 95):
            self.add(f"{metric}, p{rank}", percentile(samples, rank), "ms", len(samples))

    def add_failure(self, metric: str, error: str) -> None:
        self.records.append(Record(metric, None, "", 0, _now(), error))

    @property
    def has_failures(self) -> bool:
        return any(record.error for record in self.records)

    def save(self) -> None:
        OUTPUT_PATH.parent.mkdir(exist_ok=True)
        temporary = OUTPUT_PATH.with_suffix(".tmp")
        content = json.dumps([asdict(record) for record in self.records], indent=2)
        temporary.write_text(content + "\n", encoding="utf-8")
        temporary.replace(OUTPUT_PATH)

    def print_table(self) -> None:
        rows = [("metric", "value", "unit", "n")]
        for record in self.records:
            value = f"FAILED: {record.error}" if record.value is None else f"{record.value:g}"
            rows.append((record.metric, value, record.unit, str(record.sample_size)))
        widths = [max(len(row[column]) for row in rows) for column in range(4)]
        border = "+" + "+".join("-" * (width + 2) for width in widths) + "+"
        lines = [border]
        for index, row in enumerate(rows):
            cells = (f" {cell:<{width}} " for cell, width in zip(row, widths, strict=True))
            lines.append("|" + "|".join(cells) + "|")
            if index == 0:
                lines.append(border)
        sys.stdout.write("\n".join([*lines, border]) + "\n")

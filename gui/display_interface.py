from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class DisplayFrameSummary:
    frame_index: int
    detection_count: int
    output_path: Path | None


class DisplayClient(Protocol):
    def show_result(self, result) -> DisplayFrameSummary:
        print("DisplayClient.show_result(): show one pipeline result.")

    def show_stream(self, results) -> int:
        print("DisplayClient.show_stream(): show multiple pipeline results.")


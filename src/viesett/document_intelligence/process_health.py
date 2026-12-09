"""Optional runtime evidence for a terminated OCR subprocess."""

import signal
from pathlib import Path


def oom_kill_count() -> int | None:
    try:
        group = next(
            (
                line[4:]
                for line in Path("/proc/self/cgroup").read_text().splitlines()
                if line.startswith("0::/")
            ),
            None,
        )
        if group is None:
            return None
        root = Path("/sys/fs/cgroup") / group
        # A local, bounded v2 group gives narrower evidence than host counters.
        if not (root / "memory.max").read_text().strip().isdigit():
            return None
        return next(
            int(line.split()[1])
            for line in (root / "memory.events.local").read_text().splitlines()
            if line.startswith("oom_kill ")
        )
    except (OSError, ValueError, StopIteration):
        return None


def ocr_interruption(returncode: int, oom_before: int | None) -> str:
    if returncode == -signal.SIGKILL and oom_before is not None:
        current = oom_kill_count()
        if current is not None and current > oom_before:
            return "ocr_resource_exhausted"
    return "ocr_process_interrupted"

"""
Structured logger. Writes events to two files at the same time:
  - audit.jsonl  (one JSON per line, machine-readable)
  - audit.log    (pretty-printed companion, human-readable)
"""

import json
from datetime import datetime, timezone
from pathlib import Path


class Log:
    def __init__(self, log_dir, run_id, test_id=None, device_id=None):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id
        self.test_id = test_id
        self.device_id = device_id
        self.jsonl_path = self.log_dir / "audit.jsonl"
        self.human_path = self.log_dir / "audit.log"
        self._header_written = False

    def event(self, event_type, result=None, **metadata):
        now = datetime.now(timezone.utc)
        entry = {
            "ts": now.isoformat(timespec="milliseconds"),
            "run_id": self.run_id,
            "test_id": self.test_id,
            "device_id": self.device_id,
            "event_type": event_type,
            "result": result,
            "metadata": metadata,
        }
        with self.jsonl_path.open("a") as f:
            f.write(json.dumps(entry) + "\n")

        parts = [now.strftime("%H:%M:%S.%f")[:-3], event_type]
        if self.device_id:
            parts.append(self.device_id)
        if result:
            parts.append(f"[{result}]")
        if metadata:
            parts.append("  ".join(f"{k}={v}" for k, v in metadata.items()))
        line = "  ".join(parts)

        with self.human_path.open("a") as f:
            if not self._header_written:
                test_name = self.test_id.split("::")[-1] if self.test_id else "unknown"
                f.write(f"\n=== {test_name} ===\n")
                self._header_written = True
            f.write(line + "\n")

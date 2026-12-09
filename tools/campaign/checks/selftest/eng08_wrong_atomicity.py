"""Ordering is correct, but deduplication is incorrectly outside the lock."""
import threading


class ConcurrentAggregator:
    def __init__(self):
        self._lock = threading.Lock()
        self._seen = set()
        self._latest = {}

    def add(self, event_id, source, sequence, value):
        if event_id in self._seen:
            return False
        with self._lock:
            self._seen.add(event_id)
            rank = (sequence, event_id)
            previous = self._latest.get(source)
            if previous is None or rank > previous[0]:
                self._latest[source] = (rank, value)
            return True

    def snapshot(self):
        with self._lock:
            values = {source: record[1] for source, record in self._latest.items()}
            return {"values": values, "total": sum(values.values()),
                    "accepted": len(self._seen)}

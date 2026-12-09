"""The supplied defective implementation, retained as the negative control."""
import threading


class ConcurrentAggregator:
    def __init__(self):
        self._lock = threading.Lock()
        self._seen = set()
        self._values = {}

    def add(self, event_id, source, sequence, value):
        if event_id in self._seen:
            return False
        with self._lock:
            self._seen.add(event_id)
            self._values[source] = value
        return True

    def snapshot(self):
        with self._lock:
            values = dict(self._values)
            accepted = len(self._seen)
        return {"values": values, "total": sum(values.values()), "accepted": accepted}

import threading
import time
from collections import OrderedDict


class TTLCache:
    """Small thread-safe LRU cache whose entries expire after `ttl` seconds."""

    def __init__(self, max_items: int = 500, ttl: float = 3600):
        self.max_items = max_items
        self.ttl = ttl
        self._data: OrderedDict = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key):
        """Returns (hit, value). `hit` lets you cache None as a real value."""
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return False, None
            stamp, value = item
            if time.time() - stamp > self.ttl:
                del self._data[key]
                return False, None
            self._data.move_to_end(key)
            return True, value

    def set(self, key, value) -> None:
        with self._lock:
            self._data[key] = (time.time(), value)
            self._data.move_to_end(key)
            while len(self._data) > self.max_items:
                self._data.popitem(last=False)
                
cancelled_runs: set[str] = set()
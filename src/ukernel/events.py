"""In-process synchronous event bus. Exceptions propagate to publishers."""
from collections import defaultdict
from threading import RLock


class EventBus:
    def __init__(self): self._handlers=defaultdict(list); self._lock=RLock()
    def subscribe(self, topic, handler):
        with self._lock: self._handlers[topic].append(handler)
        def unsubscribe():
            with self._lock:
                if handler in self._handlers[topic]: self._handlers[topic].remove(handler)
        return unsubscribe
    def emit(self,topic,payload):
        with self._lock: handlers=tuple(self._handlers[topic])
        for handler in handlers: handler(payload)

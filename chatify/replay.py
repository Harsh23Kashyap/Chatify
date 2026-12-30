"""Short-lived mutation replies, private to one running app."""
import threading
import time
from concurrent.futures import Future

from .workspace import digest


ROUTES = {
    "/api/ask-stream", "/api/regenerate", "/api/branch",
    "/api/delete-turn", "/api/restore-turn",
    "/api/settings/build/save", "/api/settings/build/launch",
}


class ReplayCache:
    def __init__(self):
        self.lock = threading.Lock()
        self.entries = {}
        self.size = 0

    def reserve(self, key, body):
        fingerprint = digest(body)
        with self.lock:
            now = time.monotonic()
            for k, (_, reply, expires) in list(self.entries.items()):
                if expires <= now:
                    self.size -= len(reply.result()[1])
                    del self.entries[k]
            if key in self.entries:
                original, reply, _ = self.entries[key]
                if original != fingerprint:
                    raise ValueError("Request ID already used for different input")
                return reply, False
            # Never evict an unexpired response just to admit another write.
            if len(self.entries) >= 512 or self.size >= 16 * 1024 * 1024:
                raise ValueError("Too many recent requests. Try again in a moment.")
            reply = Future()
            self.entries[key] = fingerprint, reply, float("inf")
            return reply, True

    def finish(self, key, result):
        with self.lock:
            fingerprint, reply, _ = self.entries.pop(key)
            if result is not None:
                self.size += len(result[1])
                self.entries[key] = fingerprint, reply, time.monotonic() + 120
            reply.set_result(result)

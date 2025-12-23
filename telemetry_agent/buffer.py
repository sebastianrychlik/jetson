from collections import deque

class TelemetryBuffer:
    def __init__(self, size=20):
        self.buffer = deque(maxlen=size)

    def push(self, item):
        self.buffer.append(item)

    def flush(self):
        items = list(self.buffer)
        self.buffer.clear()
        return items

    def is_empty(self):
        return len(self.buffer) == 0


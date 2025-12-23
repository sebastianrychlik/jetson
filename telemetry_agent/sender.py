import requests

class TelemetrySender:
    def __init__(self, url, timeout=5):
        self.url = url
        self.timeout = timeout

    def send(self, payload):
        r = requests.post(
            self.url,
            json=payload,
            timeout=self.timeout
        )
        r.raise_for_status()


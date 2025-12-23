import socket
import time
from datetime import datetime, timezone
from typing import Optional

from tegrastats import tegrastats_stream
from buffer import TelemetryBuffer
from sender import TelemetrySender

# ---------------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------------

DEVICE_ID = socket.gethostname()
API_URL = "https://terra-scan-ai-bc3zsnc32a-ew.a.run.app/api/telemetry"
SEND_INTERVAL_SEC = 2

buffer = TelemetryBuffer(size=20)
sender = TelemetrySender(API_URL)

# ---------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------

def extract_gpu(stats: dict) -> float:
    raw = stats.get("gpu") or stats.get("gr3d")

    if isinstance(raw, dict):
        values = [v for v in raw.values() if isinstance(v, (int, float))]
        return max(values) if values else 0.0

    if isinstance(raw, (int, float)):
        return float(raw)

    return 0.0

def extract_ram(stats: dict) -> float:
    raw = stats.get("ram") or stats.get("mem")

    # Case 1: Jetson dict with percent
    if isinstance(raw, dict):
        if "percent" in raw:
            try:
                return float(raw["percent"])
            except Exception:
                return 0.0

        if "usedMb" in raw and "totalMb" in raw:
            try:
                used = float(raw["usedMb"])
                total = float(raw["totalMb"])
                if total > 0:
                    return (used / total) * 100.0
            except Exception:
                return 0.0

        if "used" in raw and "total" in raw:
            try:
                used = float(raw["used"])
                total = float(raw["total"])
                if total > 0:
                    return (used / total) * 100.0
            except Exception:
                return 0.0

    # Case 2: string "6123/15878MB"
    if isinstance(raw, str) and "/" in raw:
        try:
            cleaned = raw.replace("MB", "").replace("MiB", "")
            used, total = cleaned.split("/")
            used = float(used.strip())
            total = float(total.strip())
            if total > 0:
                return (used / total) * 100.0
        except Exception:
            return 0.0

    return 0.0


def status_from_metrics(temp: float) -> str:
    if temp > 80:
        return "ERROR"
    if temp > 70:
        return "WARNING"
    return "OK"


def extract_cpu(stats: dict) -> float:
    """
    CPU from tegrastats is per-core dict → return average usage
    """
    raw = stats.get("cpu")

    if isinstance(raw, dict):
        values = [v for v in raw.values() if isinstance(v, (int, float))]
        return sum(values) / len(values) if values else 0.0

    if isinstance(raw, (int, float)):
        return float(raw)

    return 0.0


def extract_temperature(stats: dict, last_valid: Optional[float]) -> Optional[float]:
    """
    Temperature is dict (CPU/GPU/SOC) → return max valid
    """
    raw = stats.get("temperature")

    if isinstance(raw, dict):
        values = [v for v in raw.values() if isinstance(v, (int, float)) and v > 0]
        if values:
            return max(values)

    if isinstance(raw, (int, float)) and raw > 0:
        return raw

    return last_valid

# ---------------------------------------------------------------------
# STATE
# ---------------------------------------------------------------------

last_valid_temp: Optional[float] = None

# ---------------------------------------------------------------------
# MAIN LOOP
# ---------------------------------------------------------------------

for stats in tegrastats_stream():
    if not stats:
        continue

    cpu = extract_cpu(stats)
    gpu = extract_gpu(stats)
    ram = extract_ram(stats)

    temp = extract_temperature(stats, last_valid_temp)
    if temp is None:
        continue

    last_valid_temp = temp
    status = status_from_metrics(temp)

    payload = {
        "deviceId": DEVICE_ID,
        "timestamp": (
            datetime.now(timezone.utc)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        ),
        "cpuUsage": round(cpu, 1),
        "gpuUsage": round(gpu, 1),
        "ramUsage": round(ram, 1),
        "temperature": round(temp, 1),
        "status": status
    }

    try:
        sender.send(payload)
        print(f"SENT 202 | {payload}")

        if not buffer.is_empty():
            for p in buffer.flush():
                sender.send(p)

    except Exception as e:
        print("SEND FAILED → buffering", e)
        buffer.push(payload)

    time.sleep(SEND_INTERVAL_SEC)


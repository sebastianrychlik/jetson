import requests
import psutil
import time
import subprocess
from datetime import datetime, timezone
import socket
import os
import json

# =========================
# CONFIG
# =========================
CLOUD_RUN_URL = "https://terra-scan-ai-582346595840.europe-west1.run.app/api/telemetry"
SEND_INTERVAL_SEC = 2

DEVICE_ID = socket.gethostname()  # np. jetson-orin-nano
TIMEOUT_SEC = 5

# =========================
# HELPERS
# =========================

def get_cpu_usage():
    return psutil.cpu_percent(interval=0.5)

def get_ram_usage():
    mem = psutil.virtual_memory()
    return mem.percent

def get_temperature():
    """
    Jetson CPU temp (fallback-safe)
    """
    try:
        with open("/sys/devices/virtual/thermal/thermal_zone0/temp") as f:
            return round(int(f.read()) / 1000.0, 1)
    except Exception:
        return None

def get_gpu_usage():
    """
    Best-effort GPU load via tegrastats (optional)
    """
    try:
        output = subprocess.check_output(
            ["tegrastats", "--interval", "1000", "--count", "1"],
            stderr=subprocess.DEVNULL
        ).decode("utf-8")

        for part in output.split():
            if part.startswith("GR3D_FREQ"):
                return float(part.split("@")[0].split(":")[1].replace("%", ""))
    except Exception:
        pass

    return None

def calculate_status(cpu, gpu, ram, temp):
    if temp and temp > 80:
        return "ERROR"
    if cpu > 95 or ram > 95 or (gpu and gpu > 95):
        return "ERROR"
    if temp and temp > 70:
        return "WARNING"
    if cpu > 85 or ram > 85 or (gpu and gpu > 85):
        return "WARNING"
    return "OK"

# =========================
# MAIN LOOP
# =========================

def send_telemetry():
    cpu = get_cpu_usage()
    ram = get_ram_usage()
    gpu = get_gpu_usage() or 0.0
    temp = get_temperature() or 0.0
    status = calculate_status(cpu, gpu, ram, temp)

    payload = {
        "deviceId": DEVICE_ID,
        "timestamp": datetime.utcnow().isoformat(timespec="milliseconds") + "Z",
        "cpuUsage": round(cpu, 1),
        "gpuUsage": round(gpu, 1),
        "ramUsage": round(ram, 1),
        "temperature": round(temp, 1),
        "status": status
    }

    try:
        response = requests.post(
            CLOUD_RUN_URL,
            json=payload,
            timeout=TIMEOUT_SEC
        )

        print(f"[{payload['timestamp']}] SENT {response.status_code} | {payload}")

    except Exception as e:
        print(f"[ERROR] Failed to send telemetry: {e}")

if __name__ == "__main__":
    print("======================================")
    print(" TerraScanAI Jetson Telemetry Agent")
    print(f" Device ID: {DEVICE_ID}")
    print(f" Target: {CLOUD_RUN_URL}")
    print("======================================")

    while True:
        send_telemetry()
        time.sleep(SEND_INTERVAL_SEC)


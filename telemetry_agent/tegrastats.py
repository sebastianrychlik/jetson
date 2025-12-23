import subprocess
import re

TEGRA_CMD = ["tegrastats", "--interval", "2000"]

def parse_tegrastats_line(line: str) -> dict:
    data = {}

    # RAM
    ram_match = re.search(r"RAM (\d+)/(\d+)MB", line)
    if ram_match:
        used, total = ram_match.groups()
        data["ram"] = {
            "usedMb": int(used),
            "totalMb": int(total),
            "percent": round(int(used) / int(total) * 100, 2)
        }

    # CPU cores
    cpu_match = re.findall(r"(\d+)%@\d+", line)
    if cpu_match:
        cores = [int(x) for x in cpu_match]
        data["cpu"] = {
            "cores": cores,
            "total": round(sum(cores) / len(cores), 2)
        }

    # GPU
    gpu_match = re.search(r"GR3D_FREQ (\d+)%", line)
    if gpu_match:
        data["gpu"] = {
            "usage": int(gpu_match.group(1))
        }

    # Temperatures
    temps = dict(re.findall(r"(\w+)@(\d+)C", line))
    if temps:
        data["temperature"] = {k.lower(): float(v) for k, v in temps.items()}

    # Power
    power_match = re.search(r"POM_5V_IN (\d+)", line)
    if power_match:
        data["power"] = {
            "milliwatts": int(power_match.group(1))
        }

    return data


def tegrastats_stream():
    proc = subprocess.Popen(
        TEGRA_CMD,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True
    )

    for line in proc.stdout:
        yield parse_tegrastats_line(line)


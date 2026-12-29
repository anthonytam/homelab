"""Read Bliss tablets over ADB and send one batch per minute to the site's Alloy."""

import concurrent.futures
import http.client
import ipaddress
import json
import os
import re
import signal
import subprocess
import time

import snappy
from remote_pb2 import WriteRequest

JOB = "bliss-tablets"


def targets(value):
    """Accept IPv4 addresses, optionally prefixed with a stable tablet name."""
    result = {}
    for entry in value.split(","):
        if not entry.strip():
            continue
        label, _, host = entry.strip().rpartition("=")
        address = str(ipaddress.IPv4Address(host.strip()))
        name = label.strip() or address
        if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", name):
            raise ValueError("Invalid tablet name")
        if name in result or address in result.values():
            raise ValueError("Duplicate tablet name or address")
        result[name] = address
    return result


# Drop log message bodies on the tablet, before output crosses the network.
READ = r"""
set -e
test "$(id -u)" = 2000 || { echo wrong_privilege; exit 1; }
test "$(getprop ro.product.model)" = "Cherry Trail CR" || { echo wrong_device; exit 1; }
test "$(getprop sys.boot_completed)" = 1 || { echo starting; exit 1; }
base=/sys/class/power_supply
b=$base/axp288_fuel_gauge
c=$base/axp288_charger
cat /proc/sys/kernel/random/boot_id /proc/uptime
head -1 /proc/stat
awk '/^MemAvailable:/{print $2}' /proc/meminfo
df -k /data | tail -1
cat /sys/fs/ext4/mmcblk1p9/errors_count /sys/class/backlight/intel_backlight/actual_brightness
if pidof io.homeassistant.companion.android.minimal >/dev/null; then echo 1; else echo 0; fi
cat "$c/online" "$c/constant_charge_voltage" "$c/health" "$b/health" "$b/status"
cat "$b/capacity" "$b/voltage_now" "$b/voltage_ocv" "$b/current_now" "$b/charge_full"
since=$(($(date +%s) - 180))
events=$(logcat -b events -d -v threadtime -v epoch -T "$since.000" am_anr:I am_crash:I '*:S' 2>/dev/null) || { echo logs_unavailable; exit 0; }
echo logs_ok
printf '%s\n' "$events" | awk '
    $1 ~ /^[0-9]+[.][0-9]+$/ && $5 ~ /^am_(crash|anr):?$/ {
        app="other"
        if (index($0,"io.homeassistant.companion.android.minimal")) app="home_assistant"
        else if (index($0,"com.android.systemui")) app="system_ui"
        sub(/:$/, "", $5)
        print $1, $5, app
    }'
"""


def status(value):
    return re.sub("[^a-z0-9]+", "_", value.lower()).strip("_")[:40] or "unknown"


def parse(lines, old):
    (
        boot,
        uptime,
        cpu,
        mem,
        disk,
        errors,
        light,
        ha,
        online,
        target,
        charger,
        health,
        state,
        level,
        volts,
        ocv,
        amps,
        full,
        logs,
    ) = lines[:19]
    total, available = (int(disk.split()[i]) * 1024 for i in (1, 3))
    ticks = list(map(int, cpu.split()[1:9]))
    current = {"boot": boot, "ticks": sum(ticks), "idle": ticks[3] + ticks[4]}
    metrics = {
        "uptime_seconds": float(uptime.split()[0]),
        "memory_available_bytes": int(mem) * 1024,
        "data_size_bytes": total,
        "data_available_bytes": available,
        "ext4_errors_total": int(errors),
        "backlight_level": int(light),
        "home_assistant_running": int(ha),
        "external_power": int(online),
        "charge_target_volts": int(target) / 1e6,
        "battery_percent": int(level),
        "battery_volts": int(volts) / 1e6,
        "battery_open_circuit_volts": int(ocv) / 1e6,
        "battery_amperes": int(amps) / 1e6,
        "battery_full_coulombs": int(full) * 3600 / 1e6,
        "logs_readable": int(logs == "logs_ok"),
    }
    same_boot = old.get("boot") == boot
    if same_boot:
        elapsed = current["ticks"] - old["ticks"]
        idle = current["idle"] - old["idle"]
        if 0 <= idle <= elapsed and elapsed:
            metrics["cpu_busy_ratio"] = round(1 - idle / elapsed, 6)
    states = {
        "battery_health": status(health),
        "charger_health": status(charger),
        "battery_status": status(state),
        "external_power": int(online),
        "home_assistant_running": int(ha),
        "ext4_errors": int(errors),
        "logs_readable": metrics["logs_readable"],
        "charge_target_volts": metrics["charge_target_volts"],
    }
    changes = []
    if not same_boot:
        changes.append({"event": "reboot" if old.get("boot") else "first_seen", **states})
    else:
        for key, value in states.items():
            if old["states"].get(key) != value:
                changes.append({"event": key + "_changed", "previous": old["states"][key], "value": value})
    seen = old.get("seen", []) if same_boot else []
    for item in lines[19:]:
        if not re.fullmatch(r"[0-9]+\.[0-9]+ am_(anr|crash) (other|home_assistant|system_ui)", item):
            continue
        if item not in seen:
            stamp, tag, app = item.split()
            changes.append({"event": tag, "app": app, "device_time": float(stamp)})
            seen.append(item)
    current.update(seen=seen[-256:], states=states)
    return metrics, current, changes


def poll(address):
    serial = address + ":5555"
    try:
        subprocess.run(["adb", "connect", serial], timeout=5, capture_output=True, check=False)
        result = subprocess.run(
            ["adb", "-s", serial, "shell", "-T", "sh"],
            input=READ,
            text=True,
            timeout=10,
            capture_output=True,
            check=False,
        )
        if result.returncode:
            reason = result.stdout.strip()
            return reason if reason in (
                "wrong_privilege",
                "wrong_device",
                "starting",
            ) else "unreachable", []
        return "ok", result.stdout.splitlines()
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        return "unreachable", []


def sample(batch, metric, value, timestamp, **labels):
    series = batch.timeseries.add()
    for key, text in sorted({"__name__": "tablet_" + metric, "job": JOB, **labels}.items()):
        series.labels.add(name=key, value=text)
    series.samples.add(value=value, timestamp=timestamp)


def post(port, path, data, headers):
    # A short retry for transient outages. Alloy owns the downstream queue.
    for attempt in range(2):
        conn = http.client.HTTPConnection("alloy", port, timeout=5)
        try:
            conn.request("POST", path, body=data, headers={"User-Agent": "tablet-scraper/1.0", **headers})
            response = conn.getresponse()
            if 200 <= response.status < 300:
                return
            error = f"HTTP {response.status}"
            if response.status < 500 and response.status != 429:
                break
        except (OSError, http.client.HTTPException) as exc:
            error = type(exc).__name__
        finally:
            conn.close()
        if not attempt:
            time.sleep(1)
    print(f"Alloy {path} failed ({error}), dropping batch")


def scrape(hosts, state):
    batch = WriteRequest()
    streams = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        readings = list(pool.map(poll, hosts.values()))
    now = time.time_ns()
    timestamp = now // 1_000_000
    for name, (result, lines) in zip(hosts, readings):
        old = state.get(name, {})
        changes = []
        if result == "ok":
            try:
                metrics, current, changes = parse(lines, old)
            except (ValueError, IndexError):
                result = "invalid_sample"
            else:
                state[name] = current
                for key, value in metrics.items():
                    sample(batch, key, value, timestamp, tablet=name)
                for key in ("battery_health", "charger_health", "battery_status"):
                    value = current["states"][key]
                    prior = old.get("states", {}).get(key)
                    # Pushed series keep their last value until Prometheus expires them.
                    if prior and prior != value:
                        sample(batch, key + "_info", 0, timestamp, tablet=name, state=prior)
                    sample(batch, key + "_info", 1, timestamp, tablet=name, state=value)
        sample(batch, "up", int(result == "ok"), timestamp, tablet=name)
        if old.get("result") != result:
            print(f"{name} {result}")
            changes.append({"event": "poll_status", "value": result})
        state.setdefault(name, {})["result"] = result
        for event in changes:
            streams.append(
                {
                    "stream": {"job": JOB, "tablet": name, "event": event["event"]},
                    "values": [[str(now + len(streams)), json.dumps(event)]],
                }
            )

    sample(batch, "collector_timestamp_seconds", now / 1e9, timestamp)
    post(
        9999,
        "/api/v1/metrics/write",
        snappy.compress(batch.SerializeToString()),
        {
            "Content-Type": "application/x-protobuf",
            "Content-Encoding": "snappy",
            "X-Prometheus-Remote-Write-Version": "0.1.0",
        },
    )
    if streams:
        post(
            3100,
            "/loki/api/v1/push",
            json.dumps({"streams": streams}).encode(),
            {"Content-Type": "application/json"},
        )


def main():
    hosts = targets(os.getenv("TABLET_IPS", ""))
    if not hosts:
        print("TABLET_IPS is empty. Set it and recreate the service to start polling.")
        signal.pause()
        return
    subprocess.run(["adb", "start-server"], check=True, timeout=15)
    state = {}
    while True:
        start = time.monotonic()
        scrape(hosts, state)
        time.sleep(max(1, 60 - (time.monotonic() - start)))


if __name__ == "__main__":
    main()

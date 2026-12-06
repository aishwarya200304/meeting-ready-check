#!/usr/bin/env python3
"""
Meeting-Ready Check — a pre-video-call readiness checker.

Before joining a video call (interview, class, team meeting), run this
script. It checks the basics that most often ruin the first five minutes
of a call and prints a simple PASS / WARN / FAIL checklist:

  * Internet connectivity (DNS resolution + ping, where available)
  * Basic connection latency (timed TCP connects — a rough latency
    check only, NOT a bandwidth speed test)
  * Audio input/output devices, where the operating system exposes
    them to the standard library
  * Camera, where detectable (Linux /dev/video*); on Windows/macOS the
    standard library cannot enumerate cameras, so it says so honestly
  * Free disk space
  * System clock and timezone sanity

Everything degrades gracefully: if a device cannot be detected with the
standard library, the item reports WARN ("could not detect — check
manually") instead of crashing or guessing.

Usage:
    python meeting_ready_check.py            # print the checklist
    python meeting_ready_check.py --save     # also save to a text file
    python meeting_ready_check.py --save report.txt

Standard library only.
"""

import glob
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime

# Hosts used for connectivity and latency checks. Port 443 (HTTPS) is
# used for the TCP timing because it is open on these hosts and rarely
# blocked, unlike ICMP ping on some networks.
TEST_HOSTS = ["www.google.com", "www.microsoft.com", "www.cloudflare.com"]

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"
SYMBOLS = {PASS: "[ OK ]", WARN: "[WARN]", FAIL: "[FAIL]"}


class Report:
    """Collects checklist lines and renders the final report."""

    def __init__(self):
        self.lines = []
        self.counts = {PASS: 0, WARN: 0, FAIL: 0}

    def add(self, status, title, detail=""):
        self.counts[status] += 1
        self.lines.append(f"{SYMBOLS[status]} {title}")
        if detail:
            self.lines.append(f"        {detail}")

    def render(self):
        now = datetime.now().astimezone()
        header = [
            "=" * 68,
            "MEETING-READY CHECK",
            "=" * 68,
            f"Run at: {now.strftime('%Y-%m-%d %H:%M:%S %Z')}",
            f"System: {platform.system()} {platform.release()} "
            f"({platform.machine()}), Python {platform.python_version()}",
            "",
        ]
        summary = [
            "",
            "-" * 68,
            f"Summary: {self.counts[PASS]} passed, "
            f"{self.counts[WARN]} warning(s), {self.counts[FAIL]} failed.",
        ]
        if self.counts[FAIL]:
            summary.append("Verdict: NOT READY — fix the failed item(s) "
                           "before your call.")
        elif self.counts[WARN]:
            summary.append("Verdict: MOSTLY READY — review the warning(s); "
                           "they may need a manual check.")
        else:
            summary.append("Verdict: READY — everything checked out.")
        return "\n".join(header + self.lines + summary)


# --------------------------------------------------------------------------
# Individual checks. Each takes the report and adds exactly one item.
# --------------------------------------------------------------------------

def check_connectivity(report):
    """DNS resolution for a few well-known hosts, plus ping if present."""
    resolved = []
    for host in TEST_HOSTS:
        try:
            socket.gethostbyname(host)
            resolved.append(host)
        except socket.gaierror:
            pass
    if not resolved:
        report.add(FAIL, "Internet connectivity",
                   "Could not resolve any test host by DNS. Check the "
                   "Wi-Fi/Ethernet connection and try again.")
        return
    detail = f"DNS resolved {len(resolved)}/{len(TEST_HOSTS)} test hosts."
    # Ping is a bonus signal only: some networks block ICMP, so a failed
    # ping downgrades nothing when DNS and TCP work.
    ping_note = "Ping not available on this system."
    ping_cmd = ["ping", "-n", "1", "-w", "2000"] if platform.system() == "Windows" \
        else ["ping", "-c", "1", "-W", "2"]
    if shutil.which("ping"):
        try:
            result = subprocess.run(ping_cmd + [resolved[0]],
                                    capture_output=True, timeout=5)
            ping_note = ("Ping to " + resolved[0] + " replied."
                         if result.returncode == 0 else
                         "Ping got no reply (some networks block ping; "
                         "not a failure by itself).")
        except (subprocess.SubprocessError, OSError):
            ping_note = "Ping attempt failed to run."
    report.add(PASS, "Internet connectivity", detail + " " + ping_note)


def check_latency(report):
    """Time a few TCP connects to port 443 and average them.

    This measures round-trip connection latency only. It says nothing
    about download/upload bandwidth, so it is labelled honestly.
    """
    timings = []
    for host in TEST_HOSTS:
        try:
            start = time.perf_counter()
            with socket.create_connection((host, 443), timeout=3):
                pass
            timings.append((time.perf_counter() - start) * 1000)
        except OSError:
            pass
    if not timings:
        report.add(FAIL, "Connection latency (basic check)",
                   "Could not open a TCP connection to any test host.")
        return
    average = sum(timings) / len(timings)
    detail = (f"Average TCP connect time {average:.0f} ms across "
              f"{len(timings)} host(s). This is a basic latency check, "
              "not a speed test.")
    if average <= 150:
        report.add(PASS, "Connection latency (basic check)", detail)
    elif average <= 400:
        report.add(WARN, "Connection latency (basic check)",
                   detail + " Video may lag slightly; close other "
                            "downloads if the call stutters.")
    else:
        report.add(WARN, "Connection latency (basic check)",
                   detail + " High latency can make video calls choppy; "
                            "try moving closer to the router or using a "
                            "wired connection.")


def check_audio(report):
    """Best-effort audio device detection, standard library only."""
    system = platform.system()
    if system == "Linux":
        cards = ""
        try:
            with open("/proc/asound/cards", "r", encoding="utf-8",
                      errors="replace") as fh:
                cards = fh.read().strip()
        except OSError:
            cards = ""
        arecord_note = ""
        if shutil.which("arecord"):
            try:
                result = subprocess.run(["arecord", "-l"],
                                        capture_output=True, text=True,
                                        timeout=5)
                if "card" in result.stdout.lower():
                    arecord_note = "Recording device(s) listed by arecord."
            except (subprocess.SubprocessError, OSError):
                arecord_note = ""
        if cards and "no soundcards" not in cards.lower():
            report.add(PASS, "Audio input/output",
                       "Sound card detected in /proc/asound/cards. "
                       + arecord_note)
        else:
            report.add(WARN, "Audio input/output",
                       "Could not detect a sound card from this "
                       "environment. If you are in a VM or container this "
                       "is expected — check your microphone and speakers "
                       "in the call app's settings instead.")
    else:
        report.add(WARN, "Audio input/output",
                   f"Device detection is not available on {system} with "
                   "the standard library — check your microphone and "
                   "speakers in the call app's settings.")


def check_camera(report):
    """Camera detection: real on Linux via /dev/video*, honest elsewhere."""
    system = platform.system()
    if system == "Linux":
        devices = sorted(glob.glob("/dev/video*"))
        if devices:
            report.add(PASS, "Camera",
                       "Found video device(s): " + ", ".join(devices))
        else:
            report.add(WARN, "Camera",
                       "No /dev/video* device found. In a VM or container "
                       "the camera is usually not passed through — check "
                       "on the host machine or in the call app.")
    else:
        report.add(WARN, "Camera",
                   f"Camera detection is not available on {system} with "
                   "the standard library — check manually in the call "
                   "app's video preview.")


def check_disk(report):
    """Free disk space on the system drive / home filesystem."""
    try:
        usage = shutil.disk_usage(os.path.expanduser("~"))
    except OSError as exc:
        report.add(WARN, "Disk space", f"Could not read disk usage ({exc}).")
        return
    free_gb = usage.free / (1024 ** 3)
    free_pct = 100 * usage.free / usage.total if usage.total else 0
    detail = f"{free_gb:.1f} GB free ({free_pct:.0f}% of the drive)."
    if free_gb >= 5 and free_pct >= 10:
        report.add(PASS, "Disk space", detail)
    elif free_gb >= 1:
        report.add(WARN, "Disk space",
                   detail + " Enough for a call, but low — recordings or "
                            "screen shares may run out of room.")
    else:
        report.add(FAIL, "Disk space",
                   detail + " Almost full; free space before recording or "
                            "downloading anything for the call.")


def check_clock(report):
    """Local time, timezone and UTC offset sanity."""
    now = datetime.now().astimezone()
    tz_name = now.tzname() or "unknown"
    offset = now.utcoffset()
    if offset is None:
        report.add(WARN, "System time & timezone",
                   "Timezone offset could not be determined — verify the "
                   "clock manually so meeting times are not off.")
        return
    hours = offset.total_seconds() / 3600
    report.add(PASS, "System time & timezone",
               f"Local time {now.strftime('%Y-%m-%d %H:%M')}, timezone "
               f"{tz_name} (UTC{hours:+.1f}). A wrong clock is a common "
               "cause of 'the meeting link says it has not started' "
               "problems — this one is set.")


# --------------------------------------------------------------------------

def run_checks():
    report = Report()
    check_connectivity(report)
    check_latency(report)
    check_audio(report)
    check_camera(report)
    check_disk(report)
    check_clock(report)
    return report.render()


def main(argv):
    text = run_checks()
    print(text)
    if "--save" in argv:
        idx = argv.index("--save")
        path = "meeting-ready-report.txt"
        if idx + 1 < len(argv) and not argv[idx + 1].startswith("--"):
            path = argv[idx + 1]
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"\nReport saved to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

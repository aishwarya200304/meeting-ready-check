# Meeting-Ready Check

A pre-video-call readiness checker: run it before an interview, class or
team meeting and get a simple PASS / WARN / FAIL checklist of the things
that most often ruin the first five minutes of a call.

## The real-world problem

"Can you hear me?", "my camera isn't working", "the link says the meeting
hasn't started" — these are among the most common support moments in
remote work, and they usually happen live, in front of other people. A
two-minute check beforehand prevents most of them. IT support staff
routinely walk users through exactly these items; this script automates
that walkthrough.

## What it checks

| Check | How |
|---|---|
| Internet connectivity | DNS resolution of several well-known hosts, plus a ping where the `ping` tool is available (bonus signal only — some networks block ping) |
| Connection latency | Times a few TCP connects to port 443 and averages them. **A basic latency check, not a bandwidth speed test** — it is labelled that way in the output |
| Audio input/output | On Linux, reads `/proc/asound/cards` (and `arecord -l` if present). Elsewhere, honestly reports that the standard library cannot detect devices |
| Camera | On Linux, looks for `/dev/video*`. On Windows/macOS the standard library cannot enumerate cameras, so it says "check manually" rather than guessing |
| Disk space | Free space on the home drive, with thresholds for "fine / low / almost full" |
| System time & timezone | Local time, timezone name and UTC offset — a wrong clock is a classic cause of "the meeting link says it has not started" |

Anything that cannot be detected degrades to a **WARN — could not detect,
check manually** instead of crashing or pretending to pass.

## How to run

Python 3, standard library only — nothing to install.

```bash
python3 meeting_ready_check.py            # print the checklist
python3 meeting_ready_check.py --save     # also save meeting-ready-report.txt
python3 meeting_ready_check.py --save my-report.txt
```

## Sample output

From an actual run in a Linux virtual machine (`sample-report.txt`) —
note the honest warnings: a VM has no sound card or camera passed
through, so those items say so instead of failing:

```
[ OK ] Internet connectivity
        DNS resolved 3/3 test hosts. ...
[ OK ] Connection latency (basic check)
        Average TCP connect time 1 ms across 3 host(s). This is a
        basic latency check, not a speed test.
[WARN] Audio input/output
        Could not detect a sound card from this environment. ...
[WARN] Camera
        No /dev/video* device found. ...
[ OK ] Disk space
        147.9 GB free (99% of the drive).
[ OK ] System time & timezone
        ...

Summary: 4 passed, 2 warning(s), 0 failed.
Verdict: MOSTLY READY — review the warning(s); they may need a manual check.
```

On a typical home laptop, the audio and camera items are the ones that
matter — run it there for the full checklist.

## Files

| File | Purpose |
|---|---|
| `meeting_ready_check.py` | The checker |
| `sample-report.txt` | Real output from a run in a Linux VM |

## Honest limitations

Device detection with the Python standard library only is deliberately
limited: full camera/microphone enumeration needs OS-specific APIs or
third-party tools, which this project avoids on purpose. The latency
check measures connection round-trips only and says nothing about
download/upload speed.

## Skills shown

Python (sockets, subprocess, filesystem checks), and IT troubleshooting —
the checks mirror the first questions a support technician asks before a
video call.

## About

A personal portfolio project by Aishwarya Pawar, built to practise Python
and turn everyday help-desk troubleshooting steps into a reusable tool.

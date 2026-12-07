import csv
import hashlib
import json
import os
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Tbilisi")
TOPIC = os.environ.get("NTFY_TOPIC", "")


def send(title, message, tag=""):
    if not TOPIC:
        print("No topic set.")
        return
    headers = {"Title": title}
    if tag:
        headers["Tags"] = tag
    req = urllib.request.Request(
        "https://ntfy.sh/" + TOPIC,
        data=message.encode("utf-8"),
        headers=headers,
    )
    urllib.request.urlopen(req, timeout=20)
    print("Sent:", title, "-", message)


def already_sent(tag):
    try:
        url = f"https://ntfy.sh/{TOPIC}/json?poll=1&since=20m"
        with urllib.request.urlopen(url, timeout=20) as r:
            for line in r.read().decode("utf-8").splitlines():
                if line.strip():
                    d = json.loads(line)
                    if d.get("event") == "message" and tag in (d.get("tags") or []):
                        return True
    except Exception as e:
        print("Could not check history:", e)
    return False


def to_minutes(t):
    h, m = t.strip().split(":")
    return int(h) * 60 + int(m)


def load_rows():
    try:
        with open("schedule.csv", newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except Exception as e:
        print("Could not read schedule:", e)
        return []


def main():
    now = datetime.now(TZ)
    today = now.strftime("%A").lower()
    now_min = now.hour * 60 + now.minute
    rows = load_rows()
    todays = [r for r in rows if (r.get("day") or "").strip().lower() == today]

    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        msg = "It works! Your class reminders are connected.\n"
        msg += f"Time now: {now.strftime('%A %H:%M')}\n"
        msg += f"Classes in schedule: {len(rows)}\n"
        msg += f"Classes today: {len(todays)}"
        if todays:
            msg += "\nFirst: " + todays[0].get("start", "?") + " " + todays[0].get("class", "?")
        send("Test", msg)
        return

    print("Now:", now.strftime("%A %H:%M"), "| classes:", len(rows), "| today:", len(todays))

    for r in todays:
        if not (r.get("start") or "").strip():
            continue
        until = to_minutes(r["start"]) - now_min
        print("Class", r.get("start"), r.get("class"), "in", until, "min")
        if not (2 <= until <= 8):
            continue

        key = f"{today}{r['start']}{r.get('room')}{r.get('batch')}{r.get('group')}"
        tag = "c" + hashlib.md5(key.encode("utf-8")).hexdigest()[:8]
        if already_sent(tag):
            continue

        parts = [r["class"].strip()]
        if (r.get("room") or "").strip():
            parts.append("Room " + r["room"].strip())
        if (r.get("batch") or "").strip():
            parts.append("Batch " + r["batch"].strip())
        if (r.get("group") or "").strip():
            parts.append("Group " + r["group"].strip())
        send("Class soon", ", ".join(parts) + f". Starts in {until} min.", tag)


main()

"""Release slots for scheduled Shorts (YouTube publishAt).

  python3 upload/slots.py next <markers_dir>        -> next free slot, RFC3339 UTC
  python3 upload/slots.py due <markers_dir>          -> "<marker_path> <video_id>" per scheduled Short
                                                        that is live now and has no comment yet
Marker format: "<time Z> <shorts url>[ scheduled][ commented]". <time> is the publish time.
Slot hours, timezone and daily cap come from the channel config (slots.*, series.<name>.slot_hours); DST-safe.
"""
import datetime as dt, glob, os, re, sys, zoneinfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from channels.load import CFG

_S = CFG["slots"]
NY = zoneinfo.ZoneInfo(_S["timezone"])  # the channel's slot timezone (name kept from the first channel)
SLOT_HOURS = [int(h) for h in os.environ.get("SLOT_HOURS", ",".join(str(h) for h in _S["hours"])).split(",")]
CAP = int(os.environ.get("DAILY_CAP", str(_S["daily_cap"])))
LEAD = dt.timedelta(minutes=_S["lead_minutes"])  # never schedule closer than this to now


def markers(d):
    out = []
    for f in glob.glob(os.path.join(d, "*.txt")):
        parts = open(f).read().split()
        if not parts: continue
        try:
            t = dt.datetime.fromisoformat(parts[0].replace("Z", "+00:00"))
        except ValueError:
            continue
        if "parked" in parts: continue  # parked (private, unscheduled) Shorts don't hold a slot
        out.append((f, t, parts))
    return out


SERIES_HOURS = {name: s["slot_hours"] for name, s in CFG["series"].items()}  # channel timezone; one Short per series per day


def next_slot(d, now=None, series=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    ms = markers(d)
    if series:
        hours = SERIES_HOURS[series]
        taken = {t.astimezone(NY).replace(second=0, microsecond=0) for _, t, _ in ms}
        day = now.astimezone(NY).date()
        for _ in range(90):
            for h in hours:
                slot = dt.datetime(day.year, day.month, day.day, h, tzinfo=NY)
                if slot.astimezone(dt.timezone.utc) < now + LEAD or slot in taken: continue
                return slot.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            day += dt.timedelta(days=1)
        sys.exit("no slot in 90 days")
    taken = {t.astimezone(NY).replace(second=0, microsecond=0) for _, t, _ in ms}
    per_day = {}
    for _, t, _ in ms:
        day = t.astimezone(NY).date(); per_day[day] = per_day.get(day, 0) + 1
    day = now.astimezone(NY).date()
    for _ in range(60):
        for h in SLOT_HOURS:
            slot = dt.datetime(day.year, day.month, day.day, h, tzinfo=NY)
            if slot.astimezone(dt.timezone.utc) < now + LEAD: continue
            if slot in taken or per_day.get(day, 0) >= CAP: continue
            return slot.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        day += dt.timedelta(days=1)
    sys.exit("no slot in 60 days")


def due(d, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    for f, t, parts in markers(d):
        if "scheduled" in parts and "commented" not in parts and t <= now:
            m = re.search(r"shorts/([A-Za-z0-9_-]+)", " ".join(parts))
            if m: print(f, m.group(1))


if __name__ == "__main__":
    cmd, d = sys.argv[1], sys.argv[2]
    series = sys.argv[3] if len(sys.argv) > 3 else None
    print(next_slot(d, series=series)) if cmd == "next" else due(d)

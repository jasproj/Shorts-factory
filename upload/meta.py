"""Per-Short upload metadata, computed from the script queue + the channel config.

  python3 upload/meta.py field <sid> <key>     raw script field ('' if absent)
  python3 upload/meta.py series <sid>          script series, or the channel's default series
  python3 upload/meta.py book-url <sid>        script book_url, or the channel's tracked landing link
  python3 upload/meta.py title <sid>
  python3 upload/meta.py tags <sid>            comma-separated
  python3 upload/meta.py description <sid> [YYYY-MM-DD]
  python3 upload/meta.py all <sid> [YYYY-MM-DD]   JSON of everything above (dry-run / diffing)
"""
import datetime, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from channels.load import CFG, series as series_cfg
import hashtags


def script(sid):
    hits = [x for x in json.load(open(CFG["paths"]["scripts"])) if x["id"] == sid]
    return hits[0] if hits else None


def field(sid, key):
    s = script(sid)
    return s.get(key, "") if s else ""


def series(sid):
    return str(field(sid, "series")) or CFG["default_series"]


def book_url(sid):
    return str(field(sid, "book_url")) or CFG["links"]["book_url_template"].replace("{sid}", sid)


def title(sid):
    s, m = script(sid), CFG["metadata"]
    h = s.get("hook", "").replace("|", " ").strip()
    t = h if h else s["vo"].split(".")[0]
    return t[:m["title_max"]] + m["title_suffix"].replace("{place}", series_cfg(series(sid))["place"])


def tags(sid):
    s, m = script(sid), CFG["metadata"]
    if s.get("hashtags"):
        return ",".join([",".join(h.lstrip("#") for h in s.get("hashtags", [])), series_cfg(series(sid))["place"].lower()] + m["tags_extra"])
    return ",".join(m["default_tags"])


def description(sid, day=None):
    day = day or datetime.date.today().isoformat()
    fill = {"{book_url}": book_url(sid), "{hashtags}": " ".join(hashtags.pick(sid, day))}
    out = "\n\n".join(CFG["metadata"]["description"])
    for k, v in fill.items():
        out = out.replace(k, v)
    return out


if __name__ == "__main__":
    cmd, sid = sys.argv[1], sys.argv[2]
    rest = sys.argv[3:]
    if cmd == "field": print(field(sid, rest[0]))
    elif cmd == "series": print(series(sid))
    elif cmd == "book-url": print(book_url(sid))
    elif cmd == "title": print(title(sid))
    elif cmd == "tags": print(tags(sid))
    elif cmd == "description": print(description(sid, *rest[:1]))
    elif cmd == "all":
        print(json.dumps({"series": series(sid), "book_url": book_url(sid), "title": title(sid), "tags": tags(sid),
                          "description": description(sid, *rest[:1])}, indent=1, ensure_ascii=False))
    else: sys.exit(__doc__)

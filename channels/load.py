"""Channel config loader. One channel = channels/<id>/channel.json (schema: channels/README.md).

The active channel is the CHANNEL env var; unset or empty means "wander-pr".

  from channels.load import CFG, get, series, secret, repo_path

  python3 channels/load.py get voice.voice_id        # print one value (lists comma-joined)
  python3 channels/load.py render-env nz             # shell exports for render_final.py (CTA_TEXT, CTA_SUB, MUSIC, PLACE)
  python3 channels/load.py dump                      # whole resolved config as sorted JSON

Secrets are never stored here: the config only names the env var / GitHub secret that holds each one.
"""
import json, os, shlex, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CHANNEL = "wander-pr"


def channel_id():
    return os.environ.get("CHANNEL", "").strip() or DEFAULT_CHANNEL


def load(name=None):
    name = name or channel_id()
    path = os.path.join(ROOT, "channels", name, "channel.json")
    if not os.path.exists(path):
        sys.exit(f"[channel] unknown channel '{name}': no {path}")
    cfg = json.load(open(path, encoding="utf-8"))
    if cfg.get("id") != name:
        sys.exit(f"[channel] {path} has id '{cfg.get('id')}', expected '{name}'")
    return cfg


CFG = load()


def get(dotted, cfg=None):
    """get("voice.voice_id") -> value. A missing key is an error, never a silent default."""
    cur = CFG if cfg is None else cfg
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            sys.exit(f"[channel] '{dotted}' is not set for channel '{channel_id()}'")
        cur = cur[part]
    return cur


def series(name=None, cfg=None):
    """Per-series settings. No name, or a name the channel doesn't define, gives the default series."""
    cfg = CFG if cfg is None else cfg
    table = cfg["series"]
    return table.get(name or cfg["default_series"], table[cfg["default_series"]])


def secret_name(key, cfg=None):
    return get(f"secrets.{key}", cfg)


def secret(key, cfg=None):
    """Value of the secret from the environment (KeyError if the workflow didn't pass it)."""
    return os.environ[secret_name(key, cfg)]


def repo_path(rel):
    return os.path.join(ROOT, rel)


def render_env(series_name):
    s = series(series_name)
    return {"CTA_TEXT": s["cta_text"], "CTA_SUB": s["cta_sub"], "MUSIC": s["music"], "PLACE": s["place"]}


def _show(v):
    if isinstance(v, list):
        return ",".join(str(x) for x in v)
    if isinstance(v, (dict, bool)) or v is None:
        return json.dumps(v, ensure_ascii=False)
    return str(v)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "dump"
    if cmd == "get":
        print(_show(get(sys.argv[2])))
    elif cmd == "render-env":
        env = render_env(sys.argv[2] if len(sys.argv) > 2 else None)
        print("export " + " ".join(f"{k}={shlex.quote(v)}" for k, v in env.items()))
    elif cmd == "dump":
        print(json.dumps(CFG, indent=1, sort_keys=True, ensure_ascii=False))
    else:
        sys.exit("usage: load.py get <dotted.key> | render-env [series] | dump")

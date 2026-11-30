"""Print the paid clip library (every generated shot + its prompt) for picking "reuse" refs.

  python3 clips/library.py            # markdown table to stdout
"""
import glob, json, os
here = os.path.dirname(__file__)
print("| ref | prompt |\n|---|---|")
for f in sorted(glob.glob(os.path.join(here, "shots", "*.json"))):
    spec = json.load(open(f))
    for sh in spec["shots"]:
        if "reuse" in sh: continue
        print(f"| `{spec['id']}/{sh['id']}` | {sh['prompt']} |")

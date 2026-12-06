import json, os, re, urllib.request
from datetime import datetime

def api(path):
    req = urllib.request.Request("https://api.github.com/repos/%s/%s" % (os.environ["REPO"], path),
        headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                 "Accept": "application/vnd.github+json", "User-Agent": "post-update"})
    return json.load(urllib.request.urlopen(req))

ev = json.load(open(os.environ["GITHUB_EVENT_PATH"]))
rel = ev.get("release") or api("releases/latest")
tag = rel.get("tag_name") or ""
title = (rel.get("name") or tag or "New update").strip()

# previous version (the release published before this one)
prev = ""
try:
    older = [r for r in api("releases?per_page=20") if not r.get("draft") and r.get("tag_name") != tag
             and (r.get("published_at") or "") < (rel.get("published_at") or "~")]
    if older:
        prev = max(older, key=lambda r: r.get("published_at") or "").get("tag_name", "")
except Exception:
    pass

# split the notes into one change per bullet. (2026-12-06) Headings in the notes sort the bullets into sections:
# "## New", "## Changed", "## Removed", "## Fixed" (no heading: New, and lines starting "Fix" go to Fixed, as before)
SECTIONS = [("new", "\u2728 **New & improved**"), ("changed", "\U0001F501 **Changed**"),
            ("removed", "\U0001F5D1\uFE0F **Removed**"), ("fixed", "\U0001F6E0\uFE0F **Fixes**")]
def section_of(h):
    h = h.lower()
    if "remov" in h: return "removed"
    if "fix" in h or "bug" in h: return "fixed"
    if "chang" in h or "mov" in h: return "changed"
    return "new"
text = (rel.get("body") or "").replace("\r", "")
items = []   # (section, text)
cur = None
for line in text.split("\n"):
    raw = line.strip()
    if raw.startswith("#"):
        cur = section_of(raw.lstrip("#").strip())
        continue
    line = re.sub(r"^\s*([-*\u2022]|\d+[.)])\s+", "", line).strip()
    if not line:
        continue
    for part in re.split(r"(?<=;)\s+|(?<=\.)\s+(?=[A-Z])", line):
        part = part.strip().rstrip(";").strip()
        if part.endswith(".") and not part.endswith(".."):
            part = part[:-1]
        if part:
            sec = cur or ("fixed" if re.match(r"(?i)^(fix|fixed|fixes|bug)\b", part) else "new")
            items.append((sec, part[0].upper() + part[1:]))

def fmt(s):
    m = re.match(r"^([A-Z][\w+&' -]{1,24}):\s+(.+)$", s)
    return "**%s** \u2014 %s" % (m.group(1), m.group(2)) if m else s

parts = []
for key, head in SECTIONS:
    rows = [t for sec, t in items if sec == key]
    if rows:
        parts.append(head + "\n" + "\n".join("\u2022 " + fmt(i) for i in rows))
desc = "\n\n".join(parts) or "Small improvements and fixes."
if len(desc) > 3900:
    desc = desc[:3900] + "\n\u2026"

fields = [{"name": "Version", "value": "`%s`" % (tag or title), "inline": True}]
if prev:
    fields.append({"name": "Previous", "value": "`%s`" % prev, "inline": True})
zips = [a for a in rel.get("assets", []) if a.get("name", "").endswith(".zip")]
if zips:
    fields.append({"name": "Download size", "value": "%.1f MB" % (zips[0]["size"] / 1048576.0), "inline": True})
when = rel.get("published_at") or rel.get("created_at")
if when:
    ts = int(datetime.strptime(when, "%Y-%m-%dT%H:%M:%SZ").timestamp())
    fields.append({"name": "Released", "value": "<t:%d:f> (<t:%d:R>)" % (ts, ts), "inline": False})
fields.append({"name": "How to update",
               "value": "Open Premiere Pro and Suite pops up with **Update now**.\nAlready open? Use **⋯ › Check for updates**.",
               "inline": False})

embed = {
    "author": {"name": "Suite update"},
    "title": ("\U0001F680 " + title + " is out")[:256],
    "description": desc,
    "color": 0xD97757,
    "fields": fields,
    "footer": {"text": "Suite"},
    "timestamp": when,
}
data = json.dumps({"embeds": [embed]}).encode()
req = urllib.request.Request(os.environ["WEBHOOK"], data=data,
                             headers={"Content-Type": "application/json", "User-Agent": "post-update"})
urllib.request.urlopen(req)
print("Posted:", title)

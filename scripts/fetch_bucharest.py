"""Download the Bucharest cast photos listed in reference/bucharest/index.json.

Uses Wikimedia's standard 3840 px copies (it asks bulk users not to fetch originals),
goes slowly, gives up if refused repeatedly, and is safe to re-run."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "reference/bucharest"
OUT = BASE / "photos"
OUT.mkdir(exist_ok=True)
pages = json.loads((BASE / "index.json").read_text())["query"]["pages"].values()
wanted = sorted((p for p in pages if " - NMR - panel " in p["title"] and "(cropped)" not in p["title"]),
                key=lambda p: p["title"])


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-script/1.0"}), timeout=120)


# ask the API for the address of each standard-size copy, 50 titles at a time
small = {}
titles = [p["title"] for p in wanted]
for k in range(0, len(titles), 50):
    query = urllib.parse.urlencode({"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url",
                                    "iiurlwidth": 3840, "titles": "|".join(titles[k:k + 50])})
    for page in json.load(get("https://commons.wikimedia.org/w/api.php?" + query))["query"]["pages"].values():
        small[page["title"]] = page["imageinfo"][0].get("thumburl") or page["imageinfo"][0]["url"]
    time.sleep(5)

failed, refused = [], 0
for i, page in enumerate(wanted):
    name = page["title"].split(" - NMR - ")[1].replace(" ", "_").replace("/", "-")
    path = OUT / name
    if path.exists():
        continue
    try:
        data = get(small[page["title"]]).read()
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        print(f"skipped {name}: {error}", flush=True)
        failed.append(name)
        if getattr(error, "code", None) == 429:
            refused += 1
            if refused == 3:
                print("refused three times, stopping")
                break
            time.sleep(int(error.headers.get("Retry-After") or 600))
        continue
    part = path.with_suffix(".part")
    part.write_bytes(data)
    part.rename(path)
    print(f"{i + 1}/{len(wanted)} {name} {len(data) / 1e6:.1f} MB", flush=True)
    time.sleep(20)
print("done,", len(wanted), "wanted, failed:", failed)

"""Join `<route>.partIofN.txt` files written by parallel runners into `<route>.txt`.

    python scripts/merge_shards.py
"""
import re
from collections import defaultdict

import _bootstrap  # noqa: F401

from mt4.config import results_dir
from mt4.io_utils import read_json, read_lines, write_json, write_lines

PART = re.compile(r"^(?P<route>.+)\.part(?P<i>\d+)of(?P<n>\d+)\.(?P<ext>txt|json)$")


def main():
    groups = defaultdict(dict)
    for path in (results_dir() / "translations").rglob("*.part*of*.*"):
        m = PART.match(path.name)
        if m:
            groups[(path.parent, m["route"], int(m["n"]), m["ext"])][int(m["i"])] = path
    for (folder, route, n, ext), parts in sorted(groups.items(), key=lambda kv: str(kv[0])):
        if len(parts) != n:
            print(f"incomplete: {folder}/{route} has parts {sorted(parts)} of {n}")
            continue
        if ext == "txt":
            lines = [line for i in range(1, n + 1) for line in read_lines(parts[i])]
            write_lines(folder / f"{route}.txt", lines)
            print(f"merged {folder.relative_to(results_dir())}/{route}.txt ({len(lines)} lines)")
        else:
            metas = [read_json(parts[i]) for i in range(1, n + 1)]
            merged = metas[0] | {"part": f"merged from {n}", "segments": sum(m["segments"] for m in metas),
                                 "seconds": {k: round(sum(m["seconds"].get(k, 0) for m in metas), 2)
                                             for k in set().union(*[m["seconds"] for m in metas])},
                                 "started_utc": min(m.get("started_utc", "") for m in metas),
                                 "finished_utc": max(m.get("finished_utc", "") for m in metas),
                                 "last_item": metas[-1].get("last_item"),
                                 "shards": [{k: m.get(k) for k in ("part", "first_item", "last_item", "started_utc",
                                                                    "finished_utc", "seconds", "output_sha256")}
                                            for m in metas]}
            merged.pop("output_sha256", None)
            write_json(folder / f"{route}.json", merged)
        for p in parts.values():
            p.unlink()


if __name__ == "__main__":
    main()

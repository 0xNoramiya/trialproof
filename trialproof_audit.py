"""Run python trialproof_audit.py [path/to/Complete_dataset.zip] with Python 3.10+."""
import hashlib
import json
import sys
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path
from statistics import median

URL = "https://raw.githubusercontent.com/ai-systems/nli4ct/main/Complete_dataset.zip"
DIGEST = "dd972c46e69a5bc5e5fb74c2105b5444722d81879ab96b214545b943e4e7ebbe"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def audit(path):
    if not path.exists():
        data = urllib.request.urlopen(URL, timeout=90).read()
        check(hashlib.sha256(data).hexdigest() == DIGEST, "Unexpected archive version")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as out:
            out.write(data)
    check(hashlib.sha256(path.read_bytes()).hexdigest() == DIGEST, "Archive hash mismatch")
    with zipfile.ZipFile(path) as archive:
        def read(name):
            return json.loads(archive.read(f"Complete_dataset/{name}.json"))

        files = [s for s in archive.namelist() if s.startswith("Complete_dataset/CT json/") and s.endswith(".json")]
        check(len(files) == 999, "Unexpected trial count")
        report = {"sha256": DIGEST, "trial_files": len(files)}
        for split, expected in (("train", 1700), ("dev", 200), ("test", 500)):
            items = read(split)
            gold = read("Gold_test") if split == "test" else items
            check(len(items) == expected and items.keys() == gold.keys(), split)
            ids, lengths = set(), []
            for uid, item in items.items():
                kind = item["Type"]
                check(kind in ("Single", "Comparison"), uid)
                roles = ["Primary"] if kind == "Single" else ["Primary", "Secondary"]
                allowed = {"Type", "Section_id", "Statement"} | {r+"_id" for r in roles}
                if split == "test":
                    check(set(item) == allowed, f"Unexpected input fields {uid}")
                check(all(item[k] == gold[uid][k] for k in allowed), uid)
                check(gold[uid]["Label"] in ("Entailment", "Contradiction"), uid)
                size = 0
                for role in roles:
                    trial = item[role+"_id"]
                    ids.add(trial)
                    rows = read("CT json/"+trial)[item["Section_id"]]
                    check(isinstance(rows, list) and all(isinstance(s, str) for s in rows), uid)
                    indices = gold[uid][role+"_evidence_index"]
                    check(all(type(i) is int and 0 <= i < len(rows) for i in indices), uid)
                    size += sum(map(len, rows))
                lengths.append(size)
            report[split] = dict(count=len(items), trials=len(ids),
                                 types=Counter(i["Type"] for i in items.values()),
                                 sections=Counter(i["Section_id"] for i in items.values()),
                                 median_chars=median(lengths), max_chars=max(lengths))
        return report


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1] if len(sys.argv)>1 else "data/raw/Complete_dataset.zip")), indent=2))

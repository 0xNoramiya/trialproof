"""Preparation process only. Inference opens a read-only split via snapshot.py."""

import json
import sqlite3
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from trialproof_audit import DIGEST, audit

from .contracts import Question, Section, canonical


def project(archive, destination, digest):
    public, scorer = destination / "public", destination / "scorer"
    public.mkdir()
    scorer.mkdir(mode=0o700)
    for split in ("train", "dev", "test"):

        def read(name):
            return archive.read(f"Complete_dataset/{name}.json")

        items = json.loads(read(split))
        answers = json.loads(read("Gold_test")) if split == "test" else items
        questions = [Question.project(uid, item) for uid, item in sorted(items.items())]
        gold = {
            q.uid: {
                field: answers[q.uid][field]
                for field in ["Label", *(r + "_evidence_index" for r in q.roles)]
            }
            for q in questions
        }
        key = scorer / (split + ".json")
        key.write_text(canonical(gold))
        key.chmod(0o400)
        path = public / (split + ".sqlite")
        db = sqlite3.connect(path)
        try:
            with db:
                db.executescript("""
                    CREATE TABLE questions(uid TEXT PRIMARY KEY, input TEXT NOT NULL);
                    CREATE TABLE sections(trial TEXT, section TEXT, archive TEXT, source TEXT,
                        PRIMARY KEY(trial,section));
                    CREATE TABLE raw(trial TEXT, section TEXT, pos INTEGER, id TEXT UNIQUE,
                        quote TEXT NOT NULL, PRIMARY KEY(trial,section,pos));
                """)
                db.executemany(
                    "INSERT INTO questions VALUES (?,?)",
                    ((q.uid, canonical(q.public())) for q in questions),
                )
                for trial in sorted({t for q in questions for t in q.trials}):
                    raw = read("CT json/" + trial)
                    source = sha256(raw).hexdigest()
                    for name, rows in json.loads(raw).items():
                        if name == "Clinical Trial ID":
                            if rows != trial:
                                raise ValueError("mismatched trial identity")
                            continue
                        if not isinstance(rows, list):
                            raise ValueError("unexpected trial section type")
                        sec = Section(digest, trial, name, source, tuple(rows))
                        db.execute(
                            "INSERT INTO sections VALUES (?,?,?,?)",
                            (*sec.scope[1:], digest, source),
                        )
                        db.executemany(
                            "INSERT INTO raw VALUES (?,?,?,?,?)",
                            ((trial, name, i, sec.row(i), row) for i, row in enumerate(rows)),
                        )
        finally:
            db.close()
        path.chmod(0o444)


def prepare(path, root):
    report = audit(path)
    print(json.dumps(report, indent=2))
    root.mkdir(exist_ok=True, parents=True)
    target = root / DIGEST
    if target.exists():
        if json.loads((target / "audit.json").read_text()) != report:
            raise ValueError("inconsistent snapshot")
        return
    with TemporaryDirectory(dir=root) as temp:
        staging = Path(temp) / "snapshot"
        staging.mkdir()
        with path.open("rb") as source:
            if sha256(source.read()).hexdigest() != DIGEST:
                raise ValueError("archive changed")
            with ZipFile(source) as archive:
                project(archive, staging, DIGEST)
        (staging / "audit.json").write_text(canonical(report))
        staging.rename(target)


if __name__ == "__main__":
    prepare(
        Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw/Complete_dataset.zip"), Path("data")
    )

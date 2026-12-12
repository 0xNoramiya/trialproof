"""No import of audit, ZIP access, scoring code or file discovery."""

import json
import sqlite3
from contextlib import closing

from .contracts import Question, Section


def load(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        questions = {
            uid: Question.project(uid, json.loads(raw))
            for uid, raw in db.execute("SELECT uid, input FROM questions")
        }
        sections = {}
        for trial, name, archive, source in db.execute(
            "SELECT * FROM sections ORDER BY trial, section"
        ):
            lines = db.execute(
                "SELECT pos,id,quote FROM raw WHERE trial=? AND section=? ORDER BY pos",
                (trial, name),
            ).fetchall()
            section = Section(archive, trial, name, source, tuple(row[2] for row in lines))
            if any(i != pos or section.row(i) != rid for i, (pos, rid, _) in enumerate(lines)):
                raise ValueError("corrupt source index")
            sections[trial, name] = section
        return questions, sections

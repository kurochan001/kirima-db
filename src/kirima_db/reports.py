# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Reports of triage beside a run database (docs/spec/TRIAGE.md): whether they hold, and how far their findings are confirmed."""
import contextlib
import errno
import os
import re
import secrets

from kirima_db.events import Database, Line, plain
from kirima_db.reader import DIGEST, FORMS, IDENT, TICKS, TYPES, Number, parse, text_of, time_key
from kirima_db.waves import Waves, agrees

SCHEMA = "kirima-db.triage/1"
FOLDER = os.path.join("extensions", "triage")
CAUSES = ("design", "testbench", "setup", "tool", "unknown")


def same(quote, value):
    """Whether a quote is what stands there. Of an object, some of its members are enough."""
    if isinstance(quote, dict) and isinstance(value, dict):
        return bool(quote or not value) and all(key in value and same(quote[key], value[key]) for key in quote)
    if isinstance(quote, list) and isinstance(value, list):
        return len(quote) == len(value) and all(map(same, quote, value))
    if isinstance(quote, Number) and isinstance(value, Number) and all(re.fullmatch(r"-?[0-9]+", number.text) for number in (quote, value)):
        return int(quote.text) == int(value.text)  # a seed may have 64 bits, more than binary64 tells apart
    return type(quote) is type(value) and quote == value


def word(value):
    return isinstance(value, str) and bool(value.strip())


def pieces(value):
    return isinstance(value, list) and all(isinstance(e, dict) for e in value)


def run_of(ref):
    """The digest in a reference to another run. None when it is another reference, or none."""
    if isinstance(ref, dict) and [form for form in FORMS if form in ref] == ["run"] and isinstance(ref["run"], str) and DIGEST.match(ref["run"]):
        return ref["run"]
    return None


class Runs:
    """Other databases, found by the digest of their manifest: a folder that holds them, or one of them."""

    def __init__(self, folder=None):
        self.folder, self.paths, self.seen = folder, None, {}

    def find(self, digest):
        if self.paths is None:
            self.paths = {}
            with contextlib.suppress(OSError):
                for path in [self.folder, *(os.path.join(self.folder, name) for name in sorted(os.listdir(self.folder)))] if self.folder else ():
                    if os.path.isfile(os.path.join(path, "manifest.json")):
                        self.paths.setdefault(Database(path).digest(), path)
        return self.paths.get(digest)

    def look(self, digest):
        """A run that a report names, as its database and the sorts of its failures. None when it is not at hand."""
        if digest not in self.seen:
            path, failures = self.find(digest), {}
            if path is None:
                self.seen[digest] = None
            else:
                db = Database(path)
                db.open(lambda stream, event: failures.setdefault(event.stream, set()).add(event.like()) if event.failed else None)
                self.seen[digest] = db, set().union(*failures.values(), db.failed_result() if db.answer[0] == "open complete" else ())
        return self.seen[digest]


class Checker:
    """What reports are compared with: the database, and the sources and the other runs that are at hand."""

    def __init__(self, db, root=None, runs=None):
        self.db, self.root, self.runs, self.waves, self.names, self.events = db, root, Runs(runs), Waves(db), set(), {}

    def expect(self, reports):
        """The reports whose places are to be kept while the database is read."""
        self.names = set().union(*(report.cited() for report in reports))

    def see(self, stream, event):
        if event.name in self.names:
            self.events[event.name] = event

    def hold(self, reports, others):
        """Compares reports with the database that was read. One that answers a finding of a wrong one is wrong as well."""
        everyone = [*reports, *(report for report in others.values() if report not in reports)]
        for report in everyone:
            report.hold(self, others)
        while any([report.answers_a_wrong_one(others) for report in everyone]):
            pass


class Report:
    """A report of triage, and what is wrong with it. Checked in two steps: its form, and then what it says of the database."""

    def __init__(self, path, name=None):
        self.path, self.errors, self.notes = path, [], []
        self.name = name if name is not None else os.path.basename(path).removesuffix(".json")
        self.good_name = IDENT.match(self.name) is not None and (name is not None or path.endswith(".json"))
        self.findings, self.answers, self.by = [], [], {}
        self.stopped = not self.head()
        if not self.stopped:
            self.body()

    def error(self, code, where=""):
        self.errors.append((code, where))

    def note(self, code, where):
        self.notes.append((code, where))

    def head(self):
        if not self.good_name:
            return self.error("report-name")
        try:
            if os.path.islink(self.path) or not os.path.isfile(self.path):
                raise ValueError("no regular file")
            with open(self.path, "rb") as file:
                self.raw = file.read()
            self.m = parse(self.raw)
            if not isinstance(self.m, dict):
                raise ValueError("no object")
        except (OSError, ValueError):
            return self.error("report-json")
        if self.m.get("schema") != SCHEMA:
            return self.error("report-schema", "/schema")
        return True

    # -- the form -------------------------------------------------------------
    def need(self, ok, where):
        if not ok:
            self.error("report-field", where)
        return ok

    def body(self):
        m = self.m
        self.need(isinstance(m.get("of"), str) and DIGEST.match(m["of"]), "/of")
        by = m.get("by")
        if self.need(isinstance(by, dict) and by.get("kind") in ("ai", "program", "person"), "/by"):
            self.by = by
            for key, asked in (("model", by["kind"] == "ai"), ("name", by["kind"] == "program"), ("version", by["kind"] == "program")):
                self.need(word(by.get(key)) if asked or key in by and by["kind"] != "person" else key not in by, "/by/" + key)
        whole = [self.need(pieces(m.get(key, [])), "/" + key) for key in ("findings", "answers")]
        if not all(whole) or not self.need(m.get("findings") or m.get("answers"), "/findings"):
            return
        self.findings, self.answers = m.get("findings", []), m.get("answers", [])
        for i, finding in enumerate(self.findings):
            self.finding(f"/findings/{i}", finding)
        for i, answer in enumerate(self.answers):
            self.answer(f"/answers/{i}", answer)

    def finding(self, at, finding):
        self.need(isinstance(finding.get("about"), list), at + "/about")
        self.need(finding.get("cause") in CAUSES, at + "/cause")
        self.need(word(finding.get("claim")), at + "/claim")
        unknown = finding.get("cause") == "unknown"
        self.need(pieces(finding.get("evidence")) and (finding["evidence"] or unknown), at + "/evidence")
        self.need(pieces(finding.get("against")), at + "/against")
        texts = finding.get("open")
        self.need(isinstance(texts, list) and all(map(word, texts)) and (texts or not unknown), at + "/open")
        self.need(word(finding.get("next")), at + "/next")
        first = finding.get("first_wrong", {})
        if self.need(isinstance(first, dict), at + "/first_wrong") and "expected" in first:
            self.need((word(first["expected"]) or isinstance(first["expected"], Number)) and not same(first["expected"], first.get("quote")), at + "/first_wrong/expected")

    def answer(self, at, answer):
        person = self.by.get("kind") == "person"  # whose word is enough
        self.need(word(answer.get("finding")), at + "/finding")
        self.need(answer.get("answer") in ("confirmed", "refuted"), at + "/answer")
        self.need(word(answer.get("why")), at + "/why")
        ok = self.need(pieces(answer.get("evidence")) and (answer["evidence"] or person), at + "/evidence")
        if ok and self.confirms(answer) and all(run_of(piece.get("ref")) in (None, self.m.get("of")) for piece in answer["evidence"]):
            self.error("answer-unproven", at)

    def confirms(self, answer):
        """Whether an answer confirms a finding without the word of a person. It then has to name another run."""
        return answer.get("answer") == "confirmed" and self.by.get("kind") != "person"

    # -- what it names --------------------------------------------------------
    def references(self):
        """Each reference of the report with its place, and the evidence that it stands in, if it does."""
        for i, finding in enumerate(self.findings):
            for k, ref in enumerate(finding["about"] if isinstance(finding.get("about"), list) else ()):
                yield f"/findings/{i}/about/{k}", ref, None
            if isinstance(finding.get("first_wrong"), dict):
                yield f"/findings/{i}/first_wrong", finding["first_wrong"].get("ref"), finding["first_wrong"]
        for name, entries in (("findings", self.findings), ("answers", self.answers)):
            for i, entry in enumerate(entries):
                for key in ("evidence", "against"):
                    for k, piece in enumerate(entry.get(key, ()) if pieces(entry.get(key)) else ()):
                        yield f"/{name}/{i}/{key}/{k}", piece.get("ref"), piece

    def cited(self):
        """The names of the records that it rests on."""
        return {ref["record"] for _, ref, _ in self.references() if isinstance(ref, dict) and isinstance(ref.get("record"), str)}

    def target(self, answer, others):
        """The report and the finding that an answer is about. None when they are not there, or when the report is this one."""
        name, _, n = answer["finding"].partition("#") if word(answer.get("finding")) else ("", "", "")
        other = others.get(name)
        return (other, other.findings[int(n)]) if other and name != self.name and TICKS.match(n) and int(n) < len(other.findings) else None

    # -- what it says of the database -----------------------------------------
    def hold(self, checker, others):
        """Compares what it says with the database. `others` are the reports beside it, by name."""
        if self.stopped:
            return
        if isinstance(self.m.get("of"), str) and DIGEST.match(self.m["of"]) and self.m["of"] != checker.db.digest():
            self.errors, self.notes = [("report-other", "/of")], []
            return
        for where, ref, piece in self.references():
            if code := checker.db.problem(ref):
                self.error(code, where)
            elif piece is not None:
                self.quote(checker, where, ref, piece)
        for i, finding in enumerate(self.findings):
            if isinstance(finding.get("first_wrong"), dict) and not any(where.startswith(f"/findings/{i}/") for _, where in self.errors):
                self.need(self.comes_first(checker, finding), f"/findings/{i}/first_wrong")
        for i, answer in enumerate(self.answers):
            target = self.target(answer, others)
            if target is None and word(answer.get("finding")):
                self.error("ref-missing", f"/answers/{i}/finding")
            for k, piece in enumerate(answer["evidence"] if pieces(answer.get("evidence")) else ()):
                if (digest := run_of(piece.get("ref"))) not in (None, self.m.get("of")):
                    self.proof(checker, f"/answers/{i}", k, digest, answer, target and target[1])

    def proof(self, checker, at, k, digest, answer, finding):
        """Looks at the run that an answer names. Whether it shows what the answer says is for a person to see."""
        run, where = checker.runs.look(digest), f"{at}/evidence/{k}"
        if run is None:
            self.note("not-checked", where)
        elif self.confirms(answer) and run[0].answer[0] != "open complete":
            self.error("answer-unproven", at)
        elif self.confirms(answer) and finding:
            sorts = self.sorts(checker, finding)
            if run[1] & sorts if sorts else run[1]:
                self.note("failure-remains", where)
            elif not all(map(run[0].would_tell, sorts or [("exit_code",)])):
                self.note("not-checked", where)  # it is not there, and would not be if it had taken place

    @staticmethod
    def sorts(checker, finding):
        """The sorts of the failures that a finding explains: of the records, and of what the result says."""
        out = set()
        for ref in finding["about"] if isinstance(finding.get("about"), list) else ():
            if isinstance(ref, dict) and isinstance(ref.get("record"), str) and (event := checker.events.get(ref["record"])) and event.failed:
                out.add(event.like())
            if isinstance(ref, dict) and isinstance(ref.get("pointer"), str) and ref.get("part") in checker.db.results()[0]:
                out |= {sort for sort, (pointer, _) in checker.db.failed_result().items() if (ref["pointer"] + "/").startswith(pointer + "/")}
        return out

    def answers_a_wrong_one(self, others):
        """Marks each answer to a finding of a wrong report. Whether that is new for one of them."""
        new = [("ref-missing", f"/answers/{i}/finding") for i, answer in enumerate(self.answers) if (target := self.target(answer, others)) and target[0].errors]
        new = [error for error in new if error not in self.errors]
        self.errors += new
        return bool(new)

    @staticmethod
    def comes_first(checker, finding):
        """Whether the place where the run first goes wrong lies no later than the failures that the finding explains, on one axis."""
        def event(ref):
            return checker.events.get(ref["record"]) if isinstance(ref, dict) and isinstance(ref.get("record"), str) else None

        ref, failures = finding["first_wrong"].get("ref"), [event(ref) for ref in finding["about"] if event(ref)]
        if "signal" in ref:
            axis, time = ref["axis"], time_key(checker.db.axes[ref["axis"]], ref["at"])
        else:
            axis, time = (event(ref).axis, event(ref).begin) if event(ref) else (None, None)
        return all(time <= failure.when for failure in failures if axis and failure.axis == axis)

    def quote(self, checker, where, ref, piece):
        """Looks where the evidence points. A quote that is asked for is there, and is what stands there."""
        db, value, blind = checker.db, None, "not-checked"  # what the quote is compared with, and the note when it cannot be looked at
        if "record" in ref:
            value = checker.events[ref["record"]].quotable()
            good = isinstance(piece.get("quote"), dict)
        elif "part" in ref and "pointer" in ref:
            value = [db.at(ref["part"], ref["pointer"])] if ref["part"] in db.sound else None
            good = True
        elif "part" in ref and "line" in ref:
            if ref["part"] in db.sound:
                value = (db.text(ref["part"]) or b"").split(b"\n")[int(ref["line"].text) - 1]
            good = word(piece.get("quote"))
        elif "signal" in ref and "at" in ref:
            good = isinstance(piece.get("quote"), Number) or TYPES["bits"](piece.get("quote"))
            value = checker.waves.value(ref)
        elif "source" in ref:
            good = word(piece.get("quote"))
            state, raw = db.source(checker.root, ref["source"]["file"]) if checker.root else ("", None)
            if state == "differs":
                blind = "source-differs"
            if state == "same":
                lines, line = raw.split(b"\n"), int(ref["source"]["line"].text)
                if line > len(lines) - (lines[-1] == b""):
                    self.error("ref-missing", where)
                    return
                value = lines[line - 1]
        else:  # a part, a signal or a run as such: there is nothing to quote
            if where.endswith("/first_wrong"):
                self.error("report-field", where + "/ref")
            elif "part" in ref and ref["part"] not in db.sound or "run" in ref and where.startswith("/findings") and checker.runs.look(ref["run"]) is None:
                self.note("not-checked", where)
            return
        if "quote" not in piece:
            self.error("quote-missing", where)
        elif not good:
            self.error("report-field", where + "/quote")
        elif value is None:
            self.note(blind, where)
        elif isinstance(value, bytes):
            if piece["quote"].encode("utf-8") not in value:
                self.error("quote-wrong", where)
        elif not (agrees(piece["quote"], value) if "signal" in ref else same(piece["quote"], value[0] if isinstance(value, list) else value)):
            self.error("quote-wrong", where)

    # -- what is said of it ---------------------------------------------------
    def lines(self):
        name = os.fsencode(self.name).decode("utf-8", "backslashreplace")
        shown = name if IDENT.match(name) else plain(text_of(name))
        return [Line(f"report {shown} {'wrong' if self.errors else 'ok'}", "report", name=name, holds=not self.errors)] + \
            [Line(f"{kind} {code} {where}".rstrip(), kind, code=code, where=where) for kind, said in (("error", self.errors), ("note", self.notes)) for code, where in said]

    def blind(self, at):
        """How many pieces of evidence below a place there are, and how many of them could not be looked at."""
        places = [where for where, _, piece in self.references() if piece is not None and where.startswith(at + "/")]
        return len(places), len({where for _, where in self.notes} & set(places))


def beside(folder):
    """The reports that lie beside a database, by name."""
    place = os.path.join(folder, FOLDER)
    if os.path.islink(place) or os.path.islink(os.path.dirname(place)) or not os.path.isdir(place):
        return {}
    return {report.name: report for report in (Report(os.path.join(place, name)) for name in sorted(os.listdir(place)))}


def states(reports):
    """How far each finding is confirmed, by section 5 of TRIAGE: the name of the finding -> its state. Only reports that hold count."""
    good, said = {name: report for name, report in reports.items() if not report.errors}, {}
    for report in good.values():
        for i, answer in enumerate(report.answers):
            sure = report.by["kind"] == "person" or not report.blind(f"/answers/{i}")[1]
            said.setdefault(answer["finding"], []).append((answer["answer"], sure))
    found = {}
    for name, report in good.items():
        for i in range(len(report.findings)):
            answers = said.get(f"{name}#{i}", [])
            words = {answer for answer, _ in answers}
            found[f"{name}#{i}"] = "candidate" if not words else "disputed" if len(words) > 1 else words.pop() if any(sure for _, sure in answers) else "unverified"
    return found


def put(raw, folder, name):
    """Writes a file whole, under a name that nobody has. False when somebody has it: nothing is written over."""
    above = os.path.dirname(folder)
    if os.path.islink(above) or os.path.islink(folder):
        raise OSError(errno.ELOOP, "a link stands in the place of its folder")
    os.makedirs(folder, exist_ok=True)
    fresh, target = os.path.join(above, f"{name}.{secrets.token_hex(4)}"), os.path.join(folder, name)  # not beside the reports, where it would pass for one
    try:
        with open(fresh, "xb") as file:
            file.write(raw)
        try:
            os.link(fresh, target)  # one step, which fails when the name is taken
        except FileExistsError:
            return False
        except OSError:  # a file system without hard links: an empty file takes the name, and only who made it puts the report there
            try:
                os.close(os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666))
            except FileExistsError:
                return False
            os.replace(fresh, target)
        return True
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(fresh)

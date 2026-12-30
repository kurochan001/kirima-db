# Copyright (c) 2026 The kirima-db Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Keep UNR decisions and the evidence of the search, replay and proof. Do not follow any path to an input."""
from pathlib import Path

from kirima_db import traces
from kirima_db.events import Line
from kirima_db.formal import Formal, common, inside, relative, require, results, COMMON
from kirima_db.make import LARGEST
from kirima_db.reader import DIGEST, good_path, is_int, parse

REPORTS = {"report.json": ("unr", "formal"), "formal.json": ("formal", "formal"), "review-candidates.json": ("review", "attachment"),
           "points.json": ("points", "attachment")}
EVIDENCE = {"proof.json", "check.json", "induction.json", "report.json", "coverage.json", "result.json"}


def outputs(manifest):
    require(isinstance(manifest, dict) and manifest.get("schema") == "kirimasim-unr.manifest/1" and manifest.get("command") == "analyze"
            and manifest.get("complete") is True and isinstance(manifest.get("outputs"), list), "expected a complete UNR analysis")
    files, seen = {}, set()
    for item in manifest["outputs"]:
        require(isinstance(item, dict) and isinstance(item.get("sha256"), str) and DIGEST.fullmatch(item["sha256"]), "invalid UNR output digest")
        name = relative(item.get("path"))
        require(name.lower() not in seen, "duplicate UNR output")
        seen.add(name.lower())
        files[name] = item["sha256"]
    require("report.json" in files, "missing UNR report")
    return files


def witnesses(rows):
    """Only the replay with the last edge included shows the hit. Others check that it did not happen earlier."""
    for index, row in enumerate(rows):
        engines = row.get("backends", {})
        require(isinstance(engines, dict), "invalid UNR backends")
        for engine, entry in engines.items():
            require(isinstance(entry, dict), "invalid UNR backend")
            if entry.get("witness") != "REPLAYED":
                continue
            directory = entry.get("check")
            require(is_int(entry.get("sample")) and isinstance(directory, str) and directory.startswith("evidence/") and directory.endswith("/"), "invalid replay")
            prefix = relative(directory[:-1])
            yield index, engine, f"{prefix}/replay/replay-{int(entry['sample']) + 1}/wave.vcd"


class Analysis(Formal):
    def fill(self, db):
        root = Path(self.options.unr)
        require(root.is_dir() and not root.is_symlink(), "expected a UNR directory")
        raw = inside(root, "manifest.json").read_bytes()
        files = outputs(parse(raw))
        target = "attachments/unr/manifest.json"
        db.part("unr-manifest", "attachment", target, *db.write(target, raw))

        parts, reports = {}, {}
        for name, digest in files.items():
            wave = name.startswith("evidence/") and "/replay/" in name and name.endswith("/wave.vcd")
            if name not in REPORTS and not wave and not (name.startswith("evidence/") and
                    (Path(name).name in EVIDENCE or "/certs/" in name and name.endswith((".aig", ".cert.json", ".trace")))):
                continue
            part, role = REPORTS.get(name, (f"evidence{len(parts)}", "waveform" if wave else "attachment"))
            target = ("waves/" if wave else "attachments/unr/") + name
            require(good_path(target), "invalid UNR evidence path")
            path = inside(root, name)
            require(path.stat().st_size <= LARGEST, "a UNR file is larger than 1 GiB")
            found, size = db.copy(path, target)
            require(found == digest, f"UNR digest mismatch for {name}")
            details = {"axis": traces.waveform(db, part, target, None, replay=True)} if wave else {}
            db.part(part, role, target, found, size, **details)
            parts[name] = part
            if role == "formal":
                reports[part] = parse(Path(db.place(target)).read_bytes())

        rows = results(reports["unr"])
        waves, links = {}, []
        for index, engine, name in witnesses(rows):
            require(name in parts, "missing UNR replay")
            waves[rows[index]["id"], engine] = name
            links.append(traces.link(parts[name], "results", index, True, False))
        if "formal" in reports:
            report = reports["formal"]
            require(isinstance(report, dict) and report.get("schema") == COMMON, "invalid UNR export")
            _, checks = common(report)
            require({c["name"] for c in checks} == {r["id"] for r in rows}, "UNR targets differ from the export")
            for i, check in enumerate(checks):
                if trace := check.get("trace"):
                    name = waves.get((check["name"], check.get("engine")))
                    require(name and trace.endswith("/" + name), "the export names a different replay")
                    links.append(traces.link(parts[name], "checks", i, True, False))
        if links:
            db.log("links", "link", traces.FIELDS, [], links, "all")
        self.remarks.append(Line(f"note checked the digests of {len(parts)} of {len(files)} listed outputs. Review attachments for private data before sharing"))
        return len(rows)

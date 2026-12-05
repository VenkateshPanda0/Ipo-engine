"""`rh` command line: ingest, parse, analyze, report, diff, and the benchmark commands."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from datetime import date
from pathlib import Path
from typing import Any

from ipo_engine import __version__
from ipo_engine.analyze import ANALYSIS_VERSION, AnalysisReport, Summary, analyze_document
from ipo_engine.brief import Brief, brief_html, brief_text, build_brief, triage_html
from ipo_engine.diff import diff_reports
from ipo_engine.eval.labels import check_labels, load_labels
from ipo_engine.eval.metrics import Prediction, score
from ipo_engine.eval.prefill import draft_from_predictions
from ipo_engine.eval.report import eval_markdown
from ipo_engine.ingest.fetch import Fetcher, FetchError
from ipo_engine.ingest.local import AddError, add_local
from ipo_engine.ingest.manifest import (
    DocType,
    Manifest,
    ManifestEntry,
    Platform,
    load_sources,
    sha256_file,
)
from ipo_engine.parse.models import PARSER_VERSION, ParsedDocument
from ipo_engine.parse.pdf import default_workers, parse_pdf
from ipo_engine.parse.render import render_tagged
from ipo_engine.parse.report import compute_stats, stats_markdown
from ipo_engine.report_html import diff_html, report_html
from ipo_engine.report_text import summary_markdown
from ipo_engine.verify.cited import PdfiumPageText

NOT_FILINGS = {DocType.REGULATION, DocType.ENFORCEMENT_ORDER}


def _cmd_ingest(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir)
    manifest = Manifest(data_dir / "manifest.jsonl")
    fetcher = Fetcher(data_dir, min_interval_s=args.min_interval)
    failures = 0
    for spec in load_sources(Path(args.sources)):
        try:
            entry, downloaded = fetcher.fetch(spec, manifest)
        except FetchError as e:
            print(f"FAIL  {spec.doc_id}: {e}", file=sys.stderr)
            failures += 1
            continue
        verb = "fetched" if downloaded else "cached "
        print(f"{verb} {entry.doc_id}  {entry.size_bytes:>11,} B  sha256={entry.sha256[:12]}…")
    return 1 if failures else 0


def _cmd_add(args: argparse.Namespace) -> int:
    """Register a local PDF so the rest of the pipeline can read it."""
    data_dir = Path(args.data_dir)
    manifest = Manifest(data_dir / "manifest.jsonl")
    try:
        entry = add_local(
            data_dir,
            manifest,
            Path(args.pdf),
            doc_id=args.doc_id,
            issuer=args.issuer,
            doc_type=DocType(args.doc_type),
            platform=Platform(args.platform),
            filing_date=date.fromisoformat(args.filed) if args.filed else None,
        )
    except AddError as e:
        print(f"FAIL  {e}", file=sys.stderr)
        return 1
    print(f"added {entry.doc_id}  {entry.size_bytes:>11,} B  sha256={entry.sha256[:12]}…")
    print(f"next: rh --data-dir {args.data_dir} parse --doc-id {entry.doc_id}")
    return 0


def _write_atomic(path: Path, text: str) -> None:
    """Write `path` so that it is either the old file or the whole new one, never half of it.

    Parsing a filing takes minutes and its output is a large file: a run stopped while writing
    it (Ctrl-C, the system killing the process) used to leave a truncated file behind.
    """
    part = path.with_name(path.name + ".part")
    part.write_text(text, encoding="utf-8")
    os.replace(part, path)


def _load_cached_parse(json_path: Path, doc_id: str) -> ParsedDocument | None:
    """The cached parse, or None when it cannot be read (then the filing is parsed again).

    A cache is only a shortcut: a damaged one (a write cut short, a file from another version)
    must not stop `ipo parse` for every filing after it.
    """
    try:
        return ParsedDocument.model_validate_json(json_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:  # pydantic's ValidationError is a ValueError
        print(
            f"note  {doc_id}: the cached parse cannot be read ({type(exc).__name__}); "
            "parsing it again",
            file=sys.stderr,
        )
        return None


def _cmd_parse(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir)
    manifest = Manifest(data_dir / "manifest.jsonl")
    entries = manifest.entries()
    if args.doc_id:
        entries = [e for e in entries if e.doc_id in args.doc_id]
    else:  # by default only offer documents; regulations and orders are reference material
        entries = [e for e in entries if e.doc_type not in NOT_FILINGS]
    if not entries:
        print("nothing to parse (run `ipo ingest` first, or check --doc-id)", file=sys.stderr)
        return 1
    out_dir = data_dir / "parsed"
    out_dir.mkdir(parents=True, exist_ok=True)
    stats = []
    failures = 0
    for e in entries:
        json_path = out_dir / f"{e.doc_id}.json"
        doc: ParsedDocument | None = None
        if json_path.exists() and not args.force and not args.max_pages:
            cached = _load_cached_parse(json_path, e.doc_id)
            if (
                cached is not None
                and cached.sha256 == e.sha256
                and cached.parser_version == PARSER_VERSION
            ):
                doc = cached
                print(f"cached {e.doc_id}: parsed output matches sha256", file=sys.stderr)
        if doc is None:
            pages = range(1, args.max_pages + 1) if args.max_pages else None
            try:
                doc = parse_pdf(
                    data_dir / e.local_path,
                    doc_id=e.doc_id,
                    sha256=e.sha256,
                    pages=pages,
                    workers=args.workers,
                )
            except Exception as exc:  # batch boundary: report the bad document, keep going
                print(f"FAIL  {e.doc_id}: {type(exc).__name__}: {exc}", file=sys.stderr)
                failures += 1
                continue
            _write_atomic(json_path, doc.model_dump_json())
            _write_atomic(out_dir / f"{e.doc_id}.tagged.txt", render_tagged(doc))
            print(
                f"parsed {e.doc_id}: {doc.n_pages} pages in {doc.parse_seconds}s", file=sys.stderr
            )
            bad = [p.pdf_page for p in doc.pages if p.error]
            if bad:
                print(f"WARN  {e.doc_id}: {len(bad)} page(s) failed: {bad[:10]}", file=sys.stderr)
        stats.append(compute_stats(doc))
    if stats:
        table = stats_markdown(stats)
        (out_dir / "parse_report.md").write_text(table + "\n", encoding="utf-8")
        print(table)
    return 1 if failures else 0


_AnalyzeTask = tuple[str, str, str | None, date | None]


def _analyze_entry(task: _AnalyzeTask) -> tuple[str | None, Summary | None, str | None]:
    """Analyse one parsed filing: (the report as JSON, its summary, None) or (None, None, why not).

    Top level so that it can run in a worker process. Filings do not depend on each other, so the
    result is the same wherever and in whatever order they run; the caller writes them in order.
    One filing that cannot be analysed (a damaged parsed file, an unreadable PDF) is reported and
    the others carry on, the way one bad page does not lose a document.
    """
    parsed_path, pdf_path, platform, as_of = task
    try:
        doc = ParsedDocument.model_validate_json(Path(parsed_path).read_text(encoding="utf-8"))
        report = analyze_document(doc, Path(pdf_path), platform=platform, as_of=as_of)
    except Exception as exc:
        reason = str(exc).strip().splitlines()[0] if str(exc).strip() else ""
        return None, None, f"{type(exc).__name__}: {reason}"[:300]
    return report.model_dump_json(indent=1), report.summary, None


def _cmd_analyze(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir)
    manifest = Manifest(data_dir / "manifest.jsonl")
    entries = [e for e in manifest.entries() if e.doc_type not in NOT_FILINGS]
    if args.doc_id:
        entries = [e for e in entries if e.doc_id in args.doc_id]
    out_dir = data_dir / "extracted"
    out_dir.mkdir(parents=True, exist_ok=True)
    failures = 0
    ready: list[tuple[ManifestEntry, _AnalyzeTask]] = []
    for e in entries:
        parsed = data_dir / "parsed" / f"{e.doc_id}.json"
        if not parsed.exists():
            print(f"FAIL  {e.doc_id}: run `ipo parse` first", file=sys.stderr)
            failures += 1
            continue
        task = (
            str(parsed),
            str(data_dir / e.local_path),
            e.platform.value if e.platform else None,
            e.filing_date,
        )
        ready.append((e, task))
    rows: list[Summary] = []
    failures += _analyze_all(ready, getattr(args, "workers", 1), out_dir, rows)
    if rows:
        table = summary_markdown(rows)
        (out_dir / "summary.md").write_text(table + "\n", encoding="utf-8")
        print(table)
    return 1 if failures else 0


def _analyze_all(
    ready: list[tuple[ManifestEntry, _AnalyzeTask]],
    workers: int,
    out_dir: Path,
    rows: list[Summary],
) -> int:
    """Analyse and write every filing in `ready`, in order; returns how many could not be analysed.

    If the system kills a worker (out of memory, say) the pool cannot go on. What was written
    stays; the first filing not delivered is the suspect and is run alone, in a process of its own,
    so that if it is the one that kills its process only it is lost; the others then carry on in a
    fresh pool, in parallel as before.
    """
    failures = 0
    todo = ready
    serial = max(1, min(workers, len(ready))) == 1  # one worker, or one filing: here, in order
    noted = False
    while todo:
        tasks = [t for _, t in todo]
        if serial:
            handled, failed = _write_analyses(todo, map(_analyze_entry, tasks), out_dir, rows)
        else:
            with ProcessPoolExecutor(max_workers=max(1, min(workers, len(todo)))) as pool:
                handled, failed = _write_analyses(
                    todo, pool.map(_analyze_entry, tasks), out_dir, rows
                )
        failures += failed
        todo = todo[handled:]
        if not todo:
            break
        if not noted:
            print(
                f"note: a worker process died; the filing it was on is tried alone, and the "
                f"other {len(todo) - 1} carry on",
                file=sys.stderr,
            )
            noted = True
        suspect, todo = todo[0], todo[1:]
        alone = iter([_analyze_isolated(suspect[1])])
        failures += _write_analyses([suspect], alone, out_dir, rows)[1]
        serial = False  # never again in this process: it is the one that must survive
    return failures


def _analyze_isolated(task: _AnalyzeTask) -> tuple[str | None, Summary | None, str | None]:
    """`_analyze_entry` in a process of its own, so that if the system kills it only this fails."""
    with ProcessPoolExecutor(max_workers=1) as pool:
        try:
            return pool.submit(_analyze_entry, task).result()
        except BrokenProcessPool:
            return None, None, "the worker process died (killed by the system, out of memory?)"


def _write_analyses(
    ready: list[tuple[ManifestEntry, _AnalyzeTask]],
    results: Iterator[tuple[str | None, Summary | None, str | None]],
    out_dir: Path,
    rows: list[Summary],
) -> tuple[int, int]:
    """Write each filing's report as its result arrives, in the order of the manifest.

    Returns (how many filings were handled, how many of those could not be analysed: each is
    reported on stderr). Fewer handled than `ready` means the pool broke before the rest.
    """
    failed = handled = 0
    for (e, _), result in zip(ready, _until_broken(results), strict=False):
        if result is None:
            break
        text, summary, error = result
        handled += 1
        if text is None or summary is None:
            print(f"FAIL  {e.doc_id}: {error}", file=sys.stderr)
            failed += 1
            continue
        _write_atomic(out_dir / f"{e.doc_id}.financials.json", text)
        rows.append(summary)
    return handled, failed


def _until_broken(
    results: Iterator[tuple[str | None, Summary | None, str | None]],
) -> Iterator[tuple[str | None, Summary | None, str | None] | None]:
    """The results, then one None if the pool broke (a worker was killed) instead of raising."""
    try:
        yield from results
    except BrokenProcessPool:
        yield None


class StaleOutput(RuntimeError):
    pass


def _predictions(data_dir: Path, doc_id: str) -> list[Prediction] | None:
    path = data_dir / "extracted" / f"{doc_id}.financials.json"
    if not path.exists():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    if raw.get("analysis_version") != ANALYSIS_VERSION:
        raise StaleOutput(f"{path.name} was written by an older analyzer")
    report = AnalysisReport.model_validate(raw)
    return [
        Prediction(key=f.key, value=f.value, pdf_page=f.pdf_page, span=f.span, step=f.step)
        for f in report.facts
    ]


def _cmd_report(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir)
    manifest = Manifest(data_dir / "manifest.jsonl")
    entries = [e for e in manifest.entries() if e.doc_type not in NOT_FILINGS]
    if args.doc_id:
        entries = [e for e in entries if e.doc_id in args.doc_id]
    out_dir = data_dir / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    failures = 0
    written: list[tuple[ManifestEntry, AnalysisReport]] = []
    for e in entries:
        path = data_dir / "extracted" / f"{e.doc_id}.financials.json"
        if not path.exists():
            print(f"FAIL  {e.doc_id}: run `ipo analyze` first", file=sys.stderr)
            failures += 1
            continue
        raw = json.loads(path.read_text(encoding="utf-8"))
        if raw.get("analysis_version") != ANALYSIS_VERSION:
            print(
                f"FAIL  {e.doc_id}: written by an older analyzer; re-run `ipo analyze`",
                file=sys.stderr,
            )
            failures += 1
            continue
        report = AnalysisReport.model_validate(raw)
        target = out_dir / f"{e.doc_id}.html"
        target.write_text(report_html(report, e), encoding="utf-8")
        written.append((e, report))
        print(f"wrote {target}")
    if written:
        _write_home(data_dir)
    return 1 if failures else 0


def _cmd_brief(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir)
    manifest = Manifest(data_dir / "manifest.jsonl")
    entries = [e for e in manifest.entries() if e.doc_type not in NOT_FILINGS]
    if args.doc_id:
        entries = [e for e in entries if e.doc_id in args.doc_id]
    out_dir = data_dir / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    failures = 0
    wrote = False
    for e in entries:
        try:
            brief = build_brief(_load_analysis(data_dir, e), e)
        except StaleOutput as exc:
            print(f"FAIL  {exc}", file=sys.stderr)
            failures += 1
            continue
        if args.text:
            print(brief_text(brief), end="\n\n")
            continue
        target = out_dir / f"brief_{e.doc_id}.html"
        target.write_text(brief_html(brief), encoding="utf-8")
        wrote = True
        print(f"wrote {target}")
    if wrote:
        _write_home(data_dir)
    return 1 if failures else 0


def _write_home(data_dir: Path) -> None:
    """The home page (`index.html`): every filing that has a brief, most to read first."""
    out_dir = data_dir / "reports"
    rows: list[tuple[str, Brief]] = []
    reports: dict[str, str] = {}
    for e in Manifest(data_dir / "manifest.jsonl").entries():
        brief_name = f"brief_{e.doc_id}.html"
        if e.doc_type in NOT_FILINGS or not (out_dir / brief_name).exists():
            continue
        try:
            rows.append((brief_name, build_brief(_load_analysis(data_dir, e), e)))
        except StaleOutput:
            continue  # its pages are from an older analysis; it reappears after a re-run
        if (out_dir / f"{e.doc_id}.html").exists():
            reports[brief_name] = f"{e.doc_id}.html"
    if rows:
        (out_dir / "index.html").write_text(triage_html(rows, reports), encoding="utf-8")
        print(f"wrote {out_dir / 'index.html'}")


def _doc_id_for(pdf: Path) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", pdf.stem.lower()).strip("_")[:80]
    return slug if len(slug) >= 3 else f"doc_{slug or 'x'}"


def _cmd_run(args: argparse.Namespace) -> int:
    """Everything for one PDF you already have: register, parse, analyse, write brief and report."""
    data_dir = Path(args.data_dir)
    pdf = Path(args.pdf)
    doc_id = args.doc_id or _doc_id_for(pdf)
    manifest = Manifest(data_dir / "manifest.jsonl")
    existing = manifest.get(doc_id)
    if existing is None:
        try:
            add_local(
                data_dir,
                manifest,
                pdf,
                doc_id=doc_id,
                issuer=args.issuer or pdf.stem,
                doc_type=DocType(args.doc_type),
                platform=Platform(args.platform),
                filing_date=date.fromisoformat(args.filed) if args.filed else None,
            )
        except AddError as e:
            print(f"FAIL  {e}", file=sys.stderr)
            return 1
    elif not pdf.is_file() or sha256_file(pdf) != existing.sha256:
        print(
            f"FAIL  doc id {doc_id!r} is already used by a different file; pass --doc-id",
            file=sys.stderr,
        )
        return 1
    one = ["--data-dir", str(data_dir)]
    for step in (["parse"], ["analyze"], ["brief"], ["report"]):
        rc = main([*one, *step, "--doc-id", doc_id])
        if rc:
            return rc
    out = data_dir / "reports"
    print(f"\nOpen {out / f'brief_{doc_id}.html'} first; all filings: {out / 'index.html'}")
    return 0


def _load_analysis(data_dir: Path, entry: ManifestEntry) -> AnalysisReport:
    path = data_dir / "extracted" / f"{entry.doc_id}.financials.json"
    if not path.exists():
        raise StaleOutput(f"{entry.doc_id}: run `ipo analyze` first")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if raw.get("analysis_version") != ANALYSIS_VERSION:
        raise StaleOutput(f"{entry.doc_id}: written by an older analyzer; re-run `ipo analyze`")
    return AnalysisReport.model_validate(raw)


def _cmd_diff(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir)
    manifest = Manifest(data_dir / "manifest.jsonl")
    old_e, new_e = manifest.get(args.old), manifest.get(args.new)
    if old_e is None or new_e is None:
        print(f"unknown doc_id: {args.old if old_e is None else args.new}", file=sys.stderr)
        return 1
    try:
        old_r, new_r = _load_analysis(data_dir, old_e), _load_analysis(data_dir, new_e)
    except StaleOutput as exc:
        print(f"FAIL  {exc}", file=sys.stderr)
        return 1
    d = diff_reports(old_r, new_r)
    out_dir = data_dir / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"diff_{args.old}__{args.new}.html"
    target.write_text(diff_html((old_e, old_r), (new_e, new_r), d), encoding="utf-8")
    print(f"{len(d.moved)} of {len(d.comparable)} comparable figures moved; wrote {target}")
    for c in d.moved:
        old = c.old.value if c.old else None
        new = c.new.value if c.new else None
        print(f"  {c.key}: {old} -> {new} ({c.kind})")
    return 0


def _cmd_label_init(args: argparse.Namespace) -> int:
    data_dir, labels_dir = Path(args.data_dir), Path(args.labels_dir)
    manifest = Manifest(data_dir / "manifest.jsonl")
    entries = [e for e in manifest.entries() if e.doc_type not in NOT_FILINGS]
    if args.doc_id:
        entries = [e for e in entries if e.doc_id in args.doc_id]
    labels_dir.mkdir(parents=True, exist_ok=True)
    failures = 0
    for e in entries:
        try:
            preds = _predictions(data_dir, e.doc_id)
        except StaleOutput as exc:
            print(f"FAIL  {e.doc_id}: {exc}; re-run `ipo analyze`", file=sys.stderr)
            failures += 1
            continue
        out = labels_dir / f"{e.doc_id}.draft.json"
        if preds is None:
            print(f"FAIL  {e.doc_id}: run `ipo analyze` first", file=sys.stderr)
            failures += 1
        elif out.exists() and not args.force:
            print(f"FAIL  {out} exists (use --force to overwrite)", file=sys.stderr)
            failures += 1
        else:
            draft = draft_from_predictions(e.doc_id, e.sha256, preds)
            out.write_text(draft.model_dump_json(indent=1), encoding="utf-8")
            print(f"wrote {out} ({len(draft.fields)} fields to review)")
    return 1 if failures else 0


def _cmd_label_check(args: argparse.Namespace) -> int:
    data_dir, labels_dir = Path(args.data_dir), Path(args.labels_dir)
    manifest = Manifest(data_dir / "manifest.jsonl")
    files = load_labels(labels_dir)
    if not files:
        print(f"no label files in {labels_dir}", file=sys.stderr)
        return 1
    bad = 0
    for doc_id, lf in files.items():
        entry = manifest.get(doc_id)
        if entry is None:
            print(f"{doc_id}: not in the manifest", file=sys.stderr)
            bad += 1
            continue
        problems = []
        if lf.doc_sha256 != entry.sha256:
            problems.append(
                f"labels are for sha256 {lf.doc_sha256[:12]}…, manifest has {entry.sha256[:12]}…"
            )
        with PdfiumPageText(data_dir / entry.local_path) as page_text:
            problems += check_labels(lf, page_text)
        for p in problems:
            print(f"{doc_id}: {p}", file=sys.stderr)
        bad += bool(problems)
        if not problems:
            print(f"ok    {doc_id}: {len(lf.fields)} labels")
    return 1 if bad else 0


def _cmd_serve(args: argparse.Namespace) -> int:
    """Run the screening and review app's API on this machine (local only by default)."""
    import uvicorn

    uvicorn.run("ipo_engine.screening.main:app", host=args.host, port=args.port, reload=False)
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    data_dir, labels_dir = Path(args.data_dir), Path(args.labels_dir)
    files = load_labels(labels_dir)
    if not files:
        print(f"no label files in {labels_dir}", file=sys.stderr)
        return 1
    predictions: dict[str, list[Prediction]] = {}
    for doc_id in files:
        try:
            preds = _predictions(data_dir, doc_id)
        except StaleOutput as exc:
            print(f"FAIL  {doc_id}: {exc}; re-run `ipo analyze`", file=sys.stderr)
            return 1
        if preds is None:
            print(
                f"WARN  {doc_id}: no extracted output; every labelled value counts as missed",
                file=sys.stderr,
            )
        predictions[doc_id] = preds or []
    report = score(files, predictions)
    out = data_dir / "eval"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(report.model_dump_json(indent=1), encoding="utf-8")
    print(eval_markdown(report))
    if {lf.split for lf in files.values()} != {"dev"}:  # only separate when a held-out set exists
        for split, title in (("dev", "Development documents"), ("heldout", "Held-out documents")):
            subset = {d: lf for d, lf in files.items() if lf.split == split}
            if not subset:
                continue
            part = score(subset, {d: predictions[d] for d in subset})
            (out / f"report.{split}.json").write_text(part.model_dump_json(indent=1), "utf-8")
            print(f"\n### {title} ({len(subset)} documents)\n")
            print(eval_markdown(part))
    return 0


def _cmd_keys_hash(args: argparse.Namespace) -> int:
    """Print the `sha256=` form of an API key, to put in API_KEYS instead of the key itself."""
    import getpass
    import hashlib

    if sys.stdin.isatty():
        key = getpass.getpass("API key (not shown): ")
    else:
        key = sys.stdin.read().rstrip("\r\n")
    if not key:
        print("error: the key is empty", file=sys.stderr)
        return 1
    print("sha256=" + hashlib.sha256(key.encode("utf-8")).hexdigest())
    return 0


def _accounts_service() -> Any:
    from ipo_engine.screening.core.config import get_settings
    from ipo_engine.screening.db.base import Database
    from ipo_engine.screening.services.accounts import AccountService

    db = Database(get_settings().database_url)
    db.migrate()
    return AccountService(db)


def _cmd_accounts(args: argparse.Namespace) -> int:
    """Set up organisations, people and tokens from the command line (first admin, recovery)."""
    from ipo_engine.screening.core.security import Role
    from ipo_engine.screening.models.exceptions import DomainError

    acc = _accounts_service()
    try:
        if args.accounts_cmd == "create-org":
            org = acc.create_org(args.name, created_by="cli")
            print(f"organisation {org['id']}  {org['name']}  (slug {org['slug']})")
        elif args.accounts_cmd == "add-member":
            user = acc.get_or_create_user(args.email)
            role = Role(args.role)
            acc.add_member(args.org, user["id"], role, actor="cli", owner=role is Role.ADMIN)
            print(f"{user['email']} is {role.value} of {args.org}  (user {user['id']})")
        elif args.accounts_cmd == "create-token":
            user = acc.get_or_create_user(args.email)
            made = acc.create_token(
                org_id=args.org, user_id=user["id"], name=args.name, days=args.days
            )
            print(made["token"])
            print("Shown once; only its hash is stored.", file=sys.stderr)
        elif args.accounts_cmd == "usage":
            from sqlalchemy import select

            from ipo_engine.screening.api.dependencies import Container
            from ipo_engine.screening.core.config import get_settings
            from ipo_engine.screening.db.models import OrganisationRow

            box = Container.build(get_settings())
            with box.db.session() as s:
                orgs = [
                    (o.id, o.name, o.status)
                    for o in s.execute(
                        select(OrganisationRow).order_by(OrganisationRow.name)
                    ).scalars()
                ]
            head = f"{'organisation':<30} {'status':<8} cases  docs pages screens members"
            print(f"{head}  (last {args.days} days)")
            for oid, name, status in orgs:
                u = box.collab.usage(oid, days=args.days)
                print(
                    f"{name[:30]:<30} {status:<8} {u['cases_total']:>5} "
                    f"{u['documents_uploaded']:>5} {u['pages_processed']:>5} "
                    f"{u['screenings_run']:>7} {u['members']:>7}"
                )
        elif args.accounts_cmd == "purge-org":
            from ipo_engine.screening.api.dependencies import Container
            from ipo_engine.screening.core.config import get_settings

            box = Container.build(get_settings())
            removed = box.lifecycle.purge_org(args.org, actor="cli")
            print("purged:", ", ".join(f"{k}={v}" for k, v in sorted(removed.items())))
        elif args.accounts_cmd in ("suspend", "reinstate"):
            user = acc.get_or_create_user(args.email)
            status = "suspended" if args.accounts_cmd == "suspend" else "active"
            acc.set_user_status(user["id"], status, actor="cli")
            print(f"{user['email']} is now {status}")
    except (DomainError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def _cmd_backup(args: argparse.Namespace) -> int:
    from ipo_engine.screening.core.config import get_settings
    from ipo_engine.screening.services.backup import BackupError, backup, restore, verify

    settings = get_settings()
    try:
        if args.backup_cmd == "create":
            dest = backup(settings.database_url, settings.document_dir, Path(args.out))
            print(f"backup written and verified: {dest}")
        elif args.backup_cmd == "verify":
            manifest = verify(Path(args.folder))
            print(f"ok: {len(manifest['files'])} files, database {manifest['database']}")
        else:
            restore(
                Path(args.folder), settings.database_url, settings.document_dir, force=args.force
            )
            print("restored; start the app to apply any newer migrations")
    except BackupError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def _cmd_worker(args: argparse.Namespace) -> int:
    """Run document-processing workers against the shared database (JOB_MODE=queue)."""
    from ipo_engine.screening.api.dependencies import Container
    from ipo_engine.screening.core.config import get_settings
    from ipo_engine.screening.services.worker import run_forever

    settings = get_settings().model_copy(update={"job_mode": "queue"})
    container = Container.build(settings)
    container.documents.requeue_expired()
    threads = args.threads or max(1, settings.worker_threads)
    print(f"worker: {threads} thread(s); Ctrl-C to stop", file=sys.stderr)
    run_forever(container.documents, threads)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ipo", description="IPO Engine: IPO offer-document analysis")
    p.add_argument("--version", action="version", version=f"ipo {__version__}")
    p.add_argument("--data-dir", default="data", help="working data directory (default: data)")
    sub = p.add_subparsers(dest="cmd", required=True)

    ing = sub.add_parser("ingest", help="download documents listed in a sources TOML")
    ing.add_argument("--sources", default="data/sources.toml")
    ing.add_argument("--min-interval", type=float, default=3.0, help="seconds between requests")
    ing.set_defaults(func=_cmd_ingest)

    par = sub.add_parser("parse", help="parse ingested PDFs into page-tagged blocks and tables")
    par.add_argument("--doc-id", action="append", help="limit to this doc_id (repeatable)")
    par.add_argument("--max-pages", type=int, help="parse only the first N pages")
    par.add_argument(
        "--workers", type=int, default=default_workers(), help="parallel processes per document"
    )
    par.add_argument("--force", action="store_true", help="re-parse even if output is up to date")
    par.set_defaults(func=_cmd_parse)

    ana = sub.add_parser("analyze", help="extract financial values and run verification checks")
    ana.add_argument("--doc-id", action="append", help="limit to this doc_id (repeatable)")
    ana.add_argument(
        "--workers",
        type=int,
        default=default_workers(),
        help="filings analysed at the same time, in separate processes (1: one after the other)",
    )
    ana.set_defaults(func=_cmd_analyze)

    rep = sub.add_parser("report", help="write one HTML page per analysed filing")
    rep.add_argument("--doc-id", action="append", help="limit to this doc_id (repeatable)")
    rep.set_defaults(func=_cmd_report)

    bri = sub.add_parser(
        "brief", help="a one-page brief per filing (what to read first) and a triage table"
    )
    bri.add_argument("--doc-id", action="append", help="limit to this doc_id (repeatable)")
    bri.add_argument(
        "--text", action="store_true", help="print the brief(s) instead of writing HTML"
    )
    bri.set_defaults(func=_cmd_brief)

    dif = sub.add_parser("diff", help="what changed between two versions of the same offering")
    dif.add_argument("old", help="doc_id of the earlier version")
    dif.add_argument("new", help="doc_id of the later version")
    dif.set_defaults(func=_cmd_diff)

    lab = sub.add_parser("label-init", help="write draft label files pre-filled from the extractor")
    lab.add_argument("--doc-id", action="append", help="limit to this doc_id (repeatable)")
    lab.add_argument("--labels-dir", default="labels")
    lab.add_argument("--force", action="store_true", help="overwrite an existing draft")
    lab.set_defaults(func=_cmd_label_init)

    chk = sub.add_parser("label-check", help="validate label files against the PDFs")
    chk.add_argument("--labels-dir", default="labels")
    chk.set_defaults(func=_cmd_label_check)

    add = sub.add_parser("add", help="register a PDF you already have (no download)")
    add.add_argument("pdf", help="path to the PDF")
    add.add_argument("--doc-id", required=True, help="short id, e.g. acme_drhp_2026")
    add.add_argument("--issuer", required=True)
    add.add_argument("--doc-type", default="drhp", choices=["drhp", "rhp", "prospectus"])
    add.add_argument("--platform", default="mainboard", choices=["mainboard", "sme"])
    add.add_argument("--filed", help="filing date, YYYY-MM-DD (optional)")
    add.set_defaults(func=_cmd_add)

    run = sub.add_parser(
        "run", help="do everything for one PDF: add, parse, analyze, brief, report"
    )
    run.add_argument("pdf", help="path to the PDF")
    run.add_argument("--doc-id", help="short id (default: made from the file name)")
    run.add_argument("--issuer", help="company name (default: the file name)")
    run.add_argument("--doc-type", default="drhp", choices=["drhp", "rhp", "prospectus"])
    run.add_argument("--platform", default="mainboard", choices=["mainboard", "sme"])
    run.add_argument("--filed", help="filing date, YYYY-MM-DD (optional)")
    run.set_defaults(func=_cmd_run)

    srv = sub.add_parser("serve", help="run the screening and review app's API locally")
    srv.add_argument("--host", default="127.0.0.1", help="default: this machine only")
    srv.add_argument("--port", type=int, default=8000)
    srv.set_defaults(func=_cmd_serve)

    ev = sub.add_parser("eval", help="score extracted facts against the label files")
    ev.add_argument("--labels-dir", default="labels")
    ev.set_defaults(func=_cmd_eval)

    keys = sub.add_parser("keys", help="API key helpers for the screening app")
    keys_sub = keys.add_subparsers(dest="keys_cmd", required=True)
    kh = keys_sub.add_parser(
        "hash", help="print the sha256= form of a key read from stdin (for API_KEYS)"
    )
    kh.set_defaults(func=_cmd_keys_hash)

    bk = sub.add_parser("backup", help="back up and restore the database and stored documents")
    bk_sub = bk.add_subparsers(dest="backup_cmd", required=True)
    bc = bk_sub.add_parser("create", help="write a verified backup folder")
    bc.add_argument("--out", required=True, help="directory to put the backup folder in")
    bv = bk_sub.add_parser("verify", help="check a backup folder's checksums and integrity")
    bv.add_argument("folder")
    br = bk_sub.add_parser("restore", help="restore a backup into the configured database")
    br.add_argument("folder")
    br.add_argument("--force", action="store_true", help="replace an existing database")
    bk.set_defaults(func=_cmd_backup)

    wk = sub.add_parser("worker", help="process queued documents (use with JOB_MODE=queue)")
    wk.add_argument("--threads", type=int, default=0, help="default: WORKER_THREADS, at least 1")
    wk.set_defaults(func=_cmd_worker)

    acct = sub.add_parser("accounts", help="organisations, members and tokens (accounts mode)")
    acct_sub = acct.add_subparsers(dest="accounts_cmd", required=True)
    co = acct_sub.add_parser("create-org", help="create an organisation")
    co.add_argument("name")
    am = acct_sub.add_parser("add-member", help="add a person (created if new) to an organisation")
    am.add_argument("org", help="organisation id")
    am.add_argument("email")
    am.add_argument("--role", choices=["viewer", "analyst", "reviewer", "admin"], default="viewer")
    ct = acct_sub.add_parser("create-token", help="print a new personal API token, once")
    ct.add_argument("org", help="organisation id")
    ct.add_argument("email")
    ct.add_argument("--name", default="cli")
    ct.add_argument("--days", type=int, default=90)
    us = acct_sub.add_parser(
        "usage", help="per-organisation usage counts (for your own accounting)"
    )
    us.add_argument("--days", type=int, default=30)
    po = acct_sub.add_parser("purge-org", help="erase a deleted organisation's data for good")
    po.add_argument("org", help="organisation id (it must already be deleted)")
    for name, text in (("suspend", "block a person everywhere"), ("reinstate", "undo suspend")):
        sp = acct_sub.add_parser(name, help=text)
        sp.add_argument("email")
    acct.set_defaults(func=_cmd_accounts)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())

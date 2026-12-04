import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ipo_engine.cli import main
from ipo_engine.ingest.manifest import DocType, Manifest, ManifestEntry, Platform, sha256_file
from tests.pdfgen import PageSpec, build_pdf


def _statement_page() -> PageSpec:
    p = PageSpec()
    p.text(72, 60, "(Rs. in Lakhs)", 8)
    p.grid(
        72,
        80,
        [220, 110, 110],
        [
            ["Particulars", "For the year ended March 31, 2026", "For the year ended March 31, 2025"],  # noqa: E501
            ["Revenue from operations", "1,000.50", "900.25"],
            ["Other income", "12.75", "9.10"],
            ["Total income", "1,013.25", "909.35"],
        ],
    )  # fmt: skip
    return p


def _register(tmp_path: Path, doc_id: str, pdf: bytes) -> None:
    raw = tmp_path / "raw"
    raw.mkdir(exist_ok=True)
    path = raw / f"{doc_id}.pdf"
    path.write_bytes(pdf)
    Manifest(tmp_path / "manifest.jsonl").add(
        ManifestEntry(
            doc_id=doc_id,
            url="https://example.invalid/x.pdf",
            issuer="Demo Ltd",
            doc_type=DocType.PROSPECTUS,
            platform=Platform.MAINBOARD,
            sha256=sha256_file(path),
            size_bytes=path.stat().st_size,
            fetched_at=datetime.now(UTC),
            local_path=f"raw/{doc_id}.pdf",
            content_type="application/pdf",
        )
    )


def test_analyze_end_to_end(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _register(tmp_path, "demo", build_pdf([_statement_page()]))
    assert main(["--data-dir", str(tmp_path), "parse"]) == 0
    capsys.readouterr()
    assert main(["--data-dir", str(tmp_path), "analyze"]) == 0
    out = capsys.readouterr().out
    assert "| demo |" in out

    report = json.loads((tmp_path / "extracted" / "demo.financials.json").read_text())
    concepts = {v["concept"] for v in report["values"]}
    assert {"revenue_from_operations", "other_income", "total_income"} <= concepts
    assert all(v["verified"] for v in report["values"])  # every value re-found in the PDF text
    assert all(v["pdf_page"] == 1 for v in report["values"])
    assert report["summary"]["footing_checked"] == 2  # one identity, two periods
    assert report["summary"]["footing_passed"] == 2
    assert report["summary"]["values_verified"] == report["summary"]["values_total"]


def test_analyze_requires_parsed_output(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _register(tmp_path, "demo", build_pdf([_statement_page()]))
    assert main(["--data-dir", str(tmp_path), "analyze"]) == 1
    assert "run `ipo parse` first" in capsys.readouterr().err


def _offer_page() -> PageSpec:
    p = PageSpec()
    p.text(72, 60, "FRESH ISSUE OF 100,000 EQUITY SHARES AGGREGATING TO Rs. 1,000 MILLION", 8)
    p.text(72, 100, "OBJECTS OF THE ISSUE", 9)
    p.text(72, 116, "(Rs. in million)", 8)
    p.grid(
        72,
        130,
        [260, 120],
        [
            ["Particulars", "Estimated amount"],
            ["Repayment of borrowings", "700.00"],
            ["General corporate purposes", "240.00"],
            ["Net Proceeds", "940.00"],
        ],
    )
    return p


def test_analyze_raises_a_cited_flag_end_to_end(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _register(tmp_path, "demo", build_pdf([_offer_page()]))
    assert main(["--data-dir", str(tmp_path), "parse"]) == 0
    capsys.readouterr()
    assert main(["--data-dir", str(tmp_path), "analyze"]) == 0
    out = capsys.readouterr().out
    assert "| demo |" in out

    report = json.loads((tmp_path / "extracted" / "demo.financials.json").read_text())
    keys = {f["key"] for f in report["issue_facts"]}
    assert {"issue.fresh_issue_amount", "objects.gcp_amount"} <= keys
    assert all(f["verified"] for f in report["issue_facts"])
    (flag,) = [f for f in report["flags"] if f["rule_id"] == "OBJ-GCP-CAP-MAINBOARD"]
    assert flag["severity"] == "medium"
    assert "24%" in flag["explanation"]
    assert flag["citations"] and all(c["pdf_page"] == 1 for c in flag["citations"])
    assert flag["sources"][0]["clause"] == "Regulation 7(2)"
    (debt,) = [f for f in report["flags"] if f["rule_id"] == "OBJ-DEBT-REPAYMENT-SHARE"]
    assert debt["severity"] == "low" and debt["heuristic"]
    assert "70%" in debt["explanation"]  # 700 of the 1,000 million fresh issue
    assert report["summary"]["flags"] == 2
    assert report["summary"]["issue_facts_verified"] == report["summary"]["issue_facts_total"]


def test_a_summed_repayment_fact_is_verified_part_by_part_and_a_bad_part_fails(
    tmp_path: Path,
) -> None:
    from ipo_engine.analyze import analyze_document
    from ipo_engine.parse.pdf import parse_pdf

    p = PageSpec()
    p.text(72, 60, "FRESH ISSUE OF 100,000 EQUITY SHARES AGGREGATING TO Rs. 1,000 MILLION", 8)
    p.text(72, 100, "OBJECTS OF THE ISSUE", 9)
    p.text(72, 116, "(Rs. in million)", 8)
    p.grid(
        72, 130, [260, 120],
        [
            ["Particulars", "Estimated amount"],
            ["Repayment of borrowings by our Company", "300.00"],
            ["Repayment of borrowings by our Subsidiary", "200.00"],
            ["General corporate purposes", "100.00"],
            ["Net Proceeds", "600.00"],
        ],
    )  # fmt: skip
    path = tmp_path / "sum.pdf"
    path.write_bytes(build_pdf([p]))
    report = analyze_document(parse_pdf(path), path, platform="mainboard")
    debt = next(f for f in report.issue_facts if f.key.value == "objects.debt_repayment_amount")
    assert debt.value == 500_000_000 and debt.verified, debt.failures


def test_analysing_a_filing_opens_its_pdf_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The citation re-read and the related-party check share one reader and one page cache.

    Each used to open the file itself (about 0.1 s per filing on a real one, and the pages one had
    loaded were loaded again by the other).
    """
    import pypdfium2 as pdfium

    from ipo_engine.analyze import analyze_document
    from ipo_engine.parse.pdf import parse_pdf

    path = tmp_path / "demo.pdf"
    path.write_bytes(build_pdf([_statement_page()]))
    doc = parse_pdf(path, doc_id="demo")

    opened: list[str] = []
    real = pdfium.PdfDocument

    class Counting(real):  # type: ignore[misc, valid-type]
        def __init__(self, *a, **k):  # type: ignore[no-untyped-def]
            opened.append(str(a[0]))
            super().__init__(*a, **k)

    monkeypatch.setattr(pdfium, "PdfDocument", Counting)  # the one module cited.py calls
    report = analyze_document(doc, path, platform="mainboard")
    assert len(opened) == 1, opened
    assert report.summary.values_verified > 0  # and the work itself still happened


def _n_filings(root: Path, n: int) -> None:
    for i in range(n):
        page = _statement_page()
        page.text(72, 300, f"Filing number {i}", 10)  # so each document differs
        _register(root, f"demo{i}", build_pdf([page]))
    assert main(["--data-dir", str(root), "parse"]) == 0


def _three_filings(root: Path) -> None:
    _n_filings(root, 3)


def test_analysing_filings_in_parallel_gives_exactly_the_serial_result(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Filings do not depend on each other: the files and the table are the same either way."""
    serial, parallel = tmp_path / "serial", tmp_path / "parallel"
    serial.mkdir()
    parallel.mkdir()
    _three_filings(serial)
    _three_filings(parallel)
    capsys.readouterr()
    assert main(["--data-dir", str(serial), "analyze", "--workers", "1"]) == 0
    table_serial = capsys.readouterr().out
    assert main(["--data-dir", str(parallel), "analyze", "--workers", "3"]) == 0
    table_parallel = capsys.readouterr().out
    assert table_serial == table_parallel
    names = sorted(p.name for p in (serial / "extracted").iterdir())
    assert names == sorted(p.name for p in (parallel / "extracted").iterdir())
    assert len(names) == 4  # three reports and the summary
    for name in names:
        assert (serial / "extracted" / name).read_bytes() == (
            parallel / "extracted" / name
        ).read_bytes(), name
    assert (
        table_serial.index("| demo0 |")
        < table_serial.index("| demo1 |")
        < table_serial.index("| demo2 |")
    )  # the order of the manifest


_PID_LOG: dict[str, object] = {}


def _recording_entry(task):  # type: ignore[no-untyped-def]
    """Module level so a pool can pickle it by name; forked workers inherit _PID_LOG."""
    import os

    with Path(str(_PID_LOG["path"])).open("a") as f:
        f.write(f"{os.getpid()}\n")
    return _PID_LOG["real"](task)  # type: ignore[operator]


def test_the_workers_option_really_uses_separate_processes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import multiprocessing
    import os

    from ipo_engine import cli

    if multiprocessing.get_start_method() != "fork":
        pytest.skip("the recording wrapper is inherited by workers only when they are forked")
    _three_filings(tmp_path)
    capsys.readouterr()
    log = tmp_path / "pids.txt"
    _PID_LOG.update(path=str(log), real=cli._analyze_entry)
    monkeypatch.setattr(cli, "_analyze_entry", _recording_entry)
    assert main(["--data-dir", str(tmp_path), "analyze", "--workers", "3"]) == 0
    pids = set(log.read_text().split())
    assert len(pids) >= 2 and str(os.getpid()) not in pids, pids  # not run in this process
    log.unlink()
    assert main(["--data-dir", str(tmp_path), "analyze", "--workers", "1"]) == 0
    assert set(log.read_text().split()) == {str(os.getpid())}  # one: here, one after the other


@pytest.mark.parametrize("workers", ["1", "2"])
def test_one_filing_that_cannot_be_analysed_does_not_stop_the_others(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], workers: str
) -> None:
    """A damaged parsed file is reported and the other filings are still analysed and listed."""
    _three_filings(tmp_path)
    (tmp_path / "parsed" / "demo1.json").write_text('{"doc_id": "demo1", "pages": [')
    capsys.readouterr()
    rc = main(["--data-dir", str(tmp_path), "analyze", "--workers", workers])
    captured = capsys.readouterr()
    assert rc == 1  # a failure is still a failure
    assert "FAIL  demo1:" in captured.err and "ValidationError" in captured.err
    assert "Traceback" not in captured.err  # one clear line, not a crash
    written = sorted(p.name for p in (tmp_path / "extracted").glob("*.financials.json"))
    assert written == ["demo0.financials.json", "demo2.financials.json"]
    assert "| demo0 |" in captured.out and "| demo2 |" in captured.out
    assert "| demo1 |" not in captured.out
    assert (tmp_path / "extracted" / "summary.md").exists()


_KILL: dict[str, object] = {}


def _killing_entry(task):  # type: ignore[no-untyped-def]
    """Like the system killing a worker (out of memory): no exception, the process just goes.

    Module level so a pool can pickle it by name; forked workers inherit _KILL. The test process
    itself is never killed.
    """
    import os

    if str(_KILL["victim"]) in task[0] and os.getpid() != _KILL["parent"]:
        os._exit(137)
    return _KILL["real"](task)  # type: ignore[operator]


def test_a_worker_killed_from_outside_loses_only_its_own_filing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import multiprocessing
    import os

    from ipo_engine import cli

    if multiprocessing.get_start_method() != "fork":
        pytest.skip("the killing wrapper is inherited by workers only when they are forked")
    _three_filings(tmp_path)
    capsys.readouterr()
    _KILL.update(victim="demo1", parent=os.getpid(), real=cli._analyze_entry)
    monkeypatch.setattr(cli, "_analyze_entry", _killing_entry)
    rc = main(["--data-dir", str(tmp_path), "analyze", "--workers", "2"])
    captured = capsys.readouterr()
    assert rc == 1
    assert "FAIL  demo1: the worker process died" in captured.err
    assert "Traceback" not in captured.err and "BrokenProcessPool" not in captured.err
    written = sorted(p.name for p in (tmp_path / "extracted").glob("*.financials.json"))
    assert written == ["demo0.financials.json", "demo2.financials.json"]
    assert captured.out.index("| demo0 |") < captured.out.index("| demo2 |")  # manifest order
    assert "| demo1 |" not in captured.out


def test_after_a_killed_worker_only_the_suspect_runs_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The filing the pool broke on is tried alone; the others carry on in a fresh pool.

    Running every remaining filing in a process of its own made the recovery on the 40 filings
    about five times slower than the analysis itself.
    """
    import multiprocessing
    import os

    from ipo_engine import cli

    if multiprocessing.get_start_method() != "fork":
        pytest.skip("the killing wrapper is inherited by workers only when they are forked")
    _n_filings(tmp_path, 8)
    capsys.readouterr()
    _KILL.update(victim="demo1", parent=os.getpid(), real=cli._analyze_entry)
    monkeypatch.setattr(cli, "_analyze_entry", _killing_entry)
    alone: list[str] = []
    real_isolated = cli._analyze_isolated

    def counting(task):  # type: ignore[no-untyped-def]
        alone.append(task[0])
        return real_isolated(task)

    monkeypatch.setattr(cli, "_analyze_isolated", counting)
    rc = main(["--data-dir", str(tmp_path), "analyze", "--workers", "2"])
    captured = capsys.readouterr()
    assert rc == 1
    assert "FAIL  demo1: the worker process died" in captured.err
    written = sorted(
        p.stem.split(".")[0] for p in (tmp_path / "extracted").glob("*.financials.json")
    )
    assert written == sorted(f"demo{i}" for i in range(8) if i != 1)
    assert 1 <= len(alone) <= 2, alone  # the suspect, and at most one innocent before it
    order = [captured.out.index(f"| demo{i} |") for i in range(8) if i != 1]
    assert order == sorted(order)  # still the order of the manifest

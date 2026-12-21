"""Whole pipeline with persistent input snapshots and auditable run evidence."""
import argparse
import hashlib
import json
import shutil
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import dq_checks, evaluate, report, rules
from .generate_data import append_transactions, generate
from .load_db import ROOT, load
from .run_history import (
    collect_summary,
    compare_runs,
    comparison_markdown,
    frames_sha256,
    git_branch,
    git_commit,
    load_snapshot,
    save_snapshot,
    source_worktree_dirty,
)


def _record_stage(stages, name, started, **metrics):
    stages.append({"stage": name, "duration_seconds": round(time.perf_counter() - started, 4), **metrics})


def _value_counts(frame, column):
    return {str(key): int(value) for key, value in frame[column].value_counts(dropna=False).sort_index().items()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--customers", type=int)
    parser.add_argument("--accounts", type=int)
    parser.add_argument("--transactions", type=int,
                        help="Base transaction count when creating a new snapshot (default: 100000).")
    parser.add_argument("--seed", type=int, help="Seed used only when creating a new snapshot (default: 42).")
    parser.add_argument("--append-transactions", type=int, default=0,
                        help="Add this many deterministic normal transactions to the saved base snapshot.")
    parser.add_argument("--snapshot-dir", default="output/snapshots/default",
                        help="Saved input dataset directory; created on first run and reused later.")
    parser.add_argument("--out", help="Output directory (default: output/runs/<run-id>).")
    parser.add_argument("--evidence-dir", default="evidence/runs",
                        help="Tracked run summaries and reports directory.")
    parser.add_argument("--run-id", help="Optional unique identifier for this execution.")
    parser.add_argument("--compare", help="Compare this run with a prior run ID in --evidence-dir.")
    args = parser.parse_args(argv)

    config_path = ROOT / "config.json"
    config_text = config_path.read_text(encoding="utf-8")
    config = json.loads(config_text)
    run_id = args.run_id or f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}"
    if Path(run_id).name != run_id or run_id in {".", ".."}:
        parser.error("--run-id must be a simple directory name")

    evidence_root = Path(args.evidence_dir)
    evidence_dir = evidence_root / run_id
    if evidence_dir.exists():
        parser.error(f"run evidence already exists: {evidence_dir}")
    out_dir = Path(args.out) if args.out else Path("output") / "runs" / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    evidence_dir.mkdir(parents=True, exist_ok=False)
    snapshot_dir = Path(args.snapshot_dir)
    stages = []

    started = time.perf_counter()
    frames, snapshot_manifest = load_snapshot(snapshot_dir)
    snapshot_created = frames is None
    if snapshot_created:
        customers = args.customers if args.customers is not None else 2000
        accounts = args.accounts if args.accounts is not None else 3000
        transactions = args.transactions if args.transactions is not None else 100_000
        seed = args.seed if args.seed is not None else 42
        frames = generate(customers, accounts, transactions, seed, config.get("data_profile", {}))
        snapshot_manifest = save_snapshot(frames, snapshot_dir, {
            "seed": seed,
            "requested_counts": {"customers": customers, "accounts": accounts,
                                 "transactions": transactions},
            "data_profile": config.get("data_profile", {}),
        })
    else:
        requested = snapshot_manifest.get("requested_counts", {})
        for name in ("customers", "accounts", "transactions"):
            supplied = getattr(args, name)
            if supplied is not None and supplied != requested.get(name):
                parser.error(f"--{name} does not match the saved snapshot; use a new --snapshot-dir")
        if args.seed is not None and args.seed != snapshot_manifest.get("seed"):
            parser.error("--seed does not match the saved snapshot; use a new --snapshot-dir")

    if args.append_transactions < 0:
        parser.error("--append-transactions must be non-negative")
    if args.append_transactions:
        frames = append_transactions(frames, args.append_transactions, snapshot_manifest["seed"] + 1)
    dataset_sha256 = frames_sha256(frames)
    _record_stage(
        stages, "generate_or_load_inputs", started,
        snapshot_created=snapshot_created,
        snapshot_dir=str(snapshot_dir),
        snapshot_sha256=snapshot_manifest["dataset_sha256"],
        dataset_sha256=dataset_sha256,
        appended_transactions=args.append_transactions,
        row_counts={name: len(frame) for name, frame in frames.items()},
        customers_by_segment=_value_counts(frames["customers"], "segment"),
        customers_by_country=_value_counts(frames["customers"], "country"),
        customers_by_risk_category=_value_counts(frames["customers"], "risk_category"),
    )

    db_path = out_dir / "aml.db"
    db_path.unlink(missing_ok=True)

    conn = sqlite3.connect(db_path)
    started = time.perf_counter()
    load(conn, frames)
    _record_stage(stages, "load_sqlite", started, table_rows={
        table: int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        for table in ("customers", "accounts", "transactions", "injected_label")
    })

    started = time.perf_counter()
    dq = dq_checks.run(conn, config["load_date"])
    _record_stage(stages, "data_quality", started, checks=len(dq),
                  violations=int(dq["violations"].sum()),
                  violations_by_check={row.check_name: int(row.violations) for row in dq.itertuples()})

    started = time.perf_counter()
    rules.build_clean(conn, config["load_date"])
    clean_rows = int(conn.execute("SELECT COUNT(*) FROM clean_transactions").fetchone()[0])
    raw_rows = int(conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0])
    _record_stage(stages, "clean_transactions", started,
                  raw_rows=raw_rows, clean_rows=clean_rows, excluded_rows=raw_rows - clean_rows)

    started = time.perf_counter()
    alerts = rules.run(conn, config, clean_ready=True)
    _record_stage(stages, "aml_rules", started, alert_total=len(alerts),
                  alerts_by_rule={str(key): int(value) for key, value in
                                  alerts.groupby("rule").size().sort_index().items()})

    started = time.perf_counter()
    evaluation = evaluate.run(conn)
    _record_stage(stages, "evaluation", started, evaluated_rules=len(evaluation),
                  results=json.loads(evaluation.to_json(orient="records")))

    summary = collect_summary(conn, frames)
    started = time.perf_counter()
    report.build(conn, out_dir)
    conn.close()
    _record_stage(stages, "report_generation", started,
                  output_files=sorted(path.name for path in out_dir.iterdir() if path.is_file()))

    artifacts = ("report.html", "alerts.csv", "evaluation.csv", "dq_report.csv", "transactions_daily.csv",
                 "alerts_by_profile.csv", "transactions_by_profile.csv", "customer_profile.csv")
    for filename in artifacts:
        source = out_dir / filename
        if source.exists():
            shutil.copy2(source, evidence_dir / filename)

    run_log = {
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "git_commit": git_commit(ROOT),
        "git_branch": git_branch(ROOT),
        "source_worktree_dirty": source_worktree_dirty(ROOT),
        "seed": snapshot_manifest["seed"],
        "snapshot": {
            "path": str(snapshot_dir),
            "created_in_this_run": snapshot_created,
            "dataset_sha256": snapshot_manifest["dataset_sha256"],
            "profile": snapshot_manifest.get("data_profile", {}),
            "base_requested_counts": snapshot_manifest.get("requested_counts", {}),
            "appended_transactions": args.append_transactions,
        },
        "dataset_sha256": dataset_sha256,
        "config": config,
        "config_sha256": hashlib.sha256(config_text.encode("utf-8")).hexdigest(),
        "output_dir": str(out_dir),
        "stages": stages,
        "summary": summary,
        "comparison": {"status": "not_requested", "required_command_option": "--compare <baseline-run-id>"},
        "evidence_gaps": [
            "no blacklist/reference-list version history in this demo",
            "no risk scoring model or model-version history in this demo",
            "no external feed or production batch logs in this demo",
            "repository state does not prove deployment to production",
        ],
    }
    if args.compare:
        baseline_path = evidence_root / args.compare / "run_log.json"
        if not baseline_path.exists():
            parser.error(f"baseline run log not found: {baseline_path}")
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        comparison = compare_runs(baseline, run_log)
        run_log["comparison"] = comparison
        (evidence_dir / "comparison.json").write_text(
            json.dumps(comparison, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        (evidence_dir / "comparison.md").write_text(comparison_markdown(comparison), encoding="utf-8")

    (evidence_dir / "config_snapshot.json").write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (evidence_dir / "run_log.json").write_text(
        json.dumps(run_log, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    latest_log = ROOT / "run_log.json"
    latest_log.write_text(json.dumps(run_log, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(dq.to_string(index=False), end="\n\n")
    print(evaluation.to_string(index=False), end="\n\n")
    print(f"{len(alerts)} alerts. Report: {out_dir / 'report.html'}")
    print(f"Run evidence: {evidence_dir / 'run_log.json'}")
    print(f"Latest run log: {latest_log}")
    if args.compare:
        print(f"Before/after analysis: {evidence_dir / 'comparison.md'}")


if __name__ == "__main__":
    main()

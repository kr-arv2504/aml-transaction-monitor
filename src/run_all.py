"""Whole pipeline: generate -> load -> DQ checks -> rules -> evaluation -> report."""
import argparse
import json
import sqlite3
from pathlib import Path

from . import dq_checks, evaluate, report, rules
from .generate_data import generate
from .load_db import ROOT, load


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--customers", type=int, default=2000)
    parser.add_argument("--accounts", type=int, default=3000)
    parser.add_argument("--transactions", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default="output")
    args = parser.parse_args(argv)

    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = out_dir / "aml.db"
    db_path.unlink(missing_ok=True)

    conn = sqlite3.connect(db_path)
    load(conn, generate(args.customers, args.accounts, args.transactions, args.seed))
    dq = dq_checks.run(conn, config["load_date"])
    alerts = rules.run(conn, config)
    evaluation = evaluate.run(conn)
    report.build(conn, out_dir)
    conn.close()

    print(dq.to_string(index=False), end="\n\n")
    print(evaluation.to_string(index=False), end="\n\n")
    print(f"{len(alerts)} alerts. Report: {out_dir / 'report.html'}")


if __name__ == "__main__":
    main()

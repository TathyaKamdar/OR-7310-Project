"""Print the tag of the cheapest PASSing run.

Usage:
    python pick_best.py bench regionA
    python pick_best.py partb regionB 0.5

Prints nothing and exits 1 when there is no passing run.
"""
import csv
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent


def best_bench(region):
    f = BASE / "results" / "bench_results.csv"
    if not f.is_file():
        return None
    rows = [r for r in csv.DictReader(open(f, newline=""))
            if r["region"] == region and r["check"] == "PASS" and r["final_cost"]]
    return min(rows, key=lambda r: float(r["final_cost"]))["tag"] if rows else None


def best_partb(region, alpha):
    f = BASE / "results" / "partb" / "partb_results.csv"
    if not f.is_file():
        return None
    rows = [r for r in csv.DictReader(open(f, newline=""))
            if r["region"] == region and r["check"] == "PASS"
            and abs(float(r["alpha"]) - alpha) < 1e-9 and r["objective"]]
    return min(rows, key=lambda r: float(r["objective"]))["tag"] if rows else None


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: pick_best.py <bench|partb> <region> [alpha]")
    kind, region = sys.argv[1], sys.argv[2]
    tag = (best_bench(region) if kind == "bench"
           else best_partb(region, float(sys.argv[3])))
    if not tag:
        sys.exit(1)
    print(tag)

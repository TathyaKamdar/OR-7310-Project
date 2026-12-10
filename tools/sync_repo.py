"""Re-copy the curated project files into this repository, then optionally commit.

The repository is organised by project part: part_a (cost-minimising quota
Steiner tree), part_b (blended cost / landscape objective), sensitivity, and
lower_bounds (a teammate's side, shared here with his agreement). Code used by
more than one part lives in common/.

The working tree lives in ``../provided materials`` and is never modified; this
script only reads from it. Every copied text file is scrubbed of machine-local
absolute paths and e-mail addresses, and the result is scanned for licence
files, credentials and oversized blobs before anything is staged.

Usage:
    python sync_repo.py                      # copy + scan only
    python sync_repo.py --commit "message"   # copy + scan + git commit
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SRC = REPO.parent / "provided materials"

MAX_BYTES = 50 * 1024 * 1024
# .svg is XML, so it is scrubbed and scanned like any other text file.
TEXT_SUFFIXES = {".py", ".md", ".txt", ".csv", ".json", ".ipynb", ".mod",
                 ".ps1", ".run", ".dat", ".cfg", ".yml", ".yaml", ".svg"}

# ---------------------------------------------------------------- what to copy

# Used by more than one part, or supplied with the course materials.
COMMON = [
    "load_data.py", "check_plan.py", "archive.py", "summarize.py", "figures.py",
    "package_for_peng.py", "make_notebook.py",
    # supplied with the course materials, unmodified
    "project_helpers.py", "run_model.py",
]

PART_A_CODE = ["benchmark.py", "run_baseline.py", "cable_polish.py", "shrink.py",
               "terminals.py", "corridor.py", "solve_corridor.py", "seed_stats.py",
               # turns Peng's lower-bound selections into feasible plans; its
               # outputs are the *_peng* files under results/plans, which the
               # glob below already copies, so the producer travels with them
               "lb_to_ub.py"]
PART_A_MODELS = ["quota_steiner.mod", "quota_steiner_v2.mod"]
PART_A_FIGURES = ["fig1_methods_regionA.png", "fig1_methods_regionB.png",
                  "fig2_convergence_regionB.png", "fig4_map_regionA_cost.png",
                  "fig6_map_regionB_cost.png", "convergence_regionB.png"]

PART_B_CODE = ["partb.py", "run_partb_ampl.py", "partb_polish.py",
               "partb_lower_bounds.py", "partb_bounds.py",
               "prove_partb_alpha.py", "premium_curve.py"]
PART_B_MODELS = ["quota_steiner_partB.mod", "quota_steiner_eps.mod",
                 "quota_steiner_budget.mod"]
PART_B_FIGURES = ["fig3_partb_tradeoff.png", "fig5_map_regionA_alpha0.png",
                  "fig7_map_regionB_alpha0.png", "fig8_partb_bounds.png",
                  "fig8_partb_bounds.svg", "premium_curve_regionA.png"]

# Method-comparison visuals. The brief asked for these at code/method_visuals
# and figures/method_comparison, but this repository is organised by project
# part and has no top-level code/ or figures/; comparing the upper-bound
# methods is Part A work, so they go under part_a/.
MV_CODE = ["mv_common.py", "sa_logged.py", "fig1_convergence.py",
           "fig2_robustness.py", "fig3_time_to_best.py", "fig4_pipeline.py",
           "fig5_maps.py", "fig6_sa_temperature.py", "reconcile.py"]
MV_DOCS = ["CAPTIONS.md", "RECONCILIATION.md"]

SENS_CODE_AT_ROOT = ["sensitivity_summary.py"]
SENS_CODE = ["common.py", "s1_quota.py", "s2_fragility.py", "s3_visibility.py",
             "figures_sens.py", "run_sensitivity_queue.ps1",
             "pause_sensitivity.ps1", "run_sensitivity.ps1",
             "run_sensitivity_resume.ps1"]

DOCS = {
    "OVERNIGHT_REPORT.md": "OVERNIGHT_REPORT.md",
    "LLM_use_log.md": "LLM_use_log.md",
    "share_with_peng/README_ub.md": "UPPER_BOUND_AND_PARTB_REPORT.md",
    "sensitivity/SENSITIVITY_REPORT.md": "SENSITIVITY_REPORT.md",
    "method_visuals/VISUALS_REPORT.md": "METHOD_VISUALS_REPORT.md",
    "MACHINES.md": "MACHINES.md",
}

NOTEBOOKS = {"share_with_peng/upper_bound_main.ipynb": "upper_bound_main.ipynb"}
ROOT_FILES = ["requirements.txt"]

# A report is written to sit beside its own figures in the working tree. Here
# it lives in docs/, one level away from them, so its relative links are
# rewritten on copy rather than being left broken.
DOC_LINK_FIXES = {
    "SENSITIVITY_REPORT.md": [("](figures/", "](../sensitivity/figures/")],
}

# A flat result file belongs to Part B if its name mentions the blended
# objective; everything else in results/ is Part A.
_PART_B_RESULT = re.compile(r"_pb|partb|_prem", re.I)
# Summaries of the sensitivity studies happen to live in results/; they belong
# with the study they summarise, not with Part A.
_SENS_RESULT = re.compile(r"^sensitivity_summary", re.I)

# Peng's own result files, committed with his agreement. The list does double
# duty: it says what to copy out of peng/results, and it keeps those same names
# from being swept into part_a/results by the globs over the working tree's
# results/ folder, where two of them now sit so that lb_to_ub.py can read them.
# Only names that are unambiguously his appear here: regionA_edges.csv and
# friends are OUR files with the same shape, and must keep copying as ours.
PENG_RESULTS = [
    "regionA_lower_bounds.json", "regionB_lower_bounds.json",
    "regionA_lower_bounds.csv", "regionB_lower_bounds.csv",
    "regionB_weighted_lower_bounds.json", "regionB_weighted_lower_bounds.csv",
    "regionB_weighted_lower_bounds_summary.csv",
]
PENG_ROUTED = set(PENG_RESULTS)
PENG_HOME = "lower_bounds/results"

# Ours, not his, despite living in peng/code so that it can import his module.
OUR_LB_CODE = ["lb4_steiner_ratio.py"]

# Never copied, whoever they belong to: a solver log names the licence and its
# licensee, so it is treated exactly like a licence file.
NEVER_COPY = {".log", ".lic"}

LOWER_BOUNDS_README = """# Lower bounds

This side of the project is **Peng's** work: LB1, LB2 and the certified LB3,
all computed on machine M2 (see docs/MACHINES.md).

His result files are committed here, in `results/`, with his agreement. They
are the source of every lower bound quoted below:

| File | What it holds |
|---|---|
| `results/regionA_lower_bounds.json`, `results/regionB_lower_bounds.json` | LB1, LB2 and both LB3 variants per instance, each with the turbine set it selected |
| `results/regionA_lower_bounds.csv`, `results/regionB_lower_bounds.csv` | the same bounds as a flat table |
| `results/regionB_weighted_lower_bounds.json`, `results/regionB_weighted_lower_bounds.csv` | the per-alpha weighted run behind the Part B bounds |
| `results/regionB_weighted_lower_bounds_summary.csv` | the summary that this repository's Part B table and figure read |

Two things of his are deliberately **not** here. His notebook (`main.ipynb`) and
his solver code (`lower_bounds.py`) are his to publish, and were not asked for.
No solver log travels at all, from either side: a Gurobi log names the licence
and its licensee.

## Part A: the headline bounds

| Instance | Best certified lower bound | Source |
|---|---|---|
| regionA | 54.949206 | Gurobi optimality proof on the full model (ours, M1) |
| regionB | 248.652955 | LB4, the Steiner-ratio bound (ours, M1) |

Region B therefore carries a **4.37%** gap against our best plan of 260.014347,
down from the 11.95% that Peng's LB3 left.

### LB4, and what it does and does not replace

`code/lb4_steiner_ratio.py`, output in `results/regionA_lb4.json` and
`results/regionB_lb4.json`, computed on M1. The cable costs are exact
straight-line distances - the script rebuilds planar coordinates from the cost
matrix and re-derives every cable, agreeing to 8.5e-14 M EUR - so any connecting
network, junctions included, is at least 0.824 times the minimum spanning tree of
the points it joins (Chung and Graham, 1985). Minimising that over quota-feasible
turbine sets, plus the one substation charge every plan pays, bounds the whole
problem from below. It is solved with Peng's LB3 MILP, with straight-line
distances in place of shortest-path costs.

| Region | LB4 | Peng's best LB3 | Best plan | Gap on LB4 |
|---|---|---|---|---|
| regionA | 52.071316 | 46.667003 | 54.949206 | 5.24%, and slack: Region A is already proven optimal |
| regionB | 248.652955 | 228.944031 | 260.014347 | 4.37% |

LB4 prices **cost only**. It is therefore the better bound for Part A and for the
Part B column at alpha = 1, where the objective is the cost, and it says nothing
at all about any alpha below 1 - there Peng's weighted LB3 remains the only
bound we have. Note that `part_b/results/partb_bounds_official.csv` and
`part_b/figures/fig8_partb_bounds.png` still quote LB3's 228.944031 in the
alpha = 1 row: they have deliberately not been regenerated, because propagating
LB4 into the Part B tables was not part of the work that produced it.

## Part B: the official lower bounds, one per alpha

Region B's Part B bounds are Peng's **weighted LB3 (beta = 66/130)**, which is
the same coefficient as kappa = 33/65. These replace the blended knapsack as
the official bound at every alpha.

| alpha | our best plan | LB3 (beta = 66/130) | gap | our knapsack (cross-check) |
|---|---|---|---|---|
| 0 | 690.286460 | 524.787371 | 23.98% | 398.352700 |
| 0.25 | 585.039489 | 451.638080 | 22.80% | 350.057300 |
| 0.5 | 477.768588 | 378.488429 | 20.78% | 300.649700 |
| 0.75 | 369.885645 | 305.259784 | 17.47% | 250.790100 |
| 1 | 260.014347 | 228.944031 | 11.95% | 200.820400 |

Our own blended knapsack (`part_b/code/partb_lower_bounds.py`) is kept as an
independent cross-check, not as the bound: all five of its Region B values
reproduce Peng's **LB2** column exactly, which is the reason to trust his much
stronger LB3. The full table is
`part_b/results/partb_bounds_official.csv` and the figure is
`part_b/figures/fig8_partb_bounds.png`.

Region A's Part B bounds remain ours, from AMPL on the full graph (M1). **Four**
of the five alphas are now proven: alpha = 0.75 was closed on M1 with
`part_b/code/prove_partb_alpha.py`, reaching a 0.0000% gap at objective
71.501230 after 47,971 nodes and 727 s, which confirmed the plan already held
rather than improving on it.

## His plans, re-checked here

Both of Peng's exported plans were re-scored against the full original data
with our `check_plan.py`:

| Instance | Cost | Verdict |
|---|---|---|
| regionA | 54.949206 | PASS, and node-for-node and edge-for-edge identical to our optimal plan |
| regionB | 826.561598 | PASS, valid but far above our 260.014347, so it changes no upper bound |

Note on naming: kappa is called `alpha` in Peng's `lower_bounds.py`, and beta in
his weighted summary. It is renamed here so it cannot be confused with the
Part B blend parameter alpha.
"""

# ------------------------------------------------------------------ scrubbing
# A home path turns up in three spellings: the plain Windows one, the
# JSON-escaped one with doubled separators found inside notebooks, and the
# POSIX-style one. A single separator sub-pattern covers all three.

_SEP = r"[\\/]{1,2}"
_ROOT = re.compile(r"[A-Za-z]:" + _SEP + r"Users" + _SEP +
                   r"[^\"'<>|\n]*?provided materials", re.I)
_HOME = re.compile(r"[A-Za-z]:" + _SEP + r"Users" + _SEP + r"[^\"'<>|\n\\/]+", re.I)
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_USERPATH = re.compile(r"[A-Za-z]:" + _SEP + r"Users" + _SEP, re.I)
# Any other machine-local absolute path, such as the anaconda3 install path
# that Jupyter writes into a traceback. The lookbehind holds the drive letter
# to a single character so that a URL scheme is not read as a drive.
_DRIVE = re.compile(r"""(?<![A-Za-z0-9])[A-Za-z]:""" + _SEP + r"""[^\s"'<>|,;)\]]*""")

# Token and key formats are fixed case; matching them case-insensitively
# collides with the base64 image data stored inside notebooks.
_SECRET_CASED = re.compile(
    r"ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    r"|\bAKIA[0-9A-Z]{16}\b|-----BEGIN [A-Z ]*PRIVATE KEY-----")
_SECRET_ANY = re.compile(
    r"(api[_-]?key|secret|password|passwd|auth[_-]?token|access[_-]?token)"
    r"\s*[:=]\s*['\"][^'\"]{6,}", re.I)


def scrub(text):
    """Replace machine-local paths and e-mail addresses. Returns (text, n_changes)."""
    text, a = _ROOT.subn("<project>", text)
    text, b = _HOME.subn("<home>", text)
    text, c = _DRIVE.subn("<path>", text)
    text, d = _EMAIL.subn("<email removed>", text)
    return text, a + b + c + d


def copy_one(src, dst, report):
    """Copy one file, scrubbing it first if it is text."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() in TEXT_SUFFIXES:
        clean, n = scrub(src.read_text(encoding="utf-8", errors="replace"))
        dst.write_text(clean, encoding="utf-8", newline="")
        if n:
            report.append(f"scrubbed {n} personal reference(s) from {dst.relative_to(REPO)}")
    else:
        shutil.copy2(src, dst)


def copy_named(names, src_dir, dst_dir, report, label, routed=True):
    """Copy a fixed list of filenames, noting any that are absent.

    ``routed`` keeps Peng's result files out of our own parts: they are copied
    once, by the one call that passes ``routed=False``.
    """
    n = 0
    for name in names:
        f = src_dir / name
        if routed and name in PENG_ROUTED:
            report.append(f"{name}: Peng's, filed under {PENG_HOME} instead")
            continue
        if f.is_file():
            copy_one(f, dst_dir / name, report)
            n += 1
        else:
            report.append(f"MISSING {label}: {name} - skipped")
    return n


def copy_tree(src_dir, dst_dir, report, pattern="*", where=None, routed=True):
    """Copy files directly inside src_dir into dst_dir, optionally filtered."""
    if not src_dir.is_dir():
        report.append(f"MISSING directory {src_dir.name} - skipped")
        return 0
    n = 0
    for f in sorted(src_dir.glob(pattern)):
        if not f.is_file() or f.suffix == ".bak":
            continue
        if routed and f.name in PENG_ROUTED:
            report.append(f"{f.name}: Peng's, filed under {PENG_HOME} instead")
            continue
        if where is not None and not where(f.name):
            continue
        copy_one(f, dst_dir / f.name, report)
        n += 1
    return n


def safety_scan():
    """Return a list of reasons the repository must not be committed."""
    problems = []
    for f in sorted(REPO.rglob("*")):
        if not f.is_file() or ".git" in f.parts:
            continue
        rel = f.relative_to(REPO)
        if f.suffix.lower() in NEVER_COPY or f.name.lower() in {"ampl.lic", "gurobi.lic"}:
            problems.append(f"LICENCE FILE OR SOLVER LOG {rel}")
            continue
        if f.name in PENG_ROUTED and rel.parent.as_posix() != PENG_HOME:
            problems.append(f"PENG'S FILE FILED AS OURS {rel}")
            continue
        size = f.stat().st_size
        if size > MAX_BYTES:
            problems.append(f"OVER 50 MB ({size / 1e6:.1f} MB) {rel}")
            continue
        if f.suffix.lower() not in TEXT_SUFFIXES:
            continue
        txt = f.read_text(encoding="utf-8", errors="replace")
        m = _SECRET_CASED.search(txt) or _SECRET_ANY.search(txt)
        if m:
            problems.append(f"POSSIBLE CREDENTIAL in {rel}: {m.group(0)[:40]}")
        if _EMAIL.search(txt):
            problems.append(f"E-MAIL ADDRESS in {rel}")
        m = _USERPATH.search(txt) or _DRIVE.search(txt)
        if m:
            problems.append(f"ABSOLUTE LOCAL PATH in {rel}: {m.group(0)[:40]}")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", metavar="MESSAGE", help="git add -A and commit")
    a = ap.parse_args()

    if not SRC.is_dir():
        sys.exit(f"cannot find the working tree at {SRC}")

    report, counts = [], {}
    res = SRC / "results"
    sens = SRC / "sensitivity"

    counts["common"] = copy_named(COMMON, SRC, REPO / "common", report, "common")

    # ---- part A: the cost-minimising quota Steiner tree
    pa = REPO / "part_a"
    counts["part_a code"] = copy_named(PART_A_CODE, SRC, pa / "code", report, "part A")
    counts["part_a code"] += copy_named(PART_A_MODELS, SRC, pa / "code" / "models",
                                        report, "part A model")
    def _part_a(n):
        return not _PART_B_RESULT.search(n) and not _SENS_RESULT.search(n)

    counts["part_a results"] = copy_tree(
        res, pa / "results", report, "*.csv", _part_a)
    counts["part_a results"] += copy_tree(
        res, pa / "results", report, "*.json", _part_a)
    counts["part_a results"] += copy_tree(res / "plans", pa / "results" / "plans", report)
    counts["part_a results"] += copy_tree(res / "traces", pa / "results" / "traces", report)
    counts["part_a figures"] = copy_named(PART_A_FIGURES, res / "figures",
                                          pa / "figures", report, "part A figure")

    # ---- method-comparison visuals (Part A: comparing the eight UB methods)
    mv = SRC / "method_visuals"
    counts["method visuals"] = copy_named(MV_CODE, mv / "scripts",
                                          pa / "code" / "method_visuals",
                                          report, "method-visuals script")
    mvfig = pa / "figures" / "method_comparison"
    counts["method visuals"] += copy_tree(mv / "figures", mvfig, report, "*.png")
    counts["method visuals"] += copy_tree(mv / "figures", mvfig, report, "*.svg")
    counts["method visuals"] += copy_named(MV_DOCS, mv / "figures", mvfig,
                                           report, "method-visuals doc")
    counts["method visuals"] += copy_tree(mv / "data",
                                          pa / "results" / "method_visuals",
                                          report, "*.csv")
    counts["method visuals"] += copy_tree(mv / "data",
                                          pa / "results" / "method_visuals",
                                          report, "*.json")

    # ---- part B: the blended cost / landscape objective
    pb = REPO / "part_b"
    counts["part_b code"] = copy_named(PART_B_CODE, SRC, pb / "code", report, "part B")
    counts["part_b code"] += copy_named(PART_B_MODELS, SRC, pb / "code" / "models",
                                        report, "part B model")
    counts["part_b results"] = copy_tree(
        res, pb / "results", report, "*.csv", lambda n: bool(_PART_B_RESULT.search(n)))
    counts["part_b results"] += copy_tree(
        res, pb / "results", report, "*.json", lambda n: bool(_PART_B_RESULT.search(n)))
    counts["part_b results"] += copy_tree(res / "partb", pb / "results", report, "*.csv")
    counts["part_b results"] += copy_tree(res / "partb", pb / "results", report, "*.json")
    counts["part_b results"] += copy_tree(res / "partb" / "plans",
                                          pb / "results" / "plans", report)
    counts["part_b figures"] = copy_named(PART_B_FIGURES, res / "figures",
                                          pb / "figures", report, "part B figure")

    # ---- sensitivity analysis
    sa = REPO / "sensitivity"
    counts["sensitivity code"] = copy_named(SENS_CODE, sens / "scripts", sa / "code",
                                            report, "sensitivity script")
    counts["sensitivity code"] += copy_named(SENS_CODE_AT_ROOT, SRC, sa / "code",
                                             report, "sensitivity script")
    counts["sensitivity results"] = copy_tree(sens / "results", sa / "results", report)
    counts["sensitivity results"] += copy_tree(
        res, sa / "results", report, "*.csv", lambda n: bool(_SENS_RESULT.search(n)))
    counts["sensitivity results"] += copy_tree(sens / "results" / "plans",
                                               sa / "results" / "plans", report)
    counts["sensitivity figures"] = copy_tree(sens / "figures", sa / "figures",
                                              report, "*.png")

    # ---- lower bounds: Peng's side, committed with his agreement. His result
    # files only: his notebook and lower_bounds.py are his to publish, and a
    # solver log never travels at all.
    lb = REPO / "lower_bounds"
    lb.mkdir(parents=True, exist_ok=True)
    (lb / "README.md").write_text(LOWER_BOUNDS_README, encoding="utf-8", newline="")
    counts["lower_bounds"] = 1 + copy_named(PENG_RESULTS, SRC / "peng" / "results",
                                            lb / "results", report, "Peng's result",
                                            routed=False)
    # LB4 is ours, computed on M1. The script sits next to Peng's lower_bounds.py
    # because it imports from it, but neither it nor its output is his.
    counts["lower_bounds"] += copy_named(OUR_LB_CODE, SRC / "peng" / "code",
                                         lb / "code", report, "LB4 script")
    counts["lower_bounds"] += copy_tree(SRC / "peng" / "code" / "results",
                                        lb / "results", report, "*_lb4.json")

    counts["docs"] = 0
    for rel, name in DOCS.items():
        f = SRC / rel
        if f.is_file():
            dst = REPO / "docs" / name
            copy_one(f, dst, report)
            fixes = DOC_LINK_FIXES.get(name, [])
            if fixes:
                txt = dst.read_text(encoding="utf-8")
                n = 0
                for old, new in fixes:
                    n += txt.count(old)
                    txt = txt.replace(old, new)
                dst.write_text(txt, encoding="utf-8", newline="")
                if n:
                    report.append(f"repointed {n} relative link(s) in docs/{name}")
            counts["docs"] += 1
        else:
            report.append(f"MISSING doc {rel} - skipped")

    counts["notebooks"] = 0
    for rel, name in NOTEBOOKS.items():
        f = SRC / rel
        if f.is_file():
            copy_one(f, REPO / "notebooks" / name, report)
            counts["notebooks"] += 1

    counts["root files"] = copy_named(ROOT_FILES, SRC, REPO, report, "root file")

    print("copied:")
    for k, v in counts.items():
        print(f"  {k:22s} {v}")
    if report:
        print("\nnotes:")
        for line in report:
            print(f"  {line}")

    problems = safety_scan()
    print("\nsafety scan:")
    if problems:
        for p in problems:
            print(f"  REFUSE {p}")
        sys.exit("safety scan failed - nothing was committed")
    print("  clean: no licence files, no credentials, no e-mail addresses,")
    print("  no absolute user paths, nothing over 50 MB")

    if a.commit:
        subprocess.run(["git", "add", "-A"], cwd=REPO, check=True)
        subprocess.run(["git", "commit", "-m", a.commit], cwd=REPO, check=False)


if __name__ == "__main__":
    main()

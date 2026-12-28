"""Portable backend engine wrapping run_mayfly_test.py and run_slc_test.py."""
from __future__ import annotations

import csv
import importlib.util
import statistics
import sys
import time
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT_DIR / "output"
MOA_CSV_DIR = ROOT_DIR / "data" / "moa"
SLC_CSV_PATH = ROOT_DIR / "data" / "slc" / "slc_experiment_results.csv"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Không thể nạp module Python từ {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


moa_mod = _load_module("ttnt_run_mayfly_test", OUTPUT_DIR / "run_mayfly_test.py")
slc_mod = _load_module("ttnt_run_slc_test", OUTPUT_DIR / "run_slc_test.py")


class _TracedFunc:
    """Thread-safe wrapper that records convergence checkpoints during a single run."""

    def __init__(self, func, max_fe: int, checkpoints: int = 50):
        self.func = func
        self.max_fe = max_fe
        self.step = max(1, max_fe // checkpoints)
        self.fe = 0
        self.best = float("inf")
        self.history: list[tuple[int, float]] = []

    def __call__(self, x):
        val = self.func(x)
        self.fe += 1
        if val < self.best:
            self.best = val
        if self.fe == 1 or self.fe % self.step == 0 or self.fe == self.max_fe:
            self.history.append((self.fe, self.best))
        return val


def _aggregate_histories(histories: list[list[tuple[int, float]]]) -> list[list[float]]:
    if not histories:
        return []
    n_pts = min(len(h) for h in histories)
    result = []
    for idx in range(n_pts):
        fe_val = histories[0][idx][0]
        med_val = statistics.median(h[idx][1] for h in histories)
        result.append([fe_val, med_val])
    return result


def run_benchmark_suite(
    suite: str,
    problems: list[str],
    algorithms: list[str],
    dim: int,
    runs: int,
    budget: int,
    seed: int,
) -> dict[str, Any]:
    dim = max(2, min(50, int(dim)))
    runs = max(1, min(30, int(runs)))
    budget = max(200, min(50000, int(budget)))
    seed = max(0, min(999999, int(seed)))

    if suite == "moa":
        prob_map = {k: (v[0], v[1], v[2], None) for k, v in moa_mod.BENCHMARKS.items()}
        algo_map = moa_mod.ALGORITHMS
    elif suite == "slc":
        prob_map = slc_mod.PROBLEMS
        algo_map = slc_mod.ALGORITHMS
    else:
        raise ValueError(f"Suite không hợp lệ: {suite}")

    selected_probs = [p for p in problems if p in prob_map]
    selected_algos = [a for a in algorithms if a in algo_map]
    if not selected_probs or not selected_algos:
        raise ValueError("Cần chọn ít nhất 1 bài toán và 1 thuật toán hợp lệ.")

    summary: list[dict[str, Any]] = []
    convergence: dict[str, dict[str, list[list[float]]]] = {}
    t_total_start = time.perf_counter()

    for pname in selected_probs:
        func, lb, ub, fixed_dim = prob_map[pname]
        d = fixed_dim if fixed_dim is not None else dim
        convergence[pname] = {}
        for aname in selected_algos:
            runner = algo_map[aname]
            t0 = time.perf_counter()
            vals: list[float] = []
            histories: list[list[tuple[int, float]]] = []
            for r in range(runs):
                traced = _TracedFunc(func, budget, checkpoints=50)
                best_val, _ = runner(traced, lb, ub, d, seed + r, budget)
                vals.append(best_val)
                histories.append(traced.history)
            dt = time.perf_counter() - t0
            summary.append(
                {
                    "problem": pname,
                    "algorithm": aname,
                    "dim": d,
                    "runs": runs,
                    "budget": budget,
                    "best": min(vals),
                    "median": statistics.median(vals),
                    "mean": statistics.mean(vals),
                    "std": statistics.stdev(vals) if len(vals) > 1 else 0.0,
                    "worst": max(vals),
                    "runtime_s": round(dt, 4),
                    "raw_values": vals,
                }
            )
            convergence[pname][aname] = _aggregate_histories(histories)

    return {
        "suite": suite,
        "params": {
            "dim": dim,
            "runs": runs,
            "budget": budget,
            "seed": seed,
            "problems": selected_probs,
            "algorithms": selected_algos,
        },
        "total_runtime_s": round(time.perf_counter() - t_total_start, 4),
        "summary": summary,
        "convergence": convergence,
    }


def load_moa_reference_data() -> dict[str, Any]:
    summary_rows: list[dict[str, Any]] = []
    pairwise_rows: list[dict[str, Any]] = []
    summary_path = MOA_CSV_DIR / "mayfly_results_summary.csv"
    pairwise_path = MOA_CSV_DIR / "mayfly_pairwise_tests.csv"
    if summary_path.exists():
        with summary_path.open("r", encoding="utf-8") as f:
            summary_rows = list(csv.DictReader(f))
    if pairwise_path.exists():
        with pairwise_path.open("r", encoding="utf-8") as f:
            pairwise_rows = list(csv.DictReader(f))
    return {
        "summary": summary_rows,
        "pairwise": pairwise_rows,
        "source_summary": "data/moa/mayfly_results_summary.csv",
        "source_pairwise": "data/moa/mayfly_pairwise_tests.csv",
    }


def load_slc_reference_data() -> dict[str, Any]:
    raw_rows: list[dict[str, Any]] = []
    summary_rows: list[dict[str, Any]] = []
    if SLC_CSV_PATH.exists():
        with SLC_CSV_PATH.open("r", encoding="utf-8") as f:
            raw_rows = list(csv.DictReader(f))
        grouped: dict[tuple[str, str], list[float]] = {}
        for r in raw_rows:
            key = (r["problem"], r["algorithm"])
            grouped.setdefault(key, []).append(float(r["best"]))
        for (prob, alg), vals in grouped.items():
            summary_rows.append(
                {
                    "problem": prob,
                    "algorithm": alg,
                    "runs": len(vals),
                    "best": min(vals),
                    "median": statistics.median(vals),
                    "mean": statistics.mean(vals),
                    "std": statistics.stdev(vals) if len(vals) > 1 else 0.0,
                    "worst": max(vals),
                }
            )
    return {
        "summary": summary_rows,
        "raw": raw_rows,
        "source": "data/slc/slc_experiment_results.csv",
    }


def get_source_code(suite: str) -> str:
    if suite == "moa":
        path = OUTPUT_DIR / "run_mayfly_test.py"
    elif suite == "slc":
        path = OUTPUT_DIR / "run_slc_test.py"
    else:
        raise ValueError(f"Suite không hợp lệ: {suite}")
    return path.read_text(encoding="utf-8")

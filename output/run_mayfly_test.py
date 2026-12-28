#!/usr/bin/env python3
"""Standalone pure-Python test runner for Mayfly Optimization Algorithm (MOA/MA).

Compares MOA against PSO and DE/rand/1/bin under an identical function-evaluation
(FE) budget using only the Python standard library (zero external dependencies).

Examples:
  python run_mayfly_test.py
  python run_mayfly_test.py --runs 30 --budget 9960 --dim 10 --csv mayfly_test_summary.csv
  python run_mayfly_test.py --functions Sphere Rastrigin --runs 10 --budget 5000
"""
from __future__ import annotations

import argparse
import csv
import math
import random
import statistics
import time


# ---------------------------------------------------------------------------
# Benchmark functions
# ---------------------------------------------------------------------------
def sphere(x: list[float]) -> float:
    return sum(v * v for v in x)


def rosenbrock(x: list[float]) -> float:
    return sum(
        100.0 * (x[i + 1] - x[i] * x[i]) ** 2 + (1.0 - x[i]) ** 2
        for i in range(len(x) - 1)
    )


def rastrigin(x: list[float]) -> float:
    d = len(x)
    return 10.0 * d + sum(v * v - 10.0 * math.cos(2.0 * math.pi * v) for v in x)


def ackley(x: list[float]) -> float:
    d = len(x)
    s1 = sum(v * v for v in x) / d
    s2 = sum(math.cos(2.0 * math.pi * v) for v in x) / d
    return -20.0 * math.exp(-0.2 * math.sqrt(s1)) - math.exp(s2) + 20.0 + math.e


def griewank(x: list[float]) -> float:
    s = sum(v * v for v in x) / 4000.0
    p = 1.0
    for idx, v in enumerate(x, start=1):
        p *= math.cos(v / math.sqrt(idx))
    return s - p + 1.0


BENCHMARKS = {
    "Sphere": (sphere, -5.12, 5.12),
    "Rosenbrock": (rosenbrock, -5.0, 10.0),
    "Rastrigin": (rastrigin, -5.12, 5.12),
    "Ackley": (ackley, -32.768, 32.768),
    "Griewank": (griewank, -600.0, 600.0),
}


def clamp(val: float, lo: float, hi: float) -> float:
    return lo if val < lo else (hi if val > hi else val)


class BudgetExhausted(Exception):
    pass


class Evaluator:
    def __init__(self, func, max_fe: int):
        self.func = func
        self.max_fe = max_fe
        self.fe = 0
        self.best_val = float("inf")
        self.best_x: list[float] | None = None

    def __call__(self, x: list[float]) -> float:
        if self.fe >= self.max_fe:
            raise BudgetExhausted
        val = self.func(x)
        self.fe += 1
        if val < self.best_val:
            self.best_val = val
            self.best_x = x[:]
        return val


# ---------------------------------------------------------------------------
# Algorithms
# ---------------------------------------------------------------------------
def run_moa(func, lb: float, ub: float, dim: int, seed: int, budget: int, popsize: int = 20) -> tuple[float, int]:
    rng = random.Random(seed)
    ev = Evaluator(func, budget)
    n_m = n_f = popsize
    span = ub - lb
    vmax = 0.1 * span
    a1, a2, a3, beta = 1.0, 1.5, 1.5, 2.0
    gmax = gmin = 0.8
    dance, flight = 5.0, 1.0
    dance_damp, flight_damp = 0.8, 0.99
    gamma = 0.4
    n_pairs = min(10, n_m, n_f)
    n_mut_m = max(1, round(0.05 * n_m))
    n_mut_f = max(1, round(0.05 * n_f))

    try:
        male = [[rng.uniform(lb, ub) for _ in range(dim)] for _ in range(n_m)]
        female = [[rng.uniform(lb, ub) for _ in range(dim)] for _ in range(n_f)]
        vm = [[0.0] * dim for _ in range(n_m)]
        vf = [[0.0] * dim for _ in range(n_f)]
        fm = [ev(x) for x in male]
        ff = [ev(y) for y in female]
        pbest = [x[:] for x in male]
        fpbest = fm[:]

        while True:
            g = gmax - ((gmax - gmin) / max(1, budget)) * ev.fe

            # Sort males and females ascending by fitness
            im = sorted(range(n_m), key=lambda i: fm[i])
            jf = sorted(range(n_f), key=lambda i: ff[i])
            male = [male[i] for i in im]
            vm = [vm[i] for i in im]
            fm = [fm[i] for i in im]
            pbest = [pbest[i] for i in im]
            fpbest = [fpbest[i] for i in im]
            female = [female[i] for i in jf]
            vf = [vf[i] for i in jf]
            ff = [ff[i] for i in jf]

            # Update females
            for i in range(n_f):
                if ff[i] > fm[i]:
                    for j in range(dim):
                        diff = male[i][j] - female[i][j]
                        vf[i][j] = clamp(
                            g * vf[i][j] + a3 * math.exp(-beta * diff * diff) * diff,
                            -vmax, vmax,
                        )
                else:
                    for j in range(dim):
                        vf[i][j] = clamp(g * vf[i][j] + flight * rng.uniform(-1.0, 1.0), -vmax, vmax)
                female[i] = [clamp(female[i][j] + vf[i][j], lb, ub) for j in range(dim)]
                ff[i] = ev(female[i])

            # Update males
            gbest = ev.best_x[:]
            fgbest = ev.best_val
            for i in range(n_m):
                if fm[i] > fgbest:
                    for j in range(dim):
                        dp = pbest[i][j] - male[i][j]
                        dg = gbest[j] - male[i][j]
                        vm[i][j] = clamp(
                            g * vm[i][j]
                            + a1 * math.exp(-beta * dp * dp) * dp
                            + a2 * math.exp(-beta * dg * dg) * dg,
                            -vmax, vmax,
                        )
                else:
                    for j in range(dim):
                        vm[i][j] = clamp(g * vm[i][j] + dance * rng.uniform(-1.0, 1.0), -vmax, vmax)
                male[i] = [clamp(male[i][j] + vm[i][j], lb, ub) for j in range(dim)]
                fm[i] = ev(male[i])
                if fm[i] < fpbest[i]:
                    pbest[i] = male[i][:]
                    fpbest[i] = fm[i]

            # Re-rank and crossover
            im = sorted(range(n_m), key=lambda i: fm[i])
            jf = sorted(range(n_f), key=lambda i: ff[i])
            male = [male[i] for i in im]
            vm = [vm[i] for i in im]
            fm = [fm[i] for i in im]
            pbest = [pbest[i] for i in im]
            fpbest = [fpbest[i] for i in im]
            female = [female[i] for i in jf]
            vf = [vf[i] for i in jf]
            ff = [ff[i] for i in jf]

            child_m, child_f, fc_m, fc_f = [], [], [], []
            for k in range(n_pairs):
                c1, c2 = [], []
                for j in range(dim):
                    a = rng.uniform(-gamma, 1.0 + gamma)
                    c1.append(clamp(a * male[k][j] + (1.0 - a) * female[k][j], lb, ub))
                    c2.append(clamp(a * female[k][j] + (1.0 - a) * male[k][j], lb, ub))
                child_m.append(c1)
                fc_m.append(ev(c1))
                child_f.append(c2)
                fc_f.append(ev(c2))

            # Mutation on selected offspring (aligns with report Section 2.2.4 & pseudocode)
            mut_m, mut_fm, mut_mp, mut_mfp = [], [], [], []
            for _ in range(n_mut_m):
                idx = rng.randrange(len(child_m))
                cand = [clamp(child_m[idx][j] + 0.1 * span * rng.uniform(-1.0, 1.0), lb, ub) for j in range(dim)]
                val = ev(cand)
                mut_m.append(cand)
                mut_fm.append(val)
                mut_mp.append(cand[:])
                mut_mfp.append(val)

            mut_f, mut_ff = [], []
            for _ in range(n_mut_f):
                idx = rng.randrange(len(child_f))
                cand = [clamp(child_f[idx][j] + 0.1 * span * rng.uniform(-1.0, 1.0), lb, ub) for j in range(dim)]
                mut_f.append(cand)
                mut_ff.append(ev(cand))

            # Elitist survival selection
            pool_m = list(zip(
                fm + fc_m + mut_fm,
                male + child_m + mut_m,
                vm + [[0.0] * dim] * (n_pairs + n_mut_m),
                pbest + [c[:] for c in child_m] + mut_mp,
                fpbest + fc_m + mut_mfp,
            ))
            pool_m.sort(key=lambda t: t[0])
            pool_m = pool_m[:n_m]
            fm = [t[0] for t in pool_m]
            male = [t[1] for t in pool_m]
            vm = [t[2] for t in pool_m]
            pbest = [t[3] for t in pool_m]
            fpbest = [t[4] for t in pool_m]

            pool_f = list(zip(
                ff + fc_f + mut_ff,
                female + child_f + mut_f,
                vf + [[0.0] * dim] * (n_pairs + n_mut_f),
            ))
            pool_f.sort(key=lambda t: t[0])
            pool_f = pool_f[:n_f]
            ff = [t[0] for t in pool_f]
            female = [t[1] for t in pool_f]
            vf = [t[2] for t in pool_f]

            dance *= dance_damp
            flight *= flight_damp
    except BudgetExhausted:
        pass
    return ev.best_val, ev.fe


def run_pso(func, lb: float, ub: float, dim: int, seed: int, budget: int, popsize: int = 40) -> tuple[float, int]:
    rng = random.Random(seed)
    ev = Evaluator(func, budget)
    span = ub - lb
    vmax = 0.2 * span
    max_gens = max(1, (budget - popsize) // popsize)
    try:
        x = [[rng.uniform(lb, ub) for _ in range(dim)] for _ in range(popsize)]
        v = [[0.0] * dim for _ in range(popsize)]
        fx = [ev(p) for p in x]
        pbest = [p[:] for p in x]
        fpbest = fx[:]
        t = 0
        while True:
            w = 0.9 - 0.5 * min(t, max_gens - 1) / max(1, max_gens - 1)
            gb = ev.best_x[:]
            for i in range(popsize):
                for j in range(dim):
                    v[i][j] = clamp(
                        w * v[i][j]
                        + 2.0 * rng.random() * (pbest[i][j] - x[i][j])
                        + 2.0 * rng.random() * (gb[j] - x[i][j]),
                        -vmax, vmax,
                    )
                    x[i][j] = clamp(x[i][j] + v[i][j], lb, ub)
                val = ev(x[i])
                if val < fpbest[i]:
                    pbest[i] = x[i][:]
                    fpbest[i] = val
            t += 1
    except BudgetExhausted:
        pass
    return ev.best_val, ev.fe


def run_de(func, lb: float, ub: float, dim: int, seed: int, budget: int, popsize: int = 40, F: float = 0.5, CR: float = 0.9) -> tuple[float, int]:
    rng = random.Random(seed)
    ev = Evaluator(func, budget)
    try:
        pop = [[rng.uniform(lb, ub) for _ in range(dim)] for _ in range(popsize)]
        fit = [ev(p) for p in pop]
        while True:
            for i in range(popsize):
                cand_idx = [idx for idx in range(popsize) if idx != i]
                r1, r2, r3 = rng.sample(cand_idx, 3)
                j_rand = rng.randrange(dim)
                trial = [
                    clamp(pop[r1][j] + F * (pop[r2][j] - pop[r3][j]), lb, ub)
                    if (rng.random() < CR or j == j_rand)
                    else pop[i][j]
                    for j in range(dim)
                ]
                f_trial = ev(trial)
                if f_trial <= fit[i]:
                    pop[i] = trial
                    fit[i] = f_trial
    except BudgetExhausted:
        pass
    return ev.best_val, ev.fe


ALGORITHMS = {
    "MOA": run_moa,
    "PSO": run_pso,
    "DE": run_de,
}


def main():
    parser = argparse.ArgumentParser(description="Chạy thử và đánh giá thuật toán Mayfly (MOA) so với PSO và DE.")
    parser.add_argument("--runs", type=int, default=5, help="Số lần chạy độc lập (mặc định: 5; báo cáo dùng 30)")
    parser.add_argument("--budget", type=int, default=5000, help="Ngân sách FE mỗi lần chạy (mặc định: 5000; báo cáo dùng 9960)")
    parser.add_argument("--dim", type=int, default=10, help="Số chiều bài toán (mặc định: 10)")
    parser.add_argument("--seed", type=int, default=0, help="Hạt giống khởi đầu (mặc định: 0)")
    parser.add_argument("--functions", nargs="+", default=list(BENCHMARKS.keys()), choices=list(BENCHMARKS.keys()), help="Danh sách hàm benchmark")
    parser.add_argument("--csv", type=str, default="", help="Đường dẫn tệp CSV xuất bảng tổng hợp (tùy chọn)")
    args = parser.parse_args()

    print(f"=== MAYFLY OPTIMIZATION TEST | dim={args.dim} | runs={args.runs} | FE_budget={args.budget} ===")
    header = f"{'Function':<12} {'Algo':<6} {'Best':>11} {'Median':>11} {'Mean':>11} {'Std':>11} {'Worst':>11} {'Time(s)':>8}"
    print(header)
    print("-" * len(header))

    summary_rows = []
    for fname in args.functions:
        func, lb, ub = BENCHMARKS[fname]
        for aname, runner in ALGORITHMS.items():
            t0 = time.perf_counter()
            vals = []
            for r in range(args.runs):
                best_val, _ = runner(func, lb, ub, args.dim, args.seed + r, args.budget)
                vals.append(best_val)
            dt = time.perf_counter() - t0
            b = min(vals)
            med = statistics.median(vals)
            mn = statistics.mean(vals)
            sd = statistics.stdev(vals) if len(vals) > 1 else 0.0
            w = max(vals)
            print(f"{fname:<12} {aname:<6} {b:11.3e} {med:11.3e} {mn:11.3e} {sd:11.3e} {w:11.3e} {dt:8.2f}")
            summary_rows.append({
                "Function": fname,
                "Algorithm": aname,
                "Runs": args.runs,
                "Dim": args.dim,
                "FE_Budget": args.budget,
                "Best": b,
                "Median": med,
                "Mean": mn,
                "Std": sd,
                "Worst": w,
                "Runtime_s": round(dt, 4),
            })

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
            writer.writeheader()
            writer.writerows(summary_rows)
        print(f"Đã xuất kết quả CSV ra: {args.csv}")


if __name__ == "__main__":
    main()

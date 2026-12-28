#!/usr/bin/env python3
"""Standalone pure-Python test runner for Soccer League Competition Algorithm (SLC).

Compares SLC and SLC-B (without Mutation/Substitution) against PSO and DE/rand/1/bin
under an identical function-evaluation (FE) budget using only the Python standard library.
Note: Uses 6 unshifted benchmark problems for quick live demos; the full DOCX report
also evaluates shifted functions, Schwefel 1.2, and 30D (150k FE) runs.

Examples:
  python run_slc_test.py
  python run_slc_test.py --runs 30 --budget 10000 --problems NonlinearSystem10 Sphere Rastrigin
  python run_slc_test.py --runs 10 --budget 20000 --csv slc_test_summary.csv
"""
from __future__ import annotations

import argparse
import csv
import math
import random
import statistics
import time

TINY = 1e-100


# ---------------------------------------------------------------------------
# Benchmark problems
# ---------------------------------------------------------------------------
def nonlinear_system_10(x: list[float]) -> float:
    """10-equation nonlinear system from Moosavian & Roodsari (2014), bounds [-1, 0]^10."""
    n = len(x)
    total = 0.0
    for i in range(n):
        left = x[i - 1] if i > 0 else 0.0
        right = 2.0 * x[i + 1] if i < n - 1 else 0.0
        fi = (3.0 - 5.0 * x[i]) * x[i] + 1.0 - left - right
        total += fi * fi
    return total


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


PROBLEMS = {
    "NonlinearSystem10": (nonlinear_system_10, -1.0, 0.0, 10),
    "Sphere": (sphere, -100.0, 100.0, None),
    "Rosenbrock": (rosenbrock, -30.0, 30.0, None),
    "Rastrigin": (rastrigin, -5.12, 5.12, None),
    "Ackley": (ackley, -32.0, 32.0, None),
    "Griewank": (griewank, -600.0, 600.0, None),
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
def run_slc(
    func,
    lb: float,
    ub: float,
    dim: int,
    seed: int,
    budget: int,
    n_team: int = 5,
    n_fp: int = 10,
    n_sub: int = 10,
    beta: float = 1.0,
    theta: float = 0.7,
    mut_sub: bool = True,
    n_mut: int = 3,
    relegation: bool = False,
) -> tuple[float, int]:
    rng = random.Random(seed)
    ev = Evaluator(func, budget)
    n_per = n_fp + n_sub
    n_total = n_team * n_per
    n_mut = min(n_mut, n_fp - 1) if n_fp > 1 else 0

    def rand_vec() -> list[float]:
        return [rng.uniform(lb, ub) for _ in range(dim)]

    def arrange(players: list[list[float]], costs: list[float]):
        order = sorted(range(len(players)), key=lambda i: costs[i])
        teams = []
        t_costs = []
        for t in range(n_team):
            sl = order[t * n_per : (t + 1) * n_per]
            teams.append([players[idx][:] for idx in sl])
            t_costs.append([costs[idx] for idx in sl])
        return teams, t_costs

    def team_power(c_list: list[float]) -> float:
        return sum(1.0 / (c + TINY) for c in c_list) / len(c_list)

    try:
        players = [rand_vec() for _ in range(n_total)]
        costs = [ev(p) for p in players]
        teams, t_costs = arrange(players, costs)

        while True:
            for i in range(n_team - 1):
                for k in range(i + 1, n_team):
                    tp_i = team_power(t_costs[i])
                    tp_k = team_power(t_costs[k])
                    pv_i = tp_i / (tp_i + tp_k)
                    w_idx, l_idx = (i, k) if rng.random() < pv_i else (k, i)

                    ssp_x = ev.best_x[:]
                    sp_idx = min(range(n_per), key=lambda idx: t_costs[w_idx][idx])
                    sp_x = teams[w_idx][sp_idx][:]

                    # Imitation on Fixed Players of Winner
                    for j in range(n_fp):
                        fp_j = teams[w_idx][j]
                        xa = [
                            clamp(
                                fp_j[d]
                                + rng.uniform(theta, beta)
                                * (rng.uniform(0.0, 2.0) * (ssp_x[d] - fp_j[d]) + rng.uniform(0.0, 2.0) * (sp_x[d] - fp_j[d])),
                                lb, ub,
                            )
                            for d in range(dim)
                        ]
                        ca = ev(xa)
                        if ca < t_costs[w_idx][j]:
                            teams[w_idx][j], t_costs[w_idx][j] = xa, ca
                        else:
                            xb = [
                                clamp(
                                    fp_j[d]
                                    + rng.uniform(0.0, theta)
                                    * (rng.uniform(0.0, 2.0) * (ssp_x[d] - fp_j[d]) + rng.uniform(0.0, 2.0) * (sp_x[d] - fp_j[d])),
                                    lb, ub,
                                )
                                for d in range(dim)
                            ]
                            cb = ev(xb)
                            if cb < t_costs[w_idx][j]:
                                teams[w_idx][j], t_costs[w_idx][j] = xb, cb

                    # Provocation on weakest Substitute of Winner
                    g_center = [
                        sum(teams[w_idx][j][d] for j in range(n_fp)) / n_fp
                        for d in range(dim)
                    ]
                    jw = max(range(n_fp, n_per), key=lambda idx: t_costs[w_idx][idx])
                    s_vec = teams[w_idx][jw]
                    c1 = rng.uniform(0.9, 1.0)
                    xr = [clamp(g_center[d] + c1 * (g_center[d] - s_vec[d]), lb, ub) for d in range(dim)]
                    cr = ev(xr)
                    if cr < t_costs[w_idx][jw]:
                        teams[w_idx][jw], t_costs[w_idx][jw] = xr, cr
                    else:
                        c2 = rng.uniform(0.4, 0.6)
                        xs = [clamp(g_center[d] + c2 * (s_vec[d] - g_center[d]), lb, ub) for d in range(dim)]
                        cs = ev(xs)
                        if cs < t_costs[w_idx][jw]:
                            teams[w_idx][jw], t_costs[w_idx][jw] = xs, cs
                        else:
                            xn = rand_vec()
                            teams[w_idx][jw], t_costs[w_idx][jw] = xn, ev(xn)

                    if mut_sub:
                        # Mutation on Fixed Players of Loser (excluding Star Player)
                        star_l = min(range(n_fp), key=lambda idx: t_costs[l_idx][idx])
                        cand = [r for r in range(n_fp) if r != star_l]
                        if n_mut > 0 and cand:
                            for r_idx in rng.sample(cand, min(n_mut, len(cand))):
                                xm = teams[l_idx][r_idx][:]
                                col = rng.randrange(dim)
                                xm[col] = rng.uniform(lb, ub)
                                cm = ev(xm)
                                teams[l_idx][r_idx], t_costs[l_idx][r_idx] = xm, cm

                        # Substitution on Substitutes of Loser
                        if n_sub >= 2:
                            for _ in range(n_sub):
                                a, b = rng.sample(range(n_fp, n_per), 2)
                                s1, s2 = teams[l_idx][a], teams[l_idx][b]
                                n1, n2 = [], []
                                for d in range(dim):
                                    e1, e2 = rng.random(), rng.random()
                                    n1.append(clamp(s1[d] + e1 * (s2[d] - s1[d]), lb, ub))
                                    n2.append(clamp(s2[d] + e2 * (s1[d] - s2[d]), lb, ub))
                                cn1 = ev(n1)
                                if cn1 < t_costs[l_idx][a]:
                                    teams[l_idx][a], t_costs[l_idx][a] = n1, cn1
                                cn2 = ev(n2)
                                if cn2 < t_costs[l_idx][b]:
                                    teams[l_idx][b], t_costs[l_idx][b] = n2, cn2

            # End of season: optional relegation & re-arrange
            if relegation:
                worst_t = min(range(n_team), key=lambda t: team_power(t_costs[t]))
                for idx in range(n_per):
                    vec = rand_vec()
                    teams[worst_t][idx], t_costs[worst_t][idx] = vec, ev(vec)

            flat_p = [p for team in teams for p in team]
            flat_c = [c for tc in t_costs for c in tc]
            teams, t_costs = arrange(flat_p, flat_c)
    except BudgetExhausted:
        pass
    return ev.best_val, ev.fe


def run_slc_b(func, lb: float, ub: float, dim: int, seed: int, budget: int) -> tuple[float, int]:
    return run_slc(func, lb, ub, dim, seed, budget, mut_sub=False)


def run_pso(func, lb: float, ub: float, dim: int, seed: int, budget: int, popsize: int = 40) -> tuple[float, int]:
    rng = random.Random(seed)
    ev = Evaluator(func, budget)
    span = ub - lb
    vmax = 0.5 * span
    w, c1, c2 = 0.7298, 1.49618, 1.49618
    try:
        x = [[rng.uniform(lb, ub) for _ in range(dim)] for _ in range(popsize)]
        v = [[(rng.random() - 0.5) * span * 0.2 for _ in range(dim)] for _ in range(popsize)]
        fx = [ev(p) for p in x]
        pbest = [p[:] for p in x]
        fpbest = fx[:]
        while True:
            gb = ev.best_x[:]
            for i in range(popsize):
                for j in range(dim):
                    v[i][j] = clamp(
                        w * v[i][j]
                        + c1 * rng.random() * (pbest[i][j] - x[i][j])
                        + c2 * rng.random() * (gb[j] - x[i][j]),
                        -vmax, vmax,
                    )
                    nx = x[i][j] + v[i][j]
                    if nx < lb or nx > ub:
                        v[i][j] = 0.0
                        nx = clamp(nx, lb, ub)
                    x[i][j] = nx
                val = ev(x[i])
                if val < fpbest[i]:
                    pbest[i] = x[i][:]
                    fpbest[i] = val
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
    "SLC": run_slc,
    "SLC-B": run_slc_b,
    "PSO": run_pso,
    "DE": run_de,
}


def main():
    parser = argparse.ArgumentParser(description="Chạy thử và đánh giá thuật toán SLC và SLC-B so với PSO và DE.")
    parser.add_argument("--runs", type=int, default=5, help="Số lần chạy độc lập (mặc định: 5; báo cáo dùng 30)")
    parser.add_argument("--budget", type=int, default=5000, help="Ngân sách FE mỗi lần chạy (mặc định: 5000)")
    parser.add_argument("--dim", type=int, default=10, help="Số chiều cho các hàm chuẩn (mặc định: 10)")
    parser.add_argument("--seed", type=int, default=1000, help="Hạt giống khởi đầu (mặc định: 1000)")
    parser.add_argument("--problems", nargs="+", default=list(PROBLEMS.keys()), choices=list(PROBLEMS.keys()), help="Danh sách bài toán thử nghiệm")
    parser.add_argument("--csv", type=str, default="", help="Đường dẫn tệp CSV xuất bảng tổng hợp (tùy chọn)")
    args = parser.parse_args()

    print(f"=== SOCCER LEAGUE COMPETITION (SLC) TEST | dim={args.dim} | runs={args.runs} | FE_budget={args.budget} ===")
    header = f"{'Problem':<18} {'Algo':<6} {'Best':>11} {'Median':>11} {'Mean':>11} {'Std':>11} {'Worst':>11} {'Time(s)':>8}"
    print(header)
    print("-" * len(header))

    summary_rows = []
    for pname in args.problems:
        func, lb, ub, fixed_dim = PROBLEMS[pname]
        d = fixed_dim if fixed_dim is not None else args.dim
        for aname, runner in ALGORITHMS.items():
            t0 = time.perf_counter()
            vals = []
            for r in range(args.runs):
                best_val, _ = runner(func, lb, ub, d, args.seed + r, args.budget)
                vals.append(best_val)
            dt = time.perf_counter() - t0
            b = min(vals)
            med = statistics.median(vals)
            mn = statistics.mean(vals)
            sd = statistics.stdev(vals) if len(vals) > 1 else 0.0
            w = max(vals)
            print(f"{pname:<18} {aname:<6} {b:11.3e} {med:11.3e} {mn:11.3e} {sd:11.3e} {w:11.3e} {dt:8.2f}")
            summary_rows.append({
                "Problem": pname,
                "Algorithm": aname,
                "Runs": args.runs,
                "Dim": d,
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

// Offline Canvas chart utilities (log convergence + median comparison bar chart)
const ALGO_COLORS = {
  MOA: "#0f766e",
  SLC: "#047857",
  "SLC-B": "#0284c7",
  PSO: "#d97706",
  DE: "#7c3aed",
};

function fmtSci(v) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
  const n = Number(v);
  if (n === 0) return "0";
  if (Math.abs(n) >= 1e-3 && Math.abs(n) < 1e4) return n.toPrecision(4);
  return n.toExponential(2);
}

function drawConvergenceChart(canvas, convByAlgo) {
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const width = canvas.clientWidth || 560;
  const height = 290;
  canvas.width = width * dpr;
  canvas.height = height * dpr;
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, width, height);

  const algos = Object.keys(convByAlgo || {});
  if (!algos.length) return;

  const pad = { l: 64, r: 20, t: 24, b: 40 };
  const cw = width - pad.l - pad.r;
  const ch = height - pad.t - pad.b;

  let maxFe = 1;
  let minLog = Infinity;
  let maxLog = -Infinity;
  const eps = 1e-18;

  for (const a of algos) {
    for (const [fe, val] of convByAlgo[a]) {
      if (fe > maxFe) maxFe = fe;
      const lv = Math.log10(Math.max(val, eps));
      if (lv < minLog) minLog = lv;
      if (lv > maxLog) maxLog = lv;
    }
  }
  if (!Number.isFinite(minLog) || minLog === maxLog) {
    minLog -= 1;
    maxLog += 1;
  } else {
    minLog = Math.floor(minLog);
    maxLog = Math.ceil(maxLog);
  }

  // Grid & axes
  ctx.strokeStyle = "#e2e8f0";
  ctx.lineWidth = 1;
  ctx.font = "11px Segoe UI, sans-serif";
  ctx.fillStyle = "#475569";

  const yTicks = 5;
  for (let i = 0; i <= yTicks; i++) {
    const t = i / yTicks;
    const lv = maxLog - t * (maxLog - minLog);
    const y = pad.t + t * ch;
    ctx.beginPath();
    ctx.moveTo(pad.l, y);
    ctx.lineTo(width - pad.r, y);
    ctx.stroke();
    ctx.textAlign = "right";
    ctx.fillText("1e" + Math.round(lv), pad.l - 6, y + 4);
  }

  const xTicks = 5;
  for (let i = 0; i <= xTicks; i++) {
    const t = i / xTicks;
    const x = pad.l + t * cw;
    ctx.beginPath();
    ctx.moveTo(x, pad.t);
    ctx.lineTo(x, height - pad.b);
    ctx.stroke();
    ctx.textAlign = "center";
    ctx.fillText(Math.round(t * maxFe).toString(), x, height - pad.b + 16);
  }

  ctx.strokeStyle = "#64748b";
  ctx.beginPath();
  ctx.moveTo(pad.l, pad.t);
  ctx.lineTo(pad.l, height - pad.b);
  ctx.lineTo(width - pad.r, height - pad.b);
  ctx.stroke();

  ctx.textAlign = "center";
  ctx.fillText("Số lần đánh giá hàm (FE)", pad.l + cw / 2, height - 6);

  // Plot lines
  algos.forEach((a, idx) => {
    const pts = convByAlgo[a];
    if (!pts || !pts.length) return;
    ctx.strokeStyle = ALGO_COLORS[a] || `hsl(${idx * 70}, 70%, 40%)`;
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    pts.forEach(([fe, val], i) => {
      const x = pad.l + (fe / maxFe) * cw;
      const lv = Math.log10(Math.max(val, eps));
      const y = pad.t + ((maxLog - lv) / (maxLog - minLog)) * ch;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
  });

  // Legend
  let lx = pad.l;
  ctx.textAlign = "left";
  ctx.font = "bold 11px Segoe UI, sans-serif";
  algos.forEach((a, idx) => {
    const col = ALGO_COLORS[a] || `hsl(${idx * 70}, 70%, 40%)`;
    ctx.fillStyle = col;
    ctx.fillRect(lx, 6, 14, 4);
    ctx.fillStyle = "#0f172a";
    ctx.fillText(a, lx + 18, 12);
    lx += 68;
  });
}

function drawMedianBarChart(canvas, rowsForProblem) {
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const width = canvas.clientWidth || 560;
  const height = 290;
  canvas.width = width * dpr;
  canvas.height = height * dpr;
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, width, height);

  if (!rowsForProblem || !rowsForProblem.length) return;

  const pad = { l: 64, r: 20, t: 24, b: 44 };
  const cw = width - pad.l - pad.r;
  const ch = height - pad.t - pad.b;
  const eps = 1e-18;

  const vals = rowsForProblem.map(r => Math.log10(Math.max(Number(r.median), eps)));
  const minLog = Math.floor(Math.min(...vals, -1)) - 1;
  const maxLog = Math.ceil(Math.max(...vals, 1)) + 1;

  ctx.strokeStyle = "#e2e8f0";
  ctx.font = "11px Segoe UI, sans-serif";
  ctx.fillStyle = "#475569";

  for (let i = 0; i <= 5; i++) {
    const t = i / 5;
    const lv = maxLog - t * (maxLog - minLog);
    const y = pad.t + t * ch;
    ctx.beginPath();
    ctx.moveTo(pad.l, y);
    ctx.lineTo(width - pad.r, y);
    ctx.stroke();
    ctx.textAlign = "right";
    ctx.fillText("1e" + Math.round(lv), pad.l - 6, y + 4);
  }

  const slotW = cw / rowsForProblem.length;
  const barW = Math.min(64, slotW * 0.56);

  rowsForProblem.forEach((r, idx) => {
    const lv = vals[idx];
    const ratio = (lv - minLog) / (maxLog - minLog);
    const bh = Math.max(4, ratio * ch);
    const bx = pad.l + idx * slotW + (slotW - barW) / 2;
    const by = pad.t + ch - bh;
    ctx.fillStyle = ALGO_COLORS[r.algorithm] || "#1d4ed8";
    ctx.fillRect(bx, by, barW, bh);

    ctx.fillStyle = "#0f172a";
    ctx.textAlign = "center";
    ctx.font = "bold 11px Segoe UI, sans-serif";
    ctx.fillText(fmtSci(r.median), bx + barW / 2, Math.max(14, by - 5));
    ctx.font = "bold 12px Segoe UI, sans-serif";
    ctx.fillText(r.algorithm, bx + barW / 2, height - pad.b + 18);
  });

  ctx.strokeStyle = "#64748b";
  ctx.beginPath();
  ctx.moveTo(pad.l, pad.t);
  ctx.lineTo(pad.l, height - pad.b);
  ctx.lineTo(width - pad.r, height - pad.b);
  ctx.stroke();
}

function exportRowsToCsv(filename, rows) {
  if (!rows || !rows.length) return;
  const cols = ["problem", "algorithm", "dim", "runs", "budget", "best", "median", "mean", "std", "worst", "runtime_s"];
  const lines = [cols.join(",")];
  for (const r of rows) {
    lines.push(cols.map(c => r[c] ?? "").join(","));
  }
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

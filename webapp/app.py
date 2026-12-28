"""Flask localhost server for MOA & SLC optimization demos (executed in Python)."""
from __future__ import annotations

import platform
import sys
import threading
import webbrowser
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory

from engine import (
    OUTPUT_DIR,
    get_source_code,
    load_moa_reference_data,
    load_slc_reference_data,
    moa_mod,
    run_benchmark_suite,
    slc_mod,
)

app = Flask(__name__)


def _system_info() -> dict[str, str]:
    return {
        "python": sys.version.split()[0],
        "os": f"{platform.system()} {platform.release()}",
        "arch": platform.machine(),
    }


@app.route("/")
def index():
    return render_template("index.html", sys_info=_system_info())


@app.route("/moa")
def moa_page():
    return render_template(
        "moa.html",
        problems=list(moa_mod.BENCHMARKS.keys()),
        algorithms=list(moa_mod.ALGORITHMS.keys()),
        sys_info=_system_info(),
    )


@app.route("/slc")
def slc_page():
    return render_template(
        "slc.html",
        problems=list(slc_mod.PROBLEMS.keys()),
        algorithms=list(slc_mod.ALGORITHMS.keys()),
        sys_info=_system_info(),
    )


@app.route("/api/health")
def api_health():
    return jsonify({"status": "ok", "runtime": "python-flask", "sys": _system_info()})


@app.route("/api/moa/run", methods=["POST"])
def api_moa_run():
    data = request.get_json(silent=True) or {}
    try:
        result = run_benchmark_suite(
            suite="moa",
            problems=data.get("problems", list(moa_mod.BENCHMARKS.keys())),
            algorithms=data.get("algorithms", list(moa_mod.ALGORITHMS.keys())),
            dim=data.get("dim", 10),
            runs=data.get("runs", 5),
            budget=data.get("budget", 5000),
            seed=data.get("seed", 0),
        )
        return jsonify(result)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/slc/run", methods=["POST"])
def api_slc_run():
    data = request.get_json(silent=True) or {}
    try:
        result = run_benchmark_suite(
            suite="slc",
            problems=data.get("problems", list(slc_mod.PROBLEMS.keys())),
            algorithms=data.get("algorithms", list(slc_mod.ALGORITHMS.keys())),
            dim=data.get("dim", 10),
            runs=data.get("runs", 5),
            budget=data.get("budget", 5000),
            seed=data.get("seed", 1000),
        )
        return jsonify(result)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/moa/csv")
def api_moa_csv():
    return jsonify(load_moa_reference_data())


@app.route("/api/slc/csv")
def api_slc_csv():
    return jsonify(load_slc_reference_data())


@app.route("/api/source/<suite>")
def api_source(suite: str):
    try:
        code = get_source_code(suite)
        return jsonify({"suite": suite, "code": code})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


@app.route("/files/<path:filename>")
def download_output_file(filename: str):
    """Serve report PDF/DOCX/PPTX files from output/ safely."""
    allowed = {
        "TTNT_75DCTT26_Nhóm 2_Bao_cao_Mayfly_Optimization_Algorithm_FINAL.pdf",
        "TTNT_75DCTT26_Nhóm 2_Bao_cao_Soccer_League_Competition_Algorithm_FINAL.pdf",
        "TTNT_75DCTT26_Nhóm 2_Bao_cao_Mayfly_Optimization_Algorithm_FINAL.docx",
        "TTNT_75DCTT26_Nhóm 2_Bao_cao_Soccer_League_Competition_Algorithm_FINAL.docx",
        "TTNT_75DCTT26_Nhom2_Nhap_mon_Mayfly_Optimization_Algorithm_MOA.pptx",
        "TTNT_75DCTT26_Nhom2_Nhap_mon_Soccer_League_Competition_SLC.pptx",
        "run_mayfly_test.py",
        "run_slc_test.py",
    }
    if filename not in allowed or not (OUTPUT_DIR / filename).exists():
        return jsonify({"error": "Không tìm thấy tệp hoặc không được phép truy cập."}), 404
    return send_from_directory(str(OUTPUT_DIR), filename, as_attachment=False)


def main():
    host = "127.0.0.1"
    port = 5000
    url = f"http://{host}:{port}"
    print("=" * 60)
    print("  TTNT - DEMO THỰC NGHIỆM THUẬT TOÁN TỐI ƯU HÓA (MOA & SLC)")
    print(f"  Python backend running at: {url}")
    print("  Nhấn Ctrl+C để dừng server.")
    print("=" * 60)

    def _open_browser():
        try:
            webbrowser.open(url)
        except Exception:
            pass

    if "--no-browser" not in sys.argv:
        threading.Timer(1.0, _open_browser).start()

    app.run(host=host, port=port, debug=False, threaded=True)


if __name__ == "__main__":
    main()

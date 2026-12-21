"""Task 2 - Data Processing and Visualization.

Step 1  Start a small local REST API that serves the students' test-score dataset as JSON
        (stands in for the "given" API; pass a real URL as argv[1] to use another endpoint).
Step 2  Fetch the JSON over HTTP with requests.
Step 3  Validate and compute: per-student average, class average, highest/lowest.
Step 4  Plot a bar chart (one bar per student, dashed line = class average) -> scores_chart.png
"""
from __future__ import annotations

import json
import statistics
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import requests

OUT = Path(__file__).with_name("scores_chart.png")

DATASET = [
    {"name": "Aarav",  "scores": {"Math": 88, "Science": 92, "English": 79}},
    {"name": "Diya",   "scores": {"Math": 95, "Science": 89, "English": 91}},
    {"name": "Kabir",  "scores": {"Math": 67, "Science": 74, "English": 70}},
    {"name": "Meera",  "scores": {"Math": 78, "Science": 85, "English": 88}},
    {"name": "Rohan",  "scores": {"Math": 54, "Science": 61, "English": 66}},
    {"name": "Sara",   "scores": {"Math": 91, "Science": 94, "English": 86}},
    {"name": "Vikram", "scores": {"Math": 72, "Science": 68, "English": 81}},
    {"name": "Zoya",   "scores": {"Math": 83, "Science": 77, "English": 93}},
]


# ---------- Step 1: mock API ----------
class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.rstrip("/") != "/api/students":
            self.send_error(404)
            return
        body = json.dumps(DATASET).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):                    # keep console output clean
        pass


def start_mock_api() -> tuple[HTTPServer, str]:
    server = HTTPServer(("127.0.0.1", 0), _Handler)   # port 0 = any free port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/api/students"


# ---------- Step 2: fetch ----------
def fetch_students(url: str) -> list[dict]:
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    return resp.json()


# ---------- Step 3: process ----------
def compute(students: list[dict]) -> dict:
    per_student = {}
    for s in students:
        marks = [v for v in s.get("scores", {}).values() if isinstance(v, (int, float)) and 0 <= v <= 100]
        if marks:                                  # ignore students with no valid marks
            per_student[s["name"]] = round(statistics.mean(marks), 2)
    class_avg = round(statistics.mean(per_student.values()), 2)
    subjects = sorted({sub for s in students for sub in s["scores"]})
    subject_avg = {sub: round(statistics.mean(s["scores"][sub] for s in students if sub in s["scores"]), 2)
                   for sub in subjects}
    best = max(per_student, key=per_student.get)
    worst = min(per_student, key=per_student.get)
    return {"per_student": per_student, "class_avg": class_avg, "subject_avg": subject_avg,
            "best": best, "worst": worst}


# ---------- Step 4: visualise ----------
def plot(stats: dict, out: Path = OUT) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = list(stats["per_student"])
    values = list(stats["per_student"].values())
    avg = stats["class_avg"]
    colors = ["#2a78d6" if v >= avg else "#c9d8ee" for v in values]

    fig, ax = plt.subplots(figsize=(9, 4.8))
    bars = ax.bar(names, values, color=colors)
    ax.axhline(avg, ls="--", color="#333", lw=1.2, label=f"Class average = {avg}")
    ax.bar_label(bars, fmt="%.1f", padding=3, fontsize=9)
    ax.set_ylim(0, 105)
    ax.set_ylabel("Average score (%)")
    ax.set_title("Average test score per student")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="lower right", frameon=False)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    print(f"Chart saved to {out}")


def main() -> None:
    server = None
    url = sys.argv[1] if len(sys.argv) > 1 else None
    if url is None:
        server, url = start_mock_api()
    try:
        students = fetch_students(url)
    finally:
        if server:
            server.shutdown()

    stats = compute(students)
    print(f"Fetched {len(students)} students from {url}\n")
    for name, avg in stats["per_student"].items():
        print(f"  {name:<8} {avg:6.2f}")
    print(f"\nClass average : {stats['class_avg']}")
    print(f"Subject avg   : {stats['subject_avg']}")
    print(f"Top / bottom  : {stats['best']} / {stats['worst']}")
    try:
        plot(stats)
    except ImportError:
        print("matplotlib is not installed - run `pip install matplotlib` to draw the chart.")


if __name__ == "__main__":
    main()

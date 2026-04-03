"""
dashboard.py — Generates a self-contained HTML dashboard from test run results.
Reads pytest-json-report output + bug report JSONs.
No AI dependency — pure Python + inline HTML/CSS/JS.

Usage:
    python cli.py report
    # or directly:
    from core.dashboard import DashboardGenerator
    DashboardGenerator().build()
"""

import glob
import json
import os
from datetime import datetime

REPORTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "reports"))
HTML_DIR    = os.path.join(REPORTS_DIR, "html")
BUGS_DIR    = os.path.join(REPORTS_DIR, "bugs")


class DashboardGenerator:
    """Aggregates all run data and emits a single self-contained dashboard.html."""

    def build(self, output_path: str = None) -> str:
        """
        Build the dashboard and write to output_path.
        Returns the path of the generated file.
        """
        output_path = output_path or os.path.join(HTML_DIR, "dashboard.html")
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        runs    = self._load_runs()
        bugs    = self._load_bugs()
        summary = self._compute_summary(runs, bugs)

        html = self._render(summary, runs, bugs)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)

        return output_path

    # ── Data loaders ──────────────────────────────────────────────────────────

    def _load_runs(self) -> list[dict]:
        """Load all pytest JSON report files."""
        runs = []
        for path in sorted(glob.glob(os.path.join(HTML_DIR, "*.json"))):
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                data["_filename"] = os.path.basename(path)
                runs.append(data)
            except (json.JSONDecodeError, OSError):
                pass
        return runs

    def _load_bugs(self) -> list[dict]:
        """Load all bug report JSON files."""
        bugs = []
        for path in sorted(glob.glob(os.path.join(BUGS_DIR, "bug_*.json"))):
            try:
                with open(path, encoding="utf-8") as f:
                    bugs.append(json.load(f))
            except (json.JSONDecodeError, OSError):
                pass
        return bugs

    # ── Aggregation ───────────────────────────────────────────────────────────

    def _compute_summary(self, runs: list[dict], bugs: list[dict]) -> dict:
        total_tests = passed = failed = errors = 0
        features_seen: set = set()

        for run in runs:
            summary = run.get("summary", {})
            total_tests += summary.get("total", 0)
            passed      += summary.get("passed", 0)
            failed      += summary.get("failed", 0)
            errors      += summary.get("error", 0)

            for test in run.get("tests", []):
                node = test.get("nodeid", "")
                # Extract feature from test node id (e.g. "tests/api/test_runner.py::login::API_001")
                parts = node.split("::")
                if len(parts) >= 2:
                    features_seen.add(parts[-2].split("_")[0].lower())

        severity_counts = {"P0": 0, "P1": 0, "P2": 0, "P3": 0}
        feature_bugs: dict = {}
        for bug in bugs:
            sev = bug.get("severity", "P3")
            severity_counts[sev] = severity_counts.get(sev, 0) + 1
            feat = bug.get("feature", "Unknown")
            feature_bugs[feat] = feature_bugs.get(feat, 0) + 1

        pass_rate = round(passed / max(total_tests, 1) * 100, 1)

        return {
            "generated_at":     datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_tests":      total_tests,
            "passed":           passed,
            "failed":           failed,
            "errors":           errors,
            "pass_rate":        pass_rate,
            "total_bugs":       len(bugs),
            "severity_counts":  severity_counts,
            "features_seen":    sorted(features_seen),
            "feature_bugs":     feature_bugs,
            "total_runs":       len(runs),
        }

    # ── HTML rendering ────────────────────────────────────────────────────────

    def _render(self, summary: dict, runs: list[dict], bugs: list[dict]) -> str:
        sev = summary["severity_counts"]
        feature_bugs_rows = "".join(
            f"<tr><td>{feat}</td><td>{count}</td></tr>"
            for feat, count in sorted(summary["feature_bugs"].items(), key=lambda x: -x[1])
        ) or "<tr><td colspan='2'>No bugs filed yet</td></tr>"

        recent_bugs_rows = "".join(
            f"""<tr>
                <td><span class="badge sev-{b.get('severity','P3')}">{b.get('severity','P3')}</span></td>
                <td>{self._esc(b.get('feature',''))}</td>
                <td>{self._esc(b.get('title',''))}</td>
                <td>{b.get('created_at','')[:10]}</td>
            </tr>"""
            for b in sorted(bugs, key=lambda x: x.get("created_at",""), reverse=True)[:20]
        ) or "<tr><td colspan='4'>No bugs filed yet</td></tr>"

        run_rows = "".join(
            f"""<tr>
                <td>{r.get('_filename','')}</td>
                <td>{r.get('summary',{}).get('total',0)}</td>
                <td class="pass">{r.get('summary',{}).get('passed',0)}</td>
                <td class="fail">{r.get('summary',{}).get('failed',0)}</td>
                <td>{r.get('created',{}).get('iso','')[:19]}</td>
            </tr>"""
            for r in reversed(runs[-10:])
        ) or "<tr><td colspan='5'>No runs yet</td></tr>"

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>QA Dashboard — AI Automation Framework</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
          background: #0f1117; color: #e2e8f0; min-height: 100vh; }}
  h1   {{ font-size: 1.5rem; font-weight: 700; }}
  h2   {{ font-size: 1.1rem; font-weight: 600; margin-bottom: 1rem; color: #94a3b8; text-transform: uppercase; letter-spacing: .05em; }}
  header {{ background: #1e293b; padding: 1.25rem 2rem; border-bottom: 1px solid #334155;
            display: flex; justify-content: space-between; align-items: center; }}
  header span {{ color: #64748b; font-size: .85rem; }}
  .grid-4 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 1rem; }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1.5rem; }}
  main {{ padding: 2rem; max-width: 1400px; margin: 0 auto; }}
  section {{ background: #1e293b; border: 1px solid #334155; border-radius: .75rem;
              padding: 1.5rem; margin-bottom: 1.5rem; }}
  .stat-card {{ background: #0f172a; border: 1px solid #334155; border-radius: .75rem;
                padding: 1.25rem; text-align: center; }}
  .stat-card .num  {{ font-size: 2.5rem; font-weight: 700; line-height: 1; }}
  .stat-card .label{{ font-size: .8rem; color: #64748b; margin-top: .4rem; text-transform: uppercase; }}
  .pass {{ color: #22c55e; }} .fail {{ color: #ef4444; }} .warn {{ color: #f59e0b; }}
  .rate {{ color: #3b82f6; }}
  table {{ width: 100%; border-collapse: collapse; font-size: .875rem; }}
  th {{ text-align: left; padding: .6rem .8rem; color: #64748b; border-bottom: 1px solid #334155;
        font-weight: 600; font-size: .75rem; text-transform: uppercase; }}
  td {{ padding: .6rem .8rem; border-bottom: 1px solid #1e293b; }}
  tr:last-child td {{ border-bottom: none; }}
  .badge {{ display: inline-block; padding: .15rem .5rem; border-radius: 9999px;
             font-size: .7rem; font-weight: 700; }}
  .sev-P0 {{ background: #7f1d1d; color: #fca5a5; }}
  .sev-P1 {{ background: #78350f; color: #fcd34d; }}
  .sev-P2 {{ background: #1e3a5f; color: #93c5fd; }}
  .sev-P3 {{ background: #1e293b; color: #94a3b8; }}
  canvas  {{ max-height: 220px; }}
</style>
</head>
<body>
<header>
  <h1>QA Automation Dashboard</h1>
  <span>Generated: {summary['generated_at']}</span>
</header>
<main>

  <!-- KPIs -->
  <div class="grid-4" style="margin-bottom:1.5rem">
    <div class="stat-card">
      <div class="num rate">{summary['pass_rate']}%</div>
      <div class="label">Pass Rate</div>
    </div>
    <div class="stat-card">
      <div class="num">{summary['total_tests']}</div>
      <div class="label">Total Tests</div>
    </div>
    <div class="stat-card">
      <div class="num pass">{summary['passed']}</div>
      <div class="label">Passed</div>
    </div>
    <div class="stat-card">
      <div class="num fail">{summary['failed'] + summary['errors']}</div>
      <div class="label">Failed / Errors</div>
    </div>
    <div class="stat-card">
      <div class="num warn">{summary['total_bugs']}</div>
      <div class="label">Bugs Filed</div>
    </div>
    <div class="stat-card">
      <div class="num fail">{sev['P0'] + sev['P1']}</div>
      <div class="label">Critical (P0+P1)</div>
    </div>
    <div class="stat-card">
      <div class="num">{len(summary['features_seen'])}</div>
      <div class="label">Features Covered</div>
    </div>
    <div class="stat-card">
      <div class="num">{summary['total_runs']}</div>
      <div class="label">Total Runs</div>
    </div>
  </div>

  <!-- Charts row -->
  <div class="grid-2">
    <section>
      <h2>Bug Severity</h2>
      <canvas id="sevChart"></canvas>
    </section>
    <section>
      <h2>Bugs by Feature</h2>
      <table>
        <thead><tr><th>Feature</th><th>Bugs</th></tr></thead>
        <tbody>{feature_bugs_rows}</tbody>
      </table>
    </section>
  </div>

  <!-- Recent bugs -->
  <section>
    <h2>Recent Bugs (last 20)</h2>
    <table>
      <thead><tr><th>Severity</th><th>Feature</th><th>Title</th><th>Date</th></tr></thead>
      <tbody>{recent_bugs_rows}</tbody>
    </table>
  </section>

  <!-- Recent runs -->
  <section>
    <h2>Recent Test Runs (last 10)</h2>
    <table>
      <thead><tr><th>Report File</th><th>Total</th><th>Passed</th><th>Failed</th><th>Timestamp</th></tr></thead>
      <tbody>{run_rows}</tbody>
    </table>
  </section>

</main>
<script>
new Chart(document.getElementById('sevChart'), {{
  type: 'doughnut',
  data: {{
    labels: ['P0 Critical', 'P1 High', 'P2 Medium', 'P3 Low'],
    datasets: [{{
      data: [{sev['P0']}, {sev['P1']}, {sev['P2']}, {sev['P3']}],
      backgroundColor: ['#ef4444','#f59e0b','#3b82f6','#475569'],
      borderWidth: 0,
    }}]
  }},
  options: {{
    plugins: {{ legend: {{ labels: {{ color: '#e2e8f0' }} }} }},
    cutout: '65%',
  }}
}});
</script>
</body>
</html>"""

    @staticmethod
    def _esc(s: str) -> str:
        """HTML-escape a string."""
        return str(s).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;")

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .scorecard_store import list_scorecard_results


def serve_scorecard_dashboard(
    *,
    state_dir: Path,
    host: str,
    port: int,
) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/":
                self._send_html(_dashboard_html())
                return
            if parsed.path == "/api/results":
                query = parse_qs(parsed.query)
                agent_slug = _first_query_value(query, "agent")
                scorecard_slug = _first_query_value(query, "scorecard")
                results = list_scorecard_results(
                    state_dir,
                    agent_slug=agent_slug,
                    scorecard_slug=scorecard_slug,
                    limit=100,
                )
                self._send_json({"results": results})
                return
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

        def log_message(self, format: str, *args: object) -> None:
            return

        def _send_html(self, body: str) -> None:
            payload = body.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def _send_json(self, body: dict[str, object]) -> None:
            payload = json.dumps(body).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Scorecard dashboard: http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Scorecard dashboard stopped.")
    finally:
        server.server_close()


def _first_query_value(query: dict[str, list[str]], key: str) -> str | None:
    values = query.get(key)
    if not values:
        return None
    value = values[0].strip()
    return value or None


def _dashboard_html() -> str:
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Agent Scorecards</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js"></script>
  <style>
    :root {
      --ink: #15201d;
      --paper: #f4efe4;
      --paper-soft: rgba(255,255,255,.68);
      --line: rgba(21,32,29,.16);
      --green: #168b54;
      --yellow: #c47b13;
      --red: #bc3f35;
      --accent: #0b7285;
      --shadow: 0 26px 70px rgba(38, 32, 19, .18);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      color: var(--ink);
      font-family: Georgia, "Iowan Old Style", "Palatino Linotype", serif;
      background:
        radial-gradient(circle at 10% 5%, rgba(11,114,133,.24), transparent 28rem),
        radial-gradient(circle at 86% 14%, rgba(196,123,19,.23), transparent 30rem),
        linear-gradient(135deg, #efe3ca 0%, #f8f4ea 48%, #e4efe9 100%);
      min-height: 100vh;
    }
    .grain {
      position: fixed;
      inset: 0;
      pointer-events: none;
      opacity: .3;
      background-image: linear-gradient(90deg, rgba(0,0,0,.035) 1px, transparent 1px),
        linear-gradient(rgba(0,0,0,.03) 1px, transparent 1px);
      background-size: 18px 18px;
      mask-image: linear-gradient(to bottom, black, transparent 88%);
    }
    main {
      width: min(1180px, calc(100vw - 32px));
      margin: 0 auto;
      padding: 42px 0;
      position: relative;
    }
    header {
      display: grid;
      grid-template-columns: 1.15fr .85fr;
      gap: 24px;
      align-items: end;
      margin-bottom: 24px;
    }
    h1 {
      margin: 0;
      font-size: clamp(44px, 8vw, 110px);
      line-height: .82;
      letter-spacing: -0.075em;
      max-width: 760px;
    }
    .lede {
      margin: 0 0 8px;
      font: 15px/1.55 "Courier New", ui-monospace, monospace;
      text-transform: uppercase;
      letter-spacing: .08em;
    }
    .panel {
      background: var(--paper-soft);
      border: 1px solid var(--line);
      border-radius: 28px;
      box-shadow: var(--shadow);
      backdrop-filter: blur(18px);
    }
    .stats {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 14px;
      margin-bottom: 18px;
    }
    .stat {
      padding: 18px;
      min-height: 112px;
    }
    .stat span {
      display: block;
      font: 12px/1 "Courier New", ui-monospace, monospace;
      color: rgba(21,32,29,.62);
      text-transform: uppercase;
      letter-spacing: .12em;
    }
    .stat strong {
      display: block;
      margin-top: 18px;
      font-size: 38px;
      line-height: 1;
      letter-spacing: -.05em;
    }
    .chart-wrap {
      padding: 22px;
      min-height: 430px;
    }
    .chart-head {
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: center;
      margin-bottom: 16px;
    }
    h2 {
      margin: 0;
      font-size: 24px;
      letter-spacing: -.03em;
    }
    .status-pill {
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 8px 12px;
      font: 12px/1 "Courier New", ui-monospace, monospace;
      text-transform: uppercase;
      letter-spacing: .08em;
      background: rgba(255,255,255,.42);
    }
    table {
      width: 100%;
      border-collapse: collapse;
      margin-top: 18px;
      overflow: hidden;
    }
    th, td {
      text-align: left;
      padding: 12px 14px;
      border-bottom: 1px solid var(--line);
      font-size: 14px;
    }
    th {
      font: 12px/1 "Courier New", ui-monospace, monospace;
      text-transform: uppercase;
      letter-spacing: .1em;
      color: rgba(21,32,29,.62);
    }
    .dot {
      display: inline-block;
      width: 10px;
      height: 10px;
      border-radius: 50%;
      margin-right: 8px;
      vertical-align: -1px;
    }
    .green { background: var(--green); }
    .yellow { background: var(--yellow); }
    .red { background: var(--red); }
    @media (max-width: 760px) {
      header, .stats { grid-template-columns: 1fr; }
      main { padding-top: 24px; }
      .chart-head { align-items: flex-start; flex-direction: column; }
    }
  </style>
</head>
<body>
  <div class="grain"></div>
  <main>
    <header>
      <h1>Agent scorecards</h1>
      <p class="lede">Last 100 scored replies. Static checks run every turn. Sampled checks are folded in when available.</p>
    </header>
    <section class="stats">
      <article class="panel stat"><span>Average score</span><strong id="avg">-</strong></article>
      <article class="panel stat"><span>Green</span><strong id="green">-</strong></article>
      <article class="panel stat"><span>Yellow</span><strong id="yellow">-</strong></article>
      <article class="panel stat"><span>Red</span><strong id="red">-</strong></article>
    </section>
    <section class="panel chart-wrap">
      <div class="chart-head">
        <h2>Reply quality over time</h2>
        <span class="status-pill" id="count">loading...</span>
      </div>
      <canvas id="scoreChart" height="120"></canvas>
      <table>
        <thead>
          <tr><th>Time</th><th>Agent</th><th>Scorecard</th><th>Score</th><th>Status</th></tr>
        </thead>
        <tbody id="rows"></tbody>
      </table>
    </section>
  </main>
  <script>
    const colors = { green: "#168b54", yellow: "#c47b13", red: "#bc3f35" };
    async function loadResults() {
      const response = await fetch("/api/results");
      const payload = await response.json();
      const results = payload.results || [];
      renderStats(results);
      renderChart(results);
      renderRows(results.slice(-12).reverse());
    }
    function renderStats(results) {
      const avg = results.length
        ? results.reduce((sum, row) => sum + Number(row.score || 0), 0) / results.length
        : 0;
      document.getElementById("avg").textContent = results.length ? avg.toFixed(2) : "-";
      for (const status of ["green", "yellow", "red"]) {
        document.getElementById(status).textContent = results.filter(row => row.status === status).length;
      }
      document.getElementById("count").textContent = `${results.length} results`;
    }
    function renderChart(results) {
      const labels = results.map(row => new Date(Number(row.timestamp || 0)).toLocaleTimeString());
      const data = results.map(row => Number(row.score || 0));
      const pointColors = results.map(row => colors[row.status] || "#0b7285");
      new Chart(document.getElementById("scoreChart"), {
        type: "line",
        data: {
          labels,
          datasets: [{
            label: "Global score",
            data,
            tension: .32,
            fill: true,
            borderColor: "#0b7285",
            backgroundColor: "rgba(11,114,133,.13)",
            pointBackgroundColor: pointColors,
            pointBorderColor: "#f4efe4",
            pointRadius: 5,
            pointHoverRadius: 7
          }]
        },
        options: {
          responsive: true,
          plugins: { legend: { display: false } },
          scales: {
            y: { min: 0, max: 1, grid: { color: "rgba(21,32,29,.1)" } },
            x: { grid: { display: false } }
          }
        }
      });
    }
    function renderRows(rows) {
      document.getElementById("rows").innerHTML = rows.map(row => `
        <tr>
          <td>${new Date(Number(row.timestamp || 0)).toLocaleString()}</td>
          <td>${escapeHtml(row.agent_slug || "")}</td>
          <td>${escapeHtml(row.scorecard_slug || "")}</td>
          <td>${Number(row.score || 0).toFixed(2)}</td>
          <td><span class="dot ${row.status}"></span>${escapeHtml(row.status || "")}</td>
        </tr>
      `).join("");
    }
    function escapeHtml(value) {
      return String(value).replace(/[&<>"']/g, char => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
      }[char]));
    }
    loadResults();
  </script>
</body>
</html>"""

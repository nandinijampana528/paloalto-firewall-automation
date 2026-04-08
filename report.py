"""
report.py
Generates HTML output report for all operations.
"""

import os
from datetime import datetime
from jinja2 import Template

OUTPUT_DIR = "output"

STATUS_COLORS = {
    "SUCCESS":           "#c6f6d5",
    "OK":                "#c6f6d5",
    "SKIPPED":           "#bee3f8",
    "INSTALLED":         "#fefcbf",
    "NOTHING_TO_COMMIT": "#bee3f8",
    "FAIL":              "#fed7d7",
    "UNREACHABLE":       "#fed7d7",
    "TIMEOUT":           "#fbd38d",
    "PARTIAL":           "#fbd38d",
    "N/A":               "#e2e8f0",
}

STATUS_TEXT_COLORS = {
    "SUCCESS":           "#276749",
    "OK":                "#276749",
    "SKIPPED":           "#2c5282",
    "INSTALLED":         "#975a16",
    "NOTHING_TO_COMMIT": "#2c5282",
    "FAIL":              "#9b2c2c",
    "UNREACHABLE":       "#9b2c2c",
    "TIMEOUT":           "#7b341e",
    "PARTIAL":           "#7b341e",
    "N/A":               "#718096",
}

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Palo Alto Firewall Automation Report</title>
  <style>
    * { margin:0; padding:0; box-sizing:border-box; }
    body { font-family:'Segoe UI',sans-serif; background:#f0f4f8; color:#2d3748; padding:30px; }
    h1  { font-size:22px; color:#1a365d; margin-bottom:4px; }
    h2  { font-size:16px; color:#2b6cb0; margin:28px 0 10px; border-bottom:2px solid #bee3f8; padding-bottom:6px; }
    .meta { font-size:13px; color:#718096; margin-bottom:28px; }
    .summary { display:flex; gap:14px; margin-bottom:28px; flex-wrap:wrap; }
    .card { background:white; border-radius:10px; padding:16px 22px; box-shadow:0 2px 8px rgba(0,0,0,.07);
            flex:1; min-width:130px; text-align:center; }
    .card .num { font-size:30px; font-weight:700; }
    .card .lbl { font-size:11px; color:#718096; margin-top:3px; }
    .green { color:#38a169; } .red { color:#e53e3e; }
    .blue  { color:#3182ce; } .yellow { color:#d69e2e; }
    table { width:100%; border-collapse:collapse; background:white;
            border-radius:10px; overflow:hidden; box-shadow:0 2px 12px rgba(0,0,0,.08); margin-bottom:28px; }
    th { background:#2b6cb0; color:white; padding:11px 14px; text-align:left; font-size:12px; }
    td { padding:10px 14px; font-size:12px; border-bottom:1px solid #e2e8f0; }
    tr:last-child td { border-bottom:none; }
    tr:hover td { background:#f7fafc; }
    .badge { display:inline-block; padding:2px 9px; border-radius:20px; font-size:11px; font-weight:600; }
    .section-box { background:white; border-radius:10px; padding:20px 24px;
                   box-shadow:0 2px 8px rgba(0,0,0,.07); margin-bottom:20px; }
    .kv { display:flex; gap:6px; margin-bottom:6px; font-size:13px; }
    .kv span:first-child { color:#718096; min-width:200px; }
    footer { font-size:11px; color:#a0aec0; margin-top:30px; text-align:center; }
  </style>
</head>
<body>
  <h1>Palo Alto Firewall Automation Report</h1>
  <div class="meta">
    Operation: <strong>{{ operation }}</strong> &nbsp;|&nbsp;
    Generated: {{ generated_at }} &nbsp;|&nbsp;
    Total devices: {{ total }}
  </div>

  <!-- Summary cards -->
  <div class="summary">
    <div class="card"><div class="num blue">{{ total }}</div><div class="lbl">Total</div></div>
    <div class="card"><div class="num green">{{ success }}</div><div class="lbl">Success</div></div>
    <div class="card"><div class="num red">{{ failed }}</div><div class="lbl">Failed</div></div>
    <div class="card"><div class="num yellow">{{ skipped }}</div><div class="lbl">Skipped / N/A</div></div>
  </div>

  {% if operation == "Status Check" %}
  <h2>Device Status</h2>
  <table>
    <thead>
      <tr>
        <th>Label</th><th>IP</th><th>Hostname</th><th>Model</th>
        <th>PAN-OS Version</th><th>HA State</th>
        <th>Panorama</th><th>Sync</th><th>Uptime</th><th>Result</th>
      </tr>
    </thead>
    <tbody>
    {% for r in results %}
      <tr>
        <td><strong>{{ r.label }}</strong></td>
        <td>{{ r.ip }}</td>
        <td>{{ r.hostname }}</td>
        <td>{{ r.model }}</td>
        <td><code>{{ r.sw_version }}</code></td>
        <td>{{ r.ha_state }}</td>
        <td>
          <span class="badge" style="background:{{ '#c6f6d5' if r.panorama_connected else '#fed7d7' }};
            color:{{ '#276749' if r.panorama_connected else '#9b2c2c' }}">
            {{ 'Connected' if r.panorama_connected else 'Disconnected' }}
          </span>
        </td>
        <td>{{ r.panorama_sync }}</td>
        <td>{{ r.uptime }}</td>
        <td>
          <span class="badge" style="background:{{ colors[r.status] }};color:{{ text_colors[r.status] }}">
            {{ r.status }}
          </span>
        </td>
      </tr>
    {% endfor %}
    </tbody>
  </table>

  {% elif operation == "Software Upgrade" %}
  <h2>Upgrade Results</h2>
  <table>
    <thead>
      <tr>
        <th>Label</th><th>IP</th><th>Before</th><th>Target</th>
        <th>After</th><th>Status</th><th>Message</th>
      </tr>
    </thead>
    <tbody>
    {% for r in results %}
      <tr>
        <td><strong>{{ r.label }}</strong></td>
        <td>{{ r.ip }}</td>
        <td><code>{{ r.before_version }}</code></td>
        <td><code>{{ r.target_version }}</code></td>
        <td><code>{{ r.after_version }}</code></td>
        <td>
          <span class="badge" style="background:{{ colors[r.status] }};color:{{ text_colors[r.status] }}">
            {{ r.status }}
          </span>
        </td>
        <td>{{ r.message }}</td>
      </tr>
    {% endfor %}
    </tbody>
  </table>

  {% elif operation == "Commit & Push" %}
  <h2>Commit & Push Results</h2>
  <div class="section-box">
    <div class="kv"><span>Panorama Host:</span><strong>{{ results.panorama_host }}</strong></div>
    <div class="kv"><span>Panorama Commit:</span>
      <span class="badge" style="background:{{ colors[results.commit_status] }};color:{{ text_colors[results.commit_status] }}">
        {{ results.commit_status }}
      </span>
    </div>
    <div class="kv"><span>Push to Devices:</span>
      <span class="badge" style="background:{{ colors[results.push_status] }};color:{{ text_colors[results.push_status] }}">
        {{ results.push_status }}
      </span>
    </div>
    <div class="kv"><span>Overall Result:</span>
      <span class="badge" style="background:{{ colors[results.overall] }};color:{{ text_colors[results.overall] }}">
        {{ results.overall }}
      </span>
    </div>
  </div>

  {% if results.device_results %}
  <h2>Per-Device Push Results</h2>
  <table>
    <thead><tr><th>Serial</th><th>Hostname</th><th>Status</th><th>Details</th></tr></thead>
    <tbody>
    {% for d in results.device_results %}
      <tr>
        <td>{{ d.serial }}</td>
        <td>{{ d.hostname }}</td>
        <td>
          <span class="badge" style="background:{{ colors.get(d.status,'#e2e8f0') }};color:{{ text_colors.get(d.status,'#718096') }}">
            {{ d.status }}
          </span>
        </td>
        <td>{{ d.details }}</td>
      </tr>
    {% endfor %}
    </tbody>
  </table>
  {% endif %}
  {% endif %}

  <footer>Generated by Palo Alto Firewall Automation Tool &nbsp;|&nbsp; {{ generated_at }}</footer>
</body>
</html>
"""


def generate_report(operation, results, filename=None):
    """Generate HTML report and save to output folder."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if filename is None:
        safe_op = operation.lower().replace(" ", "_")
        filename = f"{OUTPUT_DIR}/report_{safe_op}_{timestamp}.html"

    # Count stats
    if operation == "Status Check":
        total   = len(results)
        success = sum(1 for r in results if r.get("status") == "OK")
        failed  = sum(1 for r in results if r.get("status") in ["FAIL", "UNREACHABLE"])
        skipped = total - success - failed
    elif operation == "Software Upgrade":
        total   = len(results)
        success = sum(1 for r in results if r.get("status") == "SUCCESS")
        failed  = sum(1 for r in results if r.get("status") in ["FAIL", "UNREACHABLE"])
        skipped = sum(1 for r in results if r.get("status") == "SKIPPED")
    else:  # Commit & Push
        total   = 1
        success = 1 if results.get("overall") == "SUCCESS" else 0
        failed  = 1 - success
        skipped = 0

    template = Template(HTML_TEMPLATE)
    html = template.render(
        operation=operation,
        results=results,
        total=total,
        success=success,
        failed=failed,
        skipped=skipped,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        colors=STATUS_COLORS,
        text_colors=STATUS_TEXT_COLORS,
    )

    with open(filename, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"\n Report saved: {filename}")
    return filename

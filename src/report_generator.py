"""
Module 4: Report Generator
Produces a rich, human-readable HTML report listing all segments with
their match scores, highlighting flagged segments for reviewer attention.
"""

import json
from datetime import datetime
from typing import List, Dict


class ReportGenerator:
    """Generates a standalone HTML report from mismatch detection results."""

    LANG_LABELS = {
        "hi": "Hindi (हिन्दी)",
        "kn": "Kannada (ಕನ್ನಡ)",
        "en": "English",
        "auto": "Auto-detect",
    }

    def generate(
        self,
        results: List[Dict],
        output_path: str,
        video_name: str,
        threshold: float,
        language: str = "hi",
    ):
        total     = len(results)
        flagged   = sum(1 for r in results if r["status"] == "REVIEW")
        ok_count  = total - flagged
        flag_pct  = round(100 * flagged / total, 1) if total else 0

        avg_score = round(sum(r["score"] for r in results) / total, 3) if total else 0

        generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lang_label   = self.LANG_LABELS.get(language, language)

        rows_html = self._build_rows(results)
        chart_data = self._build_chart_data(results)

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>Mismatch Report — {video_name}</title>
  <style>
    /* ── Reset & Base ── */
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    :root {{
      --bg:       #0f1117;
      --surface:  #1a1d27;
      --surface2: #22263a;
      --border:   #2e3250;
      --text:     #e2e4ef;
      --muted:    #7b82a6;
      --accent:   #6c72ff;
      --ok:       #22c55e;
      --ok-bg:    #0f2a1a;
      --warn:     #f59e0b;
      --warn-bg:  #2a1f0a;
      --danger:   #ef4444;
      --danger-bg:#2a0f0f;
      --font-body: 'IBM Plex Sans', 'Segoe UI', sans-serif;
      --font-mono: 'IBM Plex Mono', 'Fira Mono', monospace;
      --font-indic: 'Noto Sans Devanagari', 'Noto Sans Kannada', sans-serif;
    }}
    html {{ scroll-behavior: smooth; }}
    body {{
      font-family: var(--font-body);
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      padding: 0 0 4rem;
    }}

    /* ── Google Fonts ── */
    @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@300;400;600;700&family=Noto+Sans+Devanagari&family=Noto+Sans+Kannada&display=swap');

    /* ── Header ── */
    .header {{
      background: linear-gradient(135deg, #1a1d27 0%, #0f1117 60%);
      border-bottom: 1px solid var(--border);
      padding: 2.5rem 3rem 2rem;
      position: sticky; top: 0; z-index: 100;
      backdrop-filter: blur(8px);
    }}
    .header-inner {{ max-width: 1200px; margin: 0 auto; }}
    .org-tag {{
      font-size: 0.72rem; font-weight: 600; letter-spacing: 0.12em;
      text-transform: uppercase; color: var(--accent);
      background: rgba(108,114,255,0.12); border: 1px solid rgba(108,114,255,0.3);
      padding: 0.2rem 0.7rem; border-radius: 4px; display: inline-block;
      margin-bottom: 0.7rem;
    }}
    h1 {{ font-size: 1.8rem; font-weight: 700; color: #fff; line-height: 1.2; }}
    h1 span {{ color: var(--accent); }}
    .meta {{ font-size: 0.82rem; color: var(--muted); margin-top: 0.4rem; }}
    .meta b {{ color: var(--text); }}

    /* ── Main layout ── */
    .container {{ max-width: 1200px; margin: 0 auto; padding: 0 2rem; }}

    /* ── Stats bar ── */
    .stats {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 1rem; margin: 2rem 0;
    }}
    .stat-card {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 10px; padding: 1.2rem 1.4rem;
      transition: border-color 0.2s;
    }}
    .stat-card:hover {{ border-color: var(--accent); }}
    .stat-label {{ font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); }}
    .stat-value {{ font-size: 2rem; font-weight: 700; margin-top: 0.3rem; font-family: var(--font-mono); }}
    .stat-value.danger {{ color: var(--danger); }}
    .stat-value.ok    {{ color: var(--ok); }}
    .stat-value.warn  {{ color: var(--warn); }}
    .stat-value.accent{{ color: var(--accent); }}

    /* ── Toolbar ── */
    .toolbar {{
      display: flex; align-items: center; gap: 1rem; margin-bottom: 1.2rem;
      flex-wrap: wrap;
    }}
    .filter-btn {{
      background: var(--surface2); border: 1px solid var(--border);
      color: var(--text); padding: 0.45rem 1.1rem; border-radius: 6px;
      font-size: 0.82rem; cursor: pointer; transition: all 0.15s;
    }}
    .filter-btn:hover, .filter-btn.active {{
      background: var(--accent); border-color: var(--accent); color: #fff;
    }}
    .search-box {{
      flex: 1; min-width: 220px;
      background: var(--surface2); border: 1px solid var(--border);
      color: var(--text); padding: 0.45rem 1rem; border-radius: 6px;
      font-size: 0.85rem; outline: none;
    }}
    .search-box:focus {{ border-color: var(--accent); }}
    .count-label {{ font-size: 0.8rem; color: var(--muted); margin-left: auto; }}

    /* ── Table ── */
    .table-wrap {{ overflow-x: auto; border-radius: 12px; border: 1px solid var(--border); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
    thead tr {{
      background: var(--surface2);
      border-bottom: 2px solid var(--border);
    }}
    th {{
      padding: 0.85rem 1.1rem; text-align: left;
      font-size: 0.72rem; text-transform: uppercase;
      letter-spacing: 0.08em; color: var(--muted); white-space: nowrap;
    }}
    th.sortable {{ cursor: pointer; user-select: none; }}
    th.sortable:hover {{ color: var(--text); }}
    tbody tr {{
      border-bottom: 1px solid var(--border);
      transition: background 0.12s;
    }}
    tbody tr:last-child {{ border-bottom: none; }}
    tbody tr:hover {{ background: var(--surface2); }}
    td {{ padding: 0.85rem 1.1rem; vertical-align: top; }}

    .ts {{
      font-family: var(--font-mono); font-size: 0.83rem;
      color: var(--accent); white-space: nowrap;
    }}
    .text-cell {{
      font-family: var(--font-indic); line-height: 1.55;
      max-width: 280px; word-break: break-word;
    }}
    .text-cell.audio {{ color: #c4c9f0; }}
    .text-cell.ocr   {{ color: #a0c4a0; }}
    .text-empty {{ color: var(--muted); font-style: italic; font-size: 0.8rem; font-family: var(--font-body); }}

    /* ── Score bar ── */
    .score-wrap {{ min-width: 140px; }}
    .score-num {{
      font-family: var(--font-mono); font-size: 0.95rem; font-weight: 600;
      margin-bottom: 0.35rem;
    }}
    .score-bar-bg {{
      height: 5px; border-radius: 3px; background: var(--surface2); overflow: hidden;
    }}
    .score-bar-fill {{ height: 100%; border-radius: 3px; transition: width 0.3s; }}

    /* ── Status badge ── */
    .badge {{
      display: inline-flex; align-items: center; gap: 0.35rem;
      font-size: 0.73rem; font-weight: 700; letter-spacing: 0.06em;
      padding: 0.28rem 0.75rem; border-radius: 100px;
      white-space: nowrap;
    }}
    .badge.ok     {{ background: var(--ok-bg);   color: var(--ok);   border: 1px solid rgba(34,197,94,0.3); }}
    .badge.review {{ background: var(--warn-bg);  color: var(--warn); border: 1px solid rgba(245,158,11,0.3); }}
    .badge.review.low {{ background: var(--danger-bg); color: var(--danger); border: 1px solid rgba(239,68,68,0.3); }}

    /* ── Breakdown tooltip ── */
    .breakdown {{
      font-size: 0.73rem; color: var(--muted); margin-top: 0.5rem;
      font-family: var(--font-mono); line-height: 1.6;
    }}

    /* ── Mini chart ── */
    .chart-section {{ margin: 1.5rem 0 2rem; }}
    .chart-label {{ font-size: 0.8rem; color: var(--muted); margin-bottom: 0.6rem; }}
    .mini-chart {{ display: flex; align-items: flex-end; gap: 2px; height: 60px; }}
    .mini-bar {{
      flex: 1; min-width: 3px; border-radius: 2px 2px 0 0;
      cursor: pointer; transition: opacity 0.15s;
    }}
    .mini-bar:hover {{ opacity: 0.75; }}

    /* ── Footer ── */
    .footer {{
      text-align: center; margin-top: 4rem; font-size: 0.78rem; color: var(--muted);
      border-top: 1px solid var(--border); padding-top: 1.5rem;
    }}
    .footer a {{ color: var(--accent); text-decoration: none; }}

    /* ── Print ── */
    @media print {{
      body {{ background: #fff; color: #000; }}
      .header {{ position: static; background: #fff; border-bottom: 2px solid #000; }}
      .toolbar, .mini-chart {{ display: none; }}
    }}
  </style>
</head>
<body>

<header class="header">
  <div class="header-inner">
    <div class="org-tag">🌏 Planet Read · DMP 2026</div>
    <h1>Audio–Subtitle <span>Mismatch Report</span></h1>
    <p class="meta">
      <b>{video_name}</b> &nbsp;·&nbsp;
      Language: <b>{lang_label}</b> &nbsp;·&nbsp;
      Threshold: <b>{threshold}</b> &nbsp;·&nbsp;
      Generated: <b>{generated_at}</b>
    </p>
  </div>
</header>

<div class="container">

  <!-- Stats -->
  <div class="stats">
    <div class="stat-card">
      <div class="stat-label">Total Segments</div>
      <div class="stat-value accent">{total}</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Flagged for Review</div>
      <div class="stat-value {'danger' if flagged > 0 else 'ok'}">{flagged}</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Passed</div>
      <div class="stat-value ok">{ok_count}</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Flag Rate</div>
      <div class="stat-value warn">{flag_pct}%</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Avg Match Score</div>
      <div class="stat-value accent">{avg_score}</div>
    </div>
  </div>

  <!-- Score distribution mini-chart -->
  <div class="chart-section">
    <div class="chart-label">Score distribution across segments</div>
    <div class="mini-chart" id="miniChart"></div>
  </div>

  <!-- Toolbar -->
  <div class="toolbar">
    <button class="filter-btn active" onclick="filterRows('all', this)">All ({total})</button>
    <button class="filter-btn" onclick="filterRows('REVIEW', this)">⚠ Review ({flagged})</button>
    <button class="filter-btn" onclick="filterRows('OK', this)">✓ OK ({ok_count})</button>
    <input class="search-box" type="text" placeholder="Search audio or subtitle text…" oninput="searchRows(this.value)"/>
    <span class="count-label" id="countLabel">Showing {total} of {total}</span>
  </div>

  <!-- Table -->
  <div class="table-wrap">
    <table id="resultsTable">
      <thead>
        <tr>
          <th>Timestamp</th>
          <th>Audio Text (ASR)</th>
          <th>Subtitle Text (OCR)</th>
          <th>Match Score</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {rows_html}
      </tbody>
    </table>
  </div>

  <div class="footer">
    Generated by <a href="https://github.com/PlanetRead/subtitle-mismatch-tool" target="_blank">
    Audio-Subtitle Mismatch Flagging Tool</a> · Planet Read · DMP 2026 · Open-source (MIT)
  </div>
</div>

<script>
const chartData = {chart_data};
const threshold = {threshold};

// ── Mini Chart ─────────────────────────────────────────────────────────────
const chartEl = document.getElementById('miniChart');
const maxScore = Math.max(...chartData.map(d => d.score), 0.01);
chartData.forEach((d, i) => {{
  const bar = document.createElement('div');
  bar.className = 'mini-bar';
  const h = Math.max(4, (d.score / 1.0) * 60);
  bar.style.height = h + 'px';
  bar.style.background = d.status === 'OK'
    ? '#22c55e'
    : d.score < threshold * 0.7 ? '#ef4444' : '#f59e0b';
  bar.title = `${{d.ts}}s — ${{d.score.toFixed(3)}} — ${{d.status}}`;
  bar.onclick = () => {{
    const row = document.querySelector(`tr[data-idx="${{i}}"]`);
    if (row) {{ row.scrollIntoView({{behavior:'smooth', block:'center'}}); row.style.outline = '2px solid #6c72ff'; setTimeout(()=>row.style.outline='', 1500); }}
  }};
  chartEl.appendChild(bar);
}});

// ── Filter & Search ────────────────────────────────────────────────────────
let activeFilter = 'all';
let activeSearch = '';

function filterRows(filter, btn) {{
  activeFilter = filter;
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  applyFilters();
}}

function searchRows(q) {{
  activeSearch = q.toLowerCase();
  applyFilters();
}}

function applyFilters() {{
  const rows = document.querySelectorAll('#resultsTable tbody tr');
  let visible = 0;
  rows.forEach(row => {{
    const status = row.dataset.status;
    const text   = row.dataset.text || '';
    const matchFilter = activeFilter === 'all' || status === activeFilter;
    const matchSearch = !activeSearch || text.includes(activeSearch);
    if (matchFilter && matchSearch) {{
      row.style.display = '';
      visible++;
    }} else {{
      row.style.display = 'none';
    }}
  }});
  document.getElementById('countLabel').textContent =
    `Showing ${{visible}} of {total}`;
}}
</script>
</body>
</html>
"""
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _build_rows(self, results: List[Dict]) -> str:
        rows = []
        for idx, r in enumerate(results):
            ts          = r["timestamp"]
            audio_text  = r["audio_text"] or ""
            ocr_text    = r["ocr_text"]   or ""
            score       = r["score"]
            status      = r["status"]
            breakdown   = r.get("breakdown", {})

            # Score bar color
            if score >= 0.85:
                bar_color = "#22c55e"
            elif score >= 0.70:
                bar_color = "#f59e0b"
            else:
                bar_color = "#ef4444"

            bar_width = int(score * 100)

            # Badge class
            if status == "OK":
                badge_cls = "ok"
                badge_icon = "✓"
                badge_label = "OK"
            elif score < 0.50:
                badge_cls = "review low"
                badge_icon = "✗"
                badge_label = "REVIEW"
            else:
                badge_cls = "review"
                badge_icon = "⚠"
                badge_label = "REVIEW"

            audio_html = f'<div class="text-cell audio">{self._esc(audio_text)}</div>' if audio_text \
                else '<div class="text-empty">(no speech)</div>'
            ocr_html = f'<div class="text-cell ocr">{self._esc(ocr_text)}</div>' if ocr_text \
                else '<div class="text-empty">(no subtitle)</div>'

            breakdown_html = ""
            if breakdown:
                breakdown_html = f"""
                <div class="breakdown">
                  seq: {breakdown.get('sequence_ratio', 0):.3f} &nbsp;
                  tok: {breakdown.get('token_sort_ratio', 0):.3f} &nbsp;
                  jac: {breakdown.get('jaccard_overlap', 0):.3f}
                </div>"""

            search_text = f"{audio_text} {ocr_text}".lower()

            rows.append(f"""
        <tr data-status="{status}" data-text="{self._esc(search_text)}" data-idx="{idx}">
          <td><div class="ts">{ts:.2f}s</div>
              <div style="font-size:0.72rem;color:var(--muted);margin-top:0.2rem">{r['start']:.1f}–{r['end']:.1f}s</div>
          </td>
          <td>{audio_html}</td>
          <td>{ocr_html}</td>
          <td>
            <div class="score-wrap">
              <div class="score-num" style="color:{bar_color}">{score:.3f}</div>
              <div class="score-bar-bg">
                <div class="score-bar-fill" style="width:{bar_width}%;background:{bar_color}"></div>
              </div>
              {breakdown_html}
            </div>
          </td>
          <td><span class="badge {badge_cls}">{badge_icon} {badge_label}</span></td>
        </tr>""")

        return "\n".join(rows)

    def _build_chart_data(self, results: List[Dict]) -> str:
        data = [{"ts": r["timestamp"], "score": r["score"], "status": r["status"]}
                for r in results]
        return json.dumps(data)

    @staticmethod
    def _esc(text: str) -> str:
        """HTML-escape a string."""
        return (text
                .replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace('"', "&quot;"))
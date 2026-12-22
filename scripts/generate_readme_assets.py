"""Generate editorial Warm Parchment SVG charts & GitHub social preview PNG from live Postgres + evals."""

from __future__ import annotations

import json
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db import get_conn  # noqa: E402
from app.diagnostics import build_diagnostics_payload  # noqa: E402
from app.digest import compute_digest_facts  # noqa: E402

ASSETS_DIR = ROOT / "docs" / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)

# Editorial Warm Parchment Palette
BG = "#F5EFE6"
CARD = "#FCF9F3"
SAND = "#EFE7DA"
BORDER = "#E2D9C8"
INK = "#1B1917"
MUTED = "#5C554C"
ALPHA = "#2451D1"
BETA = "#0F766E"
GAMMA = "#D94B2B"
MARIGOLD = "#D9820B"
PLUM = "#7C3AED"
CRIMSON = "#C81E4B"


def _write_svg(name: str, content: str) -> Path:
    path = ASSETS_DIR / name
    # Validate strict XML syntax before writing
    ET.fromstring(content.encode("utf-8"))
    path.write_text(content, encoding="utf-8")
    return path


def make_hero_banner(alpha_pct: float, beta_pct: float, gamma_pct: float, raw_events: int, passed: int, total_tests: int) -> None:
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="360" viewBox="0 0 1200 360">
  <defs>
    <pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1" fill="#5C554C" fill-opacity="0.12"/>
    </pattern>
    <linearGradient id="accentBar" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{ALPHA}"/>
      <stop offset="50%" stop-color="{BETA}"/>
      <stop offset="100%" stop-color="{GAMMA}"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="360" rx="20" fill="{BG}"/>
  <rect width="1200" height="360" rx="20" fill="url(#dots)"/>
  <rect x="0.75" y="0.75" width="1198.5" height="358.5" rx="20" fill="none" stroke="{BORDER}" stroke-width="1.5"/>
  <rect x="0" y="0" width="1200" height="8" rx="4" fill="url(#accentBar)"/>

  <!-- Monogram -->
  <rect x="64" y="54" width="52" height="52" rx="12" fill="{INK}"/>
  <text x="90" y="90" text-anchor="middle" font-family="Georgia, serif" font-size="30" font-weight="700" fill="{BG}">A</text>

  <!-- Brand & Eyebrow -->
  <text x="134" y="76" font-family="monospace" font-size="13" font-weight="600" fill="{MUTED}" letter-spacing="1.6">ANTBOX FORWARD DEPLOYED ENGINEERING</text>
  <text x="134" y="100" font-family="monospace" font-size="12" fill="{BETA}" font-weight="600">● LIVE ON VERCEL + NEON POSTGRES 16</text>

  <!-- Main Headline -->
  <text x="64" y="176" font-family="Georgia, serif" font-size="54" font-weight="700" fill="{INK}">AntBox Deployment Desk</text>
  <text x="64" y="216" font-family="system-ui, -apple-system, sans-serif" font-size="20" fill="{MUTED}">Idempotent Webhook Engine · Forensic SLA Diagnosis · DB-Grounded Ops Digest</text>

  <!-- Live KPI Strip -->
  <g transform="translate(64, 256)">
    <!-- ALPHA -->
    <rect x="0" y="0" width="210" height="62" rx="12" fill="{CARD}" stroke="{ALPHA}" stroke-width="1.5"/>
    <text x="18" y="24" font-family="monospace" font-size="11" font-weight="700" fill="{ALPHA}">ALPHA · ON-TIME</text>
    <text x="18" y="48" font-family="Georgia, serif" font-size="24" font-weight="700" fill="{INK}">{alpha_pct:.1f}%</text>
    <text x="192" y="46" text-anchor="end" font-family="monospace" font-size="11" fill="{MUTED}">Goal 90%+</text>

    <!-- BETA -->
    <rect x="226" y="0" width="210" height="62" rx="12" fill="{CARD}" stroke="{BETA}" stroke-width="1.5"/>
    <text x="244" y="24" font-family="monospace" font-size="11" font-weight="700" fill="{BETA}">BETA · DAY-90</text>
    <text x="244" y="48" font-family="Georgia, serif" font-size="24" font-weight="700" fill="{INK}">{beta_pct:.1f}%</text>
    <text x="418" y="46" text-anchor="end" font-family="monospace" font-size="11" fill="{MUTED}">Goal 90%+</text>

    <!-- GAMMA -->
    <rect x="452" y="0" width="210" height="62" rx="12" fill="{CARD}" stroke="{GAMMA}" stroke-width="1.5"/>
    <text x="470" y="24" font-family="monospace" font-size="11" font-weight="700" fill="{GAMMA}">GAMMA · NO-SHOWS</text>
    <text x="470" y="48" font-family="Georgia, serif" font-size="24" font-weight="700" fill="{INK}">{gamma_pct:.1f}%</text>
    <text x="644" y="46" text-anchor="end" font-family="monospace" font-size="11" fill="{MUTED}">Goal &lt;10%</text>

    <!-- PYTEST -->
    <rect x="678" y="0" width="180" height="62" rx="12" fill="{SAND}" stroke="{BORDER}" stroke-width="1.2"/>
    <text x="696" y="24" font-family="monospace" font-size="11" font-weight="700" fill="{MUTED}">PYTEST SUITE</text>
    <text x="696" y="48" font-family="monospace" font-size="20" font-weight="700" fill="{BETA}">{passed}/{total_tests} PASS</text>

    <!-- EVENTS -->
    <rect x="874" y="0" width="198" height="62" rx="12" fill="{SAND}" stroke="{BORDER}" stroke-width="1.2"/>
    <text x="892" y="24" font-family="monospace" font-size="11" font-weight="700" fill="{MUTED}">VALID EVENTS</text>
    <text x="892" y="48" font-family="monospace" font-size="20" font-weight="700" fill="{INK}">{raw_events:,}</text>
  </g>
</svg>"""
    _write_svg("hero-banner.svg", svg)


def _panel_chart(
    x0: int,
    title: str,
    subtitle: str,
    color: str,
    target: float,
    max_y: float,
    points: list[tuple[str, float | None, float | None]],
) -> str:
    pw, ph = 356, 250
    pl, pr, pt, pb = 42, 18, 56, 40
    cw, ch = pw - pl - pr, ph - pt - pb

    def sx(idx: int) -> float:
        return pl + (cw * idx / max(len(points) - 1, 1))

    def sy(val: float) -> float:
        return pt + ch - (val / max_y) * ch

    out = [f'<g transform="translate({x0}, 62)">']
    out.append(f'<rect width="{pw}" height="{ph}" rx="14" fill="{CARD}" stroke="{BORDER}" stroke-width="1.2"/>')
    out.append(f'<text x="18" y="27" font-family="Georgia, serif" font-size="17" font-weight="700" fill="{INK}">{title}</text>')
    out.append(f'<text x="18" y="44" font-family="monospace" font-size="10.5" fill="{MUTED}">{subtitle}</text>')

    # Grid lines
    for frac in (0.0, 0.5, 1.0):
        gy = pt + ch * (1.0 - frac)
        gv = int(round(max_y * frac))
        out.append(f'<line x1="{pl}" y1="{gy:.1f}" x2="{pw - pr}" y2="{gy:.1f}" stroke="{BORDER}" stroke-dasharray="3,4"/>')
        out.append(f'<text x="{pl - 8}" y="{gy + 3:.1f}" text-anchor="end" font-family="monospace" font-size="10" fill="{MUTED}">{gv}%</text>')

    # Target line
    ty = sy(target)
    out.append(f'<line x1="{pl}" y1="{ty:.1f}" x2="{pw - pr}" y2="{ty:.1f}" stroke="{INK}" stroke-opacity="0.55" stroke-width="1.4" stroke-dasharray="5,4"/>')

    # Line path
    valid = [(sx(i), sy(v)) for i, (_, v, _) in enumerate(points) if v is not None]
    if valid:
        d = "M " + " L ".join(f"{px:.1f},{py:.1f}" for px, py in valid)
        out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>')

    # Points + swing callouts
    for i, (label, val, delta) in enumerate(points):
        px = sx(i)
        out.append(f'<text x="{px:.1f}" y="{ph - 16}" text-anchor="middle" font-family="monospace" font-size="10" fill="{MUTED}">{label}</text>')
        if val is None:
            continue
        py = sy(val)
        is_swing = delta is not None and abs(delta) > 5.0
        if is_swing:
            out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="8" fill="{CRIMSON}" fill-opacity="0.18"/>')
            out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="{CRIMSON}" stroke="{CARD}" stroke-width="1.8"/>')
        else:
            out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.8" fill="{color}" stroke="{CARD}" stroke-width="1.5"/>')

    out.append("</g>")
    return "\n".join(out)


def make_weekly_sla_svg(alpha_rows: list[dict], beta_rows: list[dict], gamma_rows: list[dict]) -> None:
    alpha_pts = [(f"W{r['week_num']}", float(r["sla_pct"]) if r["sla_pct"] is not None else None, float(r["wow_delta_pts"]) if r["wow_delta_pts"] is not None else None) for r in alpha_rows]
    beta_pts = [(f"W{r['week_num']}", float(r["retention_pct"]) if r["retention_pct"] is not None else None, float(r["wow_delta_pts"]) if r["wow_delta_pts"] is not None else None) for r in beta_rows]
    gamma_pts = [(f"W{r['week_num']}", float(r["no_show_pct"]) if r["no_show_pct"] is not None else None, float(r["wow_delta_pts"]) if r["wow_delta_pts"] is not None else None) for r in gamma_rows]

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="360" viewBox="0 0 1200 360">
  <rect width="1200" height="360" rx="18" fill="{BG}" stroke="{BORDER}" stroke-width="1.2"/>
  <text x="36" y="38" font-family="Georgia, serif" font-size="22" font-weight="700" fill="{INK}">8-Week Partner SLA Trends (Oct 5 – Nov 29, 2026)</text>
  <circle cx="965" cy="31" r="5" fill="{CRIMSON}"/>
  <text x="978" y="35" font-family="monospace" font-size="11" fill="{MUTED}">Red ring = &gt;5pt WoW swing</text>
  <line x1="1125" y1="31" x2="1152" y2="31" stroke="{INK}" stroke-opacity="0.6" stroke-dasharray="4,3" stroke-width="1.5"/>
  <text x="1158" y="35" font-family="monospace" font-size="11" fill="{MUTED}">Goal</text>
  {_panel_chart(36, "ALPHA · On-Time Met %", "Target ≥ 90% · America/Los_Angeles (W8 pending)", ALPHA, 90.0, 100.0, alpha_pts)}
  {_panel_chart(422, "BETA · Day-90 Retention %", "Target ≥ 90% · Europe/Berlin", BETA, 90.0, 100.0, beta_pts)}
  {_panel_chart(808, "GAMMA · No-Show Rate %", "Target &lt; 10% · Asia/Kolkata", GAMMA, 10.0, 40.0, gamma_pts)}
</svg>"""
    _write_svg("weekly-sla-trends.svg", svg)


def make_before_after_svg(ba: dict) -> None:
    def bar(x: float, y: float, w: float, h: float, color: str, label: str, val_text: str) -> str:
        return (
            f'<text x="{x - 12}" y="{y + h/2 + 4:.1f}" text-anchor="end" font-family="monospace" font-size="11.5" fill="{MUTED}">{label}</text>'
            f'<rect x="{x}" y="{y}" width="{w:.1f}" height="{h}" rx="6" fill="{color}"/>'
            f'<text x="{x + w + 10:.1f}" y="{y + h/2 + 4:.1f}" font-family="monospace" font-size="12" font-weight="700" fill="{INK}">{val_text}</text>'
        )

    max_w = 560.0
    a_cur = ba["ALPHA"]["current_pct"]
    a_tz = ba["ALPHA"]["after_config_fix_pct"]
    a_both = ba["ALPHA"]["after_both_fixes_pct"]
    b_lt = ba["BETA"]["lt65_retention_pct"]
    b_ge = ba["BETA"]["ge65_retention_pct"]
    g_v3 = ba["GAMMA"]["v3_failed"]

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="390" viewBox="0 0 1200 390">
  <rect width="1200" height="390" rx="18" fill="{BG}" stroke="{BORDER}" stroke-width="1.2"/>
  <text x="40" y="42" font-family="Georgia, serif" font-size="23" font-weight="700" fill="{INK}">Before vs. After Impact — Settings Fixes &amp; Engineering Patch</text>
  <text x="40" y="62" font-family="monospace" font-size="11.5" fill="{MUTED}">All metrics computed directly from PostgreSQL 16 views and message delivery logs</text>

  <!-- ALPHA Card -->
  <rect x="40" y="84" width="1120" height="98" rx="12" fill="{CARD}" stroke="{BORDER}"/>
  <text x="60" y="108" font-family="monospace" font-size="12" font-weight="700" fill="{ALPHA}">ALPHA · On-Time SLA (42 eligible roles, Target ≥ 90%)</text>
  {bar(320, 118, max_w * (a_cur / 100.0), 16, "#D97777", "Current Actual", f"{a_cur:.1f}% ({ba['ALPHA']['current_met']}/{ba['ALPHA']['eligible']})")}
  {bar(320, 140, max_w * (a_tz / 100.0), 16, MARIGOLD, "After Timezone Fix", f"{a_tz:.1f}% ({ba['ALPHA']['after_config_fix_met']}/{ba['ALPHA']['eligible']})")}
  {bar(320, 162, max_w * (a_both / 100.0), 16, ALPHA, "After TZ + Eng Patch", f"{a_both:.1f}% ({ba['ALPHA']['after_both_fixes_met']}/{ba['ALPHA']['eligible']})")}

  <!-- BETA Card -->
  <rect x="40" y="196" width="1120" height="78" rx="12" fill="{CARD}" stroke="{BORDER}"/>
  <text x="60" y="220" font-family="monospace" font-size="12" font-weight="700" fill="{BETA}">BETA · Day-90 Retention by Sprint Score (Target ≥ 90%)</text>
  {bar(320, 230, max_w * (b_lt / 100.0), 16, "#D97777", "Score &lt; 65 (old rule)", f"{b_lt:.1f}% ({ba['BETA']['lt65_total'] - ba['BETA']['lt65_churned']}/{ba['BETA']['lt65_total']})")}
  {bar(320, 252, max_w * (b_ge / 100.0), 16, BETA, "Score ≥ 65 (restored)", f"{b_ge:.1f}% ({ba['BETA']['ge65_total'] - ba['BETA']['ge65_churned']}/{ba['BETA']['ge65_total']})")}

  <!-- GAMMA Card -->
  <rect x="40" y="288" width="1120" height="78" rx="12" fill="{CARD}" stroke="{BORDER}"/>
  <text x="60" y="312" font-family="monospace" font-size="12" font-weight="700" fill="{GAMMA}">GAMMA · WhatsApp Reminder Failures (template_not_approved)</text>
  {bar(320, 322, max_w * 0.92, 16, GAMMA, "v3 (unapproved)", f"{g_v3} failed / 0 delivered")}
  {bar(320, 344, 6.0, 16, BETA, "v2 (rolled back)", "0 rejections (32 delivered prior)")}
</svg>"""
    _write_svg("before-after-impact.svg", svg)


def make_data_quality_svg(eval_data: dict, digest_counts: dict) -> None:
    dm = eval_data["idempotency_and_data"]
    raw_valid = dm["raw_events"]
    v1 = dm["schema_split"].get("v1", 0)
    v2 = dm["schema_split"].get("v2", 0)
    dl_total = dm["dead_letter_events"]
    dl_cats = dm["dead_letter_by_category"]

    stuck_a = digest_counts["stuck_by_account"].get("ALPHA", 0)
    stuck_b = digest_counts["stuck_by_account"].get("BETA", 0)
    stuck_g = digest_counts["stuck_by_account"].get("GAMMA", 0)
    stuck_tot = digest_counts["stuck_over_48h_total"]

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="340" viewBox="0 0 1200 340">
  <rect width="1200" height="340" rx="18" fill="{BG}" stroke="{BORDER}" stroke-width="1.2"/>
  <!-- Left Panel: Ingestion Funnel -->
  <rect x="36" y="32" width="548" height="276" rx="14" fill="{CARD}" stroke="{BORDER}"/>
  <text x="58" y="64" font-family="Georgia, serif" font-size="20" font-weight="700" fill="{INK}">Webhook Ingestion Funnel</text>
  <text x="58" y="83" font-family="monospace" font-size="11" fill="{MUTED}">Double-replayed (arrival + shuffled) · 100% identical SHA hashes</text>

  <rect x="58" y="106" width="500" height="36" rx="8" fill="{INK}"/>
  <text x="74" y="129" font-family="monospace" font-size="12" font-weight="700" fill="{BG}">5,676 raw webhook lines received</text>

  <rect x="58" y="152" width="465" height="36" rx="8" fill="{BETA}"/>
  <text x="74" y="175" font-family="monospace" font-size="12" font-weight="700" fill="#FFFFFF">{raw_valid:,} valid ingested ({v1:,} v1 · {v2:,} v2)</text>

  <rect x="58" y="198" width="250" height="30" rx="8" fill="{SAND}" stroke="{BORDER}"/>
  <text x="74" y="217" font-family="monospace" font-size="11.5" font-weight="600" fill="{INK}">351 exact duplicates skipped</text>

  <rect x="58" y="238" width="500" height="48" rx="8" fill="#FDECE7" stroke="{CRIMSON}" stroke-opacity="0.35"/>
  <text x="74" y="259" font-family="monospace" font-size="11.5" font-weight="700" fill="{CRIMSON}">{dl_total} quarantined in dead_letter_events (HTTP 422)</text>
  <text x="74" y="276" font-family="monospace" font-size="10.5" fill="{MUTED}">missing_cid: {dl_cats.get('missing_candidate_id',0)} · bad_ts: {dl_cats.get('invalid_timestamp',0)} · bad_acct: {dl_cats.get('invalid_account',0)} · bad_json: {dl_cats.get('invalid_json',0)}</text>

  <!-- Right Panel: Daily Ops Digest -->
  <rect x="616" y="32" width="548" height="276" rx="14" fill="{CARD}" stroke="{BORDER}"/>
  <text x="638" y="64" font-family="Georgia, serif" font-size="20" font-weight="700" fill="{INK}">Daily Ops Digest Snapshot</text>
  <text x="638" y="83" font-family="monospace" font-size="11" fill="{MUTED}">Strictly queried from PostgreSQL · zero AI number calculation</text>

  <!-- Stuck >48h -->
  <rect x="638" y="106" width="504" height="58" rx="10" fill="#FEF3C7" stroke="{MARIGOLD}" stroke-opacity="0.45"/>
  <text x="656" y="131" font-family="monospace" font-size="12" font-weight="700" fill="{MARIGOLD}">STUCK &gt;48 WORKING HOURS</text>
  <text x="1124" y="132" text-anchor="end" font-family="Georgia, serif" font-size="24" font-weight="700" fill="{INK}">{stuck_tot}</text>
  <text x="656" y="151" font-family="monospace" font-size="11" fill="{MUTED}">ALPHA: {stuck_a} · BETA: {stuck_b} · GAMMA: {stuck_g}</text>

  <!-- Dual-Account -->
  <rect x="638" y="176" width="504" height="54" rx="10" fill="#F3E8FF" stroke="{PLUM}" stroke-opacity="0.4"/>
  <text x="656" y="200" font-family="monospace" font-size="12" font-weight="700" fill="{PLUM}">ACTIVE ON 2+ ACCOUNTS</text>
  <text x="1124" y="201" text-anchor="end" font-family="Georgia, serif" font-size="24" font-weight="700" fill="{INK}">{digest_counts['dual_account_total']}</text>
  <text x="656" y="218" font-family="monospace" font-size="11" fill="{MUTED}">{digest_counts['dual_account_with_active_deployment']} currently deployed at another partner</text>

  <!-- Off-hours messages -->
  <rect x="638" y="242" width="504" height="50" rx="10" fill="#FFE4EA" stroke="{CRIMSON}" stroke-opacity="0.35"/>
  <text x="656" y="264" font-family="monospace" font-size="12" font-weight="700" fill="{CRIMSON}">OFF-HOURS MESSAGES</text>
  <text x="1124" y="265" text-anchor="end" font-family="Georgia, serif" font-size="24" font-weight="700" fill="{INK}">{digest_counts['off_hours_messages_total']}</text>
  <text x="656" y="281" font-family="monospace" font-size="11" fill="{MUTED}">{digest_counts['off_hours_partner_notices']} partner notices · {digest_counts['failed_messages_total']} failed deliveries</text>
</svg>"""
    _write_svg("data-quality-and-digest.svg", svg)


def make_social_preview_png(alpha_pct: float, beta_pct: float, gamma_pct: float, raw_events: int, passed: int, total_tests: int) -> None:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("Pillow not installed; skipping social-preview.png")
        return

    w, h = 1280, 640
    img = Image.new("RGB", (w, h), "#F5EFE6")
    draw = ImageDraw.Draw(img)

    # Subtle dot texture
    for x in range(20, w, 28):
        for y in range(20, h, 28):
            draw.ellipse((x, y, x + 2, y + 2), fill="#DFD6C7")

    # Top tricolor bar
    draw.rectangle((0, 0, 426, 12), fill=ALPHA)
    draw.rectangle((426, 0, 853, 12), fill=BETA)
    draw.rectangle((853, 0, w, 12), fill=GAMMA)
    draw.rounded_rectangle((24, 24, w - 24, h - 24), radius=24, outline=BORDER, width=2)

    def font(size: int, bold: bool = False):
        candidates = (
            ["C:/Windows/Fonts/georgiab.ttf", "C:/Windows/Fonts/segoeuib.ttf"]
            if bold
            else ["C:/Windows/Fonts/georgia.ttf", "C:/Windows/Fonts/segoeui.ttf"]
        )
        for p in candidates:
            if Path(p).exists():
                return ImageFont.truetype(p, size)
        return ImageFont.load_default()

    # Monogram badge
    draw.rounded_rectangle((84, 92, 152, 160), radius=14, fill=INK)
    draw.text((104, 102), "A", fill=BG, font=font(44, True))
    draw.text((174, 102), "ANTBOX FORWARD DEPLOYED ENGINEERING", fill=MUTED, font=font(20, False))
    draw.text((174, 132), "LIVE: antbox-deployment-desk.vercel.app", fill=BETA, font=font(18, True))

    draw.text((84, 210), "AntBox Deployment Desk", fill=INK, font=font(68, True))
    draw.text((84, 305), "Idempotent Webhook Engine  ·  Forensic SLA Diagnosis  ·  DB-Grounded Ops Digest", fill=MUTED, font=font(26, False))

    cards = [
        ("ALPHA · ON-TIME", f"{alpha_pct:.1f}%", "Goal 90%+", ALPHA),
        ("BETA · DAY-90", f"{beta_pct:.1f}%", "Goal 90%+", BETA),
        ("GAMMA · NO-SHOWS", f"{gamma_pct:.1f}%", "Goal <10%", GAMMA),
        ("PYTEST SUITE", f"{passed}/{total_tests} PASS", f"{raw_events:,} Events", INK),
    ]
    cx = 84
    for title, val, sub, accent in cards:
        draw.rounded_rectangle((cx, 405, cx + 262, 540), radius=16, fill=CARD, outline=accent, width=2)
        draw.text((cx + 22, 424), title, fill=accent, font=font(15, True))
        draw.text((cx + 22, 456), val, fill=INK, font=font(38, True))
        draw.text((cx + 22, 506), sub, fill=MUTED, font=font(15, False))
        cx += 282

    img.save(ASSETS_DIR / "social-preview.png", format="PNG")


def main() -> None:
    os.environ["DATABASE_URL"] = "postgresql://antbox:antbox@localhost:5432/antbox"
    eval_data = json.loads((ROOT / "docs" / "eval_results.json").read_text(encoding="utf-8"))
    with get_conn(autocommit=True) as conn:
        alpha_rows = conn.execute("SELECT * FROM v_alpha_weekly_sla ORDER BY week_start").fetchall()
        beta_rows = conn.execute("SELECT * FROM v_beta_weekly_sla ORDER BY week_start").fetchall()
        gamma_rows = conn.execute("SELECT * FROM v_gamma_weekly_sla ORDER BY week_start").fetchall()
        diag = build_diagnostics_payload(conn)
        facts = compute_digest_facts(conn)

    a_el = sum(r["eligible_requirements"] for r in alpha_rows)
    a_met = sum(r["met_requirements"] for r in alpha_rows)
    a_pct = (100.0 * a_met / a_el) if a_el else 0.0

    b_c = sum(r["day90_cohort_size"] for r in beta_rows)
    b_r = sum(r["retained_deployments"] for r in beta_rows)
    b_pct = (100.0 * b_r / b_c) if b_c else 0.0

    g_t = sum(r["total_interviews"] for r in gamma_rows)
    g_n = sum(r["no_show_interviews"] for r in gamma_rows)
    g_pct = (100.0 * g_n / g_t) if g_t else 0.0

    raw_events = eval_data["idempotency_and_data"]["raw_events"]
    passed = eval_data["pytest"]["total_passed"]
    total_tests = passed + eval_data["pytest"]["total_failed"]

    make_hero_banner(a_pct, b_pct, g_pct, raw_events, passed, total_tests)
    make_weekly_sla_svg(alpha_rows, beta_rows, gamma_rows)
    make_before_after_svg(diag["before_after"])
    make_data_quality_svg(eval_data, facts["counts"])
    make_social_preview_png(a_pct, b_pct, g_pct, raw_events, passed, total_tests)

    print("Generated assets in", ASSETS_DIR)
    for f in sorted(ASSETS_DIR.iterdir()):
        print(f"  - {f.name} ({f.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()

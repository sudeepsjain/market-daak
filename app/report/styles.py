"""CSS stylesheet for all report tiers — single source of truth."""

from app.report.helpers import (
    AMBER, BORDER, DARK, GREEN, GREY, GOLD, LIGHT, MID, NAVY,
    ORANGE, RED, TEAL, WHITE, SHADOW, RADIUS,
)

CSS: str = f"""
/* ── Reset & Base ──────────────────────────────────────────────────────────── */
*, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
:root {{
  --navy: {NAVY}; --gold: {GOLD}; --green: {GREEN}; --red: {RED};
  --shadow: {SHADOW}; --radius: {RADIUS};
}}
html {{ scroll-behavior: smooth; }}
body {{
  font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Arial, sans-serif;
  background: {LIGHT}; color: {DARK}; font-size: 14px; line-height: 1.6;
}}
.container {{ max-width: 960px; margin: 0 auto; padding: 0 16px 48px; }}

/* ── Disclaimer Banner ─────────────────────────────────────────────────────── */
.disclaimer-banner {{
  background: #111827; color: #d1d5db;
  font-size: 11px; text-align: center;
  padding: 7px 16px; line-height: 1.5;
}}
.disclaimer-banner strong {{ color: {GOLD}; }}

/* ── Sticky Nav ────────────────────────────────────────────────────────────── */
nav.sticky-nav {{
  position: sticky; top: 0; z-index: 100;
  background: {NAVY}; box-shadow: 0 2px 12px rgba(10,36,99,.35);
}}
.nav-inner {{
  max-width: 960px; margin: 0 auto;
  display: flex; align-items: center;
  height: 52px; padding: 0 16px; gap: 16px;
}}
.nav-logo {{
  display: flex; align-items: center; gap: 8px;
  color: {WHITE}; font-weight: 700; font-size: 15px;
  flex-shrink: 0; text-decoration: none;
}}
.nav-logo-icon {{
  background: {GOLD}; color: {NAVY};
  font-weight: 800; font-size: 11px;
  width: 30px; height: 30px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 6px;
}}
.nav-links {{
  display: flex; gap: 4px; flex: 1; overflow-x: auto;
}}
.nav-links::-webkit-scrollbar {{ display: none; }}
.nav-links a {{
  color: rgba(255,255,255,.7); text-decoration: none;
  font-size: 12px; font-weight: 500;
  padding: 4px 10px; border-radius: 4px;
  white-space: nowrap; transition: all .15s;
}}
.nav-links a:hover {{ color: {WHITE}; background: rgba(255,255,255,.12); }}
.nav-badges {{ display: flex; gap: 6px; flex-shrink: 0; }}
.nav-badge {{
  display: inline-block; padding: 3px 10px;
  border-radius: 20px; font-size: 10px; font-weight: 700; color: {WHITE};
}}

/* ── Hero ──────────────────────────────────────────────────────────────────── */
.hero {{
  background: linear-gradient(135deg, {NAVY} 0%, #1a3a8f 100%);
  padding: 40px 0 32px; position: relative; overflow: hidden;
}}
.hero::before {{
  content: ''; position: absolute;
  width: 400px; height: 400px;
  background: rgba(255,255,255,.04); border-radius: 50%;
  top: -100px; right: -100px; pointer-events: none;
}}
.hero::after {{
  content: ''; position: absolute;
  width: 250px; height: 250px;
  background: rgba(244,166,35,.06); border-radius: 50%;
  bottom: -80px; left: -60px; pointer-events: none;
}}
.hero-inner {{
  max-width: 960px; margin: 0 auto;
  padding: 0 20px; position: relative; z-index: 1;
}}
.hero-top {{
  display: flex; justify-content: space-between;
  align-items: flex-start; margin-bottom: 24px;
  flex-wrap: wrap; gap: 16px;
}}
.hero-company {{ color: {WHITE}; }}
.hero-ticker {{
  font-size: 36px; font-weight: 800;
  letter-spacing: -.5px; line-height: 1;
}}
.hero-company-name {{
  font-size: 13px; color: rgba(255,255,255,.6); margin-top: 5px;
}}
.hero-cmp-block {{ text-align: right; color: {WHITE}; }}
.hero-cmp-label {{ font-size: 11px; color: rgba(255,255,255,.5); margin-bottom: 2px; }}
.hero-cmp-price {{
  font-size: 38px; font-weight: 800;
  line-height: 1; letter-spacing: -1px;
}}
.hero-cmp-change {{ font-size: 14px; font-weight: 600; margin-top: 5px; }}
.verdict-pill {{
  display: inline-block; padding: 5px 14px;
  border-radius: 20px; font-size: 11px;
  font-weight: 800; letter-spacing: .5px; margin-top: 8px;
}}
.hero-stats {{
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px;
}}
.hero-stat-box {{
  background: rgba(255,255,255,.08);
  border: 1px solid rgba(255,255,255,.12);
  border-radius: 10px; padding: 12px 14px; text-align: center;
}}
.hero-stat-box-label {{
  font-size: 10px; color: rgba(255,255,255,.5);
  margin-bottom: 4px; text-transform: uppercase; letter-spacing: .4px;
}}
.hero-stat-box-value {{
  font-size: 14px; font-weight: 700; color: {WHITE}; white-space: nowrap;
}}
.hero-stat-box-sub {{ font-size: 10px; color: rgba(255,255,255,.45); margin-top: 2px; }}

/* ── Key Metrics Strip ─────────────────────────────────────────────────────── */
.metrics-strip {{
  display: grid; grid-template-columns: repeat(4, 1fr);
  gap: 12px; padding: 20px 0 4px;
}}
.metric-card {{
  background: {WHITE}; border: 1px solid {BORDER};
  border-radius: {RADIUS}; padding: 16px;
  box-shadow: {SHADOW};
  display: flex; align-items: center; gap: 12px;
  transition: transform .15s;
}}
.metric-card:hover {{ transform: translateY(-2px); }}
.metric-icon {{
  width: 40px; height: 40px; border-radius: 10px;
  display: flex; align-items: center; justify-content: center;
  font-size: 18px; flex-shrink: 0;
}}
.metric-body {{ min-width: 0; }}
.metric-label {{
  font-size: 10px; color: {GREY};
  text-transform: uppercase; letter-spacing: .4px;
}}
.metric-value {{
  font-size: 16px; font-weight: 700; color: {DARK};
  margin: 2px 0; white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis;
}}
.metric-sub {{ font-size: 10px; color: {GREY}; }}

/* ── Company Characterization ──────────────────────────────────────────────── */
.char-box {{
  background: linear-gradient(135deg, #1e1e2e 0%, #2d3748 100%);
  border-radius: {RADIUS}; padding: 20px 24px;
  margin: 16px 0; border-left: 4px solid {GOLD};
}}
.char-box-label {{
  font-size: 10px; font-weight: 700; color: {GOLD};
  text-transform: uppercase; letter-spacing: .8px; margin-bottom: 8px;
}}
.char-box-text {{
  font-size: 13px; line-height: 1.8;
  color: rgba(255,255,255,.85); font-style: italic;
}}

/* ── Section Block ─────────────────────────────────────────────────────────── */
.section-block {{ padding: 28px 0 4px; }}
.section-label {{
  font-size: 10px; font-weight: 700; color: {GOLD};
  text-transform: uppercase; letter-spacing: 1px; margin-bottom: 4px;
}}
.section-title {{
  font-size: 20px; font-weight: 700;
  color: {NAVY}; margin-bottom: 4px;
}}
.section-sub {{
  font-size: 12px; color: {GREY}; margin-bottom: 16px;
}}

/* ── Interpretation Panels ─────────────────────────────────────────────────── */
.interp-panel {{
  display: flex; align-items: flex-start; gap: 10px;
  background: #f0f7ff; border-left: 3px solid {NAVY};
  border-radius: 8px; padding: 12px 14px;
  margin: 8px 0 14px; font-size: 12px; line-height: 1.7;
  color: {DARK};
}}
.interp-icon {{ font-size: 16px; flex-shrink: 0; margin-top: 1px; }}
.interp-text {{ flex: 1; }}

/* ── Locked Section ────────────────────────────────────────────────────────── */
.locked-wrap {{
  position: relative; overflow: hidden;
  border-radius: {RADIUS}; margin-bottom: 16px;
}}
.locked-content {{
  filter: blur(5px); user-select: none;
  pointer-events: none; opacity: .75;
}}
.locked-overlay {{
  position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center;
  background: rgba(10,36,99,.05);
}}
.locked-cta {{
  background: {WHITE}; border: 1px solid {BORDER};
  border-radius: 12px; padding: 20px 28px;
  text-align: center;
  box-shadow: 0 8px 32px rgba(10,36,99,.15);
}}
.lock-title {{
  font-size: 14px; font-weight: 700;
  margin: 8px 0 4px; color: {NAVY};
}}
.lock-price {{ font-size: 13px; color: {MID}; margin-bottom: 4px; }}
.lock-price strong {{ color: {NAVY}; }}
.lock-note {{ font-size: 11px; color: {GREY}; }}

/* ── Stat Grid & Card ──────────────────────────────────────────────────────── */
.stat-grid {{ display: grid; gap: 12px; margin-bottom: 12px; }}
.cols-2 {{ grid-template-columns: repeat(2, 1fr); }}
.cols-3 {{ grid-template-columns: repeat(3, 1fr); }}
.cols-4 {{ grid-template-columns: repeat(4, 1fr); }}
.cols-6 {{ grid-template-columns: repeat(6, 1fr); }}
.stat-card {{
  background: {WHITE}; border: 1px solid {BORDER};
  border-radius: {RADIUS}; padding: 16px 18px;
  border-top: 3px solid {TEAL}; box-shadow: {SHADOW};
}}
.stat-label {{
  font-size: 10px; font-weight: 700; color: {GREY};
  text-transform: uppercase; letter-spacing: .4px; margin-bottom: 6px;
}}
.stat-value {{ font-size: 18px; font-weight: 700; color: {DARK}; margin-bottom: 4px; }}
.stat-tip {{ font-size: 11px; color: {GREY}; font-style: italic; line-height: 1.4; }}

/* ── Financial Bars ────────────────────────────────────────────────────────── */
.fin-bars-wrap {{ margin-bottom: 16px; }}
.fin-bar-row {{
  background: {WHITE}; border: 1px solid {BORDER};
  border-radius: {RADIUS}; padding: 14px 18px;
  margin-bottom: 10px; box-shadow: {SHADOW};
}}
.fin-bar-header {{
  display: flex; justify-content: space-between;
  align-items: center; margin-bottom: 8px;
}}
.fin-bar-name {{ font-size: 12px; font-weight: 700; color: {MID}; }}
.fin-bar-val {{ font-size: 15px; font-weight: 800; }}
.fin-bar-wrap {{ margin-top: 6px; }}
.fin-bar-label {{ font-size: 10px; color: {GREY}; margin-bottom: 3px; }}
.fin-bar-track {{
  background: #e8edf5; border-radius: 6px;
  height: 10px; position: relative; overflow: hidden;
}}
.fin-bar-fill {{
  height: 10px; border-radius: 6px;
  position: absolute; top: 0; left: 0;
}}

/* ── Pros & Cons Grid ──────────────────────────────────────────────────────── */
.pro-con-grid {{
  display: grid; grid-template-columns: 1fr 1fr;
  gap: 16px; margin-bottom: 16px;
}}
.pros-col, .cons-col {{
  background: {WHITE}; border: 1px solid {BORDER};
  border-radius: {RADIUS}; padding: 16px 18px; box-shadow: {SHADOW};
}}
.pros-col {{ border-top: 3px solid {GREEN}; }}
.cons-col {{ border-top: 3px solid {RED}; }}
.pc-heading {{
  font-size: 11px; font-weight: 800;
  text-transform: uppercase; letter-spacing: .5px;
  margin-bottom: 12px;
  display: flex; align-items: center; gap: 6px;
}}
.pc-list {{ list-style: none; padding: 0; }}
.pc-list li {{
  font-size: 12px; padding: 8px 0;
  border-bottom: 1px solid {BORDER};
  display: flex; gap: 8px;
  align-items: flex-start; line-height: 1.5; color: {MID};
}}
.pc-list li:last-child {{ border-bottom: none; }}
.pc-icon {{ flex-shrink: 0; font-size: 13px; margin-top: 1px; }}

/* ── Risk Meter ────────────────────────────────────────────────────────────── */
.risk-meter-wrap {{
  background: {WHITE}; border: 1px solid {BORDER};
  border-radius: {RADIUS}; padding: 24px;
  box-shadow: {SHADOW}; margin-bottom: 16px; text-align: center;
}}
.risk-gauge-label {{
  font-size: 18px; font-weight: 800; margin-top: 8px;
}}
.risk-gauge-note {{
  font-size: 11px; color: {GREY}; margin-top: 4px; margin-bottom: 16px;
}}

/* ── Scenario Cards ────────────────────────────────────────────────────────── */
.scenario-grid {{
  display: grid; grid-template-columns: repeat(3, 1fr);
  gap: 12px; margin-bottom: 16px;
}}
.scenario-card {{
  border-radius: {RADIUS}; padding: 18px;
  border: 1px solid {BORDER}; box-shadow: {SHADOW};
}}
.scenario-card.bear {{ background: #fff5f5; border-top: 3px solid {RED}; }}
.scenario-card.base {{ background: #f0f7ff; border-top: 3px solid {NAVY}; }}
.scenario-card.bull {{ background: #f0fdf4; border-top: 3px solid {GREEN}; }}
.sc-title {{
  font-size: 10px; font-weight: 800;
  text-transform: uppercase; letter-spacing: .8px; margin-bottom: 12px;
}}
.sc-target {{ font-size: 24px; font-weight: 800; margin-bottom: 4px; }}
.sc-upside {{ font-size: 13px; font-weight: 700; margin-bottom: 12px; }}
.sc-row {{
  display: flex; justify-content: space-between;
  font-size: 11px; padding: 4px 0;
  border-bottom: 1px solid rgba(0,0,0,.06);
}}
.sc-row:last-child {{ border-bottom: none; }}
.sc-key {{ color: {GREY}; }}
.sc-val {{ font-weight: 700; color: {DARK}; }}

/* ── DCF Calculator ────────────────────────────────────────────────────────── */
.dcf-calc-card {{
  background: {WHITE}; border: 1px solid {BORDER};
  border-radius: {RADIUS}; padding: 24px;
  box-shadow: {SHADOW}; margin-bottom: 16px;
}}
.dcf-intro {{
  font-size: 12px; color: {MID}; margin-bottom: 20px; line-height: 1.6;
}}
.dcf-assumptions {{
  background: {LIGHT}; border-radius: 8px;
  padding: 12px 16px; font-size: 11px;
  color: {GREY}; margin-bottom: 20px; line-height: 1.7;
}}
.dcf-sliders {{ margin-bottom: 24px; }}
.dcf-slider-row {{ margin-bottom: 18px; }}
.dcf-slider-header {{
  display: flex; justify-content: space-between;
  align-items: center; margin-bottom: 6px;
}}
.dcf-slider-label {{ font-size: 12px; font-weight: 600; color: {MID}; }}
.dcf-slider-val {{
  font-size: 14px; font-weight: 800; color: {NAVY};
  background: {LIGHT}; border-radius: 6px; padding: 2px 10px;
}}
.dcf-slider-row input[type=range] {{
  width: 100%; accent-color: {NAVY}; cursor: pointer;
}}
.dcf-output-grid {{
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;
}}
.dcf-result-card {{
  border-radius: 10px; padding: 16px;
  text-align: center; border: 1px solid {BORDER};
}}
.dcf-result-card.bear {{ background: #fff5f5; }}
.dcf-result-card.base {{ background: #f0f7ff; }}
.dcf-result-card.bull {{ background: #f0fdf4; }}
.dcf-result-label {{
  font-size: 10px; font-weight: 800;
  text-transform: uppercase; letter-spacing: .5px; margin-bottom: 8px;
}}
.dcf-result-price {{ font-size: 24px; font-weight: 800; margin-bottom: 4px; }}
.dcf-result-upside {{ font-size: 13px; font-weight: 700; }}
.dcf-note {{
  font-size: 10px; color: {GREY}; font-style: italic;
  margin-top: 14px; text-align: center;
}}

/* ── AI Box ────────────────────────────────────────────────────────────────── */
.ai-box {{
  background: linear-gradient(135deg, #1e1e2e 0%, #374151 100%);
  border-radius: {RADIUS}; overflow: hidden; margin: 24px 0;
  box-shadow: 0 8px 24px rgba(10,36,99,.12);
}}
.ai-label {{
  background: rgba(244,166,35,.15); color: {GOLD};
  font-size: 10px; font-weight: 800;
  padding: 8px 18px; letter-spacing: 1px;
  text-transform: uppercase;
  border-bottom: 1px solid rgba(244,166,35,.2);
}}
.ai-body {{
  color: rgba(255,255,255,.88); font-size: 13px;
  font-style: italic; padding: 16px 18px; line-height: 1.85;
}}

/* ── Volume bar ────────────────────────────────────────────────────────────── */
.vol-bar-wrap {{
  background: {WHITE}; border: 1px solid {BORDER};
  border-radius: {RADIUS}; padding: 14px 18px; margin-bottom: 12px;
  display: flex; align-items: center; gap: 16px;
  flex-wrap: wrap; box-shadow: {SHADOW};
}}
.vol-badge {{
  padding: 5px 14px; border-radius: 20px;
  font-size: 11px; font-weight: 700;
  color: {WHITE}; flex-shrink: 0;
}}
.vol-detail {{ font-size: 12px; color: {MID}; }}
.vol-ratio-bar {{ flex: 1; min-width: 120px; }}
.vol-bar-track {{
  background: #e2e8f0; border-radius: 4px;
  height: 8px; position: relative; margin-top: 4px;
}}
.vol-bar-fill {{
  height: 8px; border-radius: 4px;
  position: absolute; top: 0; left: 0;
}}

/* ── Trend indicators ──────────────────────────────────────────────────────── */
.trend-pills {{ display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }}
.trend-pill {{
  border-radius: 20px; padding: 5px 14px;
  font-size: 11px; font-weight: 700; color: {WHITE};
}}
.ma-table {{
  width: 100%; border-collapse: collapse;
  font-size: 12px; margin-bottom: 12px;
}}
.ma-table td {{ border: 1px solid {BORDER}; padding: 9px 12px; }}
.ma-table .lbl {{
  background: {LIGHT}; font-weight: 700;
  font-size: 10px; color: {NAVY}; width: 28%;
}}
.ma-table .val {{ width: 22%; font-weight: 700; }}

/* ── F&O ───────────────────────────────────────────────────────────────────── */
.fo-note {{
  background: #fff7ed; border: 1px solid #fed7aa;
  border-radius: 8px; padding: 10px 14px;
  font-size: 11px; color: {MID}; font-style: italic;
  margin-bottom: 12px; line-height: 1.6;
}}

/* ── News ──────────────────────────────────────────────────────────────────── */
.news-bar {{
  background: {WHITE}; border: 1px solid {BORDER};
  border-radius: 8px; display: flex;
  justify-content: space-between; align-items: center;
  padding: 10px 14px; margin-bottom: 10px;
  flex-wrap: wrap; gap: 6px; font-size: 12px;
  box-shadow: {SHADOW};
}}
.news-item {{
  background: {WHITE}; border: 1px solid {BORDER};
  border-radius: 8px; font-size: 12px;
  padding: 10px 14px; margin-bottom: 8px;
  line-height: 1.6; color: {DARK}; box-shadow: {SHADOW};
}}

/* ── Heatmap ───────────────────────────────────────────────────────────────── */
.heatmap-wrap {{ overflow-x: auto; margin-bottom: 12px; }}
.heatmap {{ border-collapse: collapse; font-size: 11px; width: 100%; }}
.heatmap th {{
  background: {NAVY}; color: {WHITE};
  padding: 6px 10px; text-align: right; font-size: 10px;
}}
.heatmap th:first-child {{ text-align: center; }}
.heatmap td {{ border: 1px solid {BORDER}; padding: 5px 10px; text-align: right; }}
.heatmap td:first-child {{ font-weight: 700; text-align: center; color: {MID}; }}
.hm-ce {{ background: #fef2f2; }}
.hm-pe {{ background: #f0fdf4; }}
.hm-atm {{ background: #fef9c3; font-weight: 700; }}
.hm-max-pain {{ outline: 2px solid {ORANGE}; }}

/* ── Risk flags ────────────────────────────────────────────────────────────── */
.risk-list {{ display: flex; flex-direction: column; gap: 8px; margin-bottom: 12px; }}
.risk-item {{
  display: flex; align-items: flex-start;
  gap: 10px; padding: 12px 16px;
  border-radius: 10px; font-size: 12px;
}}
.risk-icon {{ font-size: 16px; flex-shrink: 0; margin-top: 1px; }}
.risk-text b {{ display: block; font-size: 12px; margin-bottom: 2px; }}
.risk-text span {{ font-size: 11px; color: {GREY}; }}
.risk-ok {{ background: #f0fdf4; border: 1px solid #bbf7d0; }}
.risk-warn {{ background: #fff7ed; border: 1px solid #fed7aa; }}
.risk-danger {{ background: #fef2f2; border: 1px solid #fecaca; }}

/* ── Shareholding ──────────────────────────────────────────────────────────── */
.sh-grid {{ display: grid; grid-template-columns: repeat(3,1fr); gap: 12px; margin-bottom: 12px; }}
.sh-card {{
  background: {WHITE}; border: 1px solid {BORDER};
  border-radius: {RADIUS}; padding: 14px 16px; box-shadow: {SHADOW};
}}
.sh-label {{
  font-size: 10px; font-weight: 700; color: {GREY};
  text-transform: uppercase; letter-spacing: .4px;
}}
.sh-value {{ font-size: 22px; font-weight: 800; color: {DARK}; margin: 6px 0 3px; }}
.sh-change {{ font-size: 12px; font-weight: 700; }}

/* ── Peers table ───────────────────────────────────────────────────────────── */
.peers-table {{ width: 100%; border-collapse: collapse; font-size: 12px; margin-bottom: 12px; }}
.peers-table th {{
  background: {NAVY}; color: {WHITE};
  padding: 8px 12px; font-size: 10px; text-align: left;
}}
.peers-table td {{ border: 1px solid {BORDER}; padding: 8px 12px; }}
.peers-table tr:nth-child(even) td {{ background: {LIGHT}; }}

/* ── MF & Events tables ────────────────────────────────────────────────────── */
.mf-table, .events-table {{ width: 100%; border-collapse: collapse; font-size: 12px; margin-bottom: 12px; }}
.mf-table th, .events-table th {{
  background: {NAVY}; color: {WHITE};
  padding: 8px 12px; font-size: 10px; text-align: left;
}}
.mf-table td, .events-table td {{ border: 1px solid {BORDER}; padding: 8px 12px; }}
.mf-table tr:nth-child(even) td {{ background: {LIGHT}; }}

/* ── No-data ───────────────────────────────────────────────────────────────── */
.no-data {{
  background: {LIGHT}; border: 1px solid {BORDER};
  border-radius: 8px; padding: 12px 16px;
  font-size: 12px; color: {GREY}; font-style: italic; margin-bottom: 12px;
}}

/* ── Footer ────────────────────────────────────────────────────────────────── */
.footer {{
  border-top: 1px solid {BORDER}; margin-top: 40px;
  padding-top: 16px; padding-bottom: 8px;
}}
.footer-main {{
  display: flex; justify-content: space-between; align-items: center;
  font-size: 11px; color: {GREY};
  margin-bottom: 6px; flex-wrap: wrap; gap: 4px;
}}
.not-advice {{ color: {RED}; font-weight: 700; }}
.disclaimer {{ font-size: 10px; color: #94a3b8; line-height: 1.6; }}

/* ── Print ─────────────────────────────────────────────────────────────────── */
@media print {{
  nav.sticky-nav, .disclaimer-banner {{ position: static; }}
  body {{ background: {WHITE}; }}
  .container {{ max-width: 100%; }}
  .locked-overlay {{ display: none; }}
  .locked-content {{ filter: none; opacity: 1; pointer-events: auto; }}
}}

/* ── Mobile ────────────────────────────────────────────────────────────────── */
@media (max-width: 600px) {{
  .hero-stats {{ grid-template-columns: repeat(2, 1fr); }}
  .metrics-strip {{ grid-template-columns: repeat(2, 1fr); }}
  .cols-3 {{ grid-template-columns: repeat(2, 1fr); }}
  .cols-4 {{ grid-template-columns: repeat(2, 1fr); }}
  .cols-6 {{ grid-template-columns: repeat(3, 1fr); }}
  .sh-grid {{ grid-template-columns: repeat(2, 1fr); }}
  .pro-con-grid {{ grid-template-columns: 1fr; }}
  .scenario-grid {{ grid-template-columns: 1fr; }}
  .dcf-output-grid {{ grid-template-columns: 1fr; }}
  .hero-cmp-price {{ font-size: 30px; }}
  .hero-ticker {{ font-size: 26px; }}
  .nav-links {{ display: none; }}
  .trend-pills {{ flex-direction: column; }}
  .hero-top {{ flex-direction: column; }}
  .hero-cmp-block {{ text-align: left; }}
}}
@media (max-width: 480px) {{
  .metrics-strip {{ grid-template-columns: 1fr 1fr; }}
  .hero-stats {{ grid-template-columns: 1fr 1fr; }}
}}
"""

"""
CSS stylesheet for all report tiers — single source of truth.
Import CSS and embed it in the <style> tag.
"""

from app.report.helpers import (
    AMBER, BORDER, DARK, GREEN, GREY, GOLD, LIGHT, MID, NAVY,
    ORANGE, RED, TEAL, WHITE,
)

CSS: str = f"""
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Arial,sans-serif;background:#f0f4f8;color:{DARK}}}
.page{{max-width:900px;margin:0 auto;background:{WHITE};padding:16px 18px}}

/* Header */
.header{{display:flex;justify-content:space-between;align-items:center;padding:12px 16px;
  background:{WHITE};border:1px solid {BORDER};border-bottom:3px solid {NAVY};
  border-radius:6px;margin-bottom:12px}}
.brand{{display:flex;align-items:center;gap:10px}}
.brand-logo{{background:{GOLD};color:{NAVY};font-weight:700;font-size:13px;
  width:38px;height:38px;display:flex;align-items:center;justify-content:center;
  border-radius:5px;flex-shrink:0}}
.brand-name{{font-size:16px;font-weight:700;color:{NAVY};line-height:1.2}}
.brand-tag{{font-size:10px;color:{GREY}}}
.ticker-area{{text-align:right}}
.ticker-name{{font-size:22px;font-weight:700;color:{NAVY}}}
.tier-badge{{display:inline-block;padding:3px 12px;border-radius:4px;
  font-size:10px;font-weight:700;color:{WHITE};margin-top:4px}}

/* Section header */
.sec-hdr{{display:flex;align-items:center;gap:8px;background:{NAVY};color:{WHITE};
  padding:6px 12px;border-radius:5px;margin:14px 0 8px}}
.sec-num{{background:rgba(255,255,255,0.15);border-radius:3px;
  font-size:9px;font-weight:700;padding:1px 5px}}
.sec-title{{font-size:12px;font-weight:700;flex:1}}
.sec-sub{{font-size:10px;color:#94a3b8;text-align:right}}

/* Stat grid */
.stat-grid{{display:grid;gap:6px;margin-bottom:8px}}
.cols-2{{grid-template-columns:repeat(2,1fr)}}
.cols-3{{grid-template-columns:repeat(3,1fr)}}
.cols-4{{grid-template-columns:repeat(4,1fr)}}
.cols-6{{grid-template-columns:repeat(6,1fr)}}

/* Stat card */
.stat-card{{background:{WHITE};border:1px solid {BORDER};border-radius:5px;
  padding:10px 12px;border-top:3px solid {TEAL}}}
.stat-label{{font-size:10px;font-weight:700;color:#1e3a5f;margin-bottom:2px}}
.stat-value{{font-size:15px;font-weight:700;color:{DARK}}}
.stat-tip{{font-size:10px;color:#94a3b8;font-style:italic;margin-top:2px;line-height:1.4}}

/* Price hero */
.price-hero{{display:flex;border:1px solid {BORDER};border-radius:5px;
  overflow:hidden;margin-bottom:8px}}
.hero-cmp{{background:{NAVY};color:{WHITE};padding:14px 16px;min-width:180px}}
.hero-cmp-label{{font-size:10px;color:#94a3b8}}
.hero-cmp-price{{font-size:30px;font-weight:700;line-height:1.1;margin:2px 0}}
.hero-cmp-change{{font-size:12px;font-weight:600}}
.hero-stats{{display:flex;flex:1;flex-wrap:wrap;background:{LIGHT}}}
.hero-stat{{flex:1;min-width:100px;padding:12px 10px;border-left:1px solid {BORDER}}}
.hero-stat-label{{font-size:10px;color:{GREY}}}
.hero-stat-value{{font-size:13px;font-weight:700;margin-top:3px}}

/* Volume bar */
.vol-bar-wrap{{background:{LIGHT};border:1px solid {BORDER};border-radius:5px;
  padding:12px 16px;margin-bottom:8px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}}
.vol-badge{{padding:4px 12px;border-radius:20px;font-size:11px;font-weight:700;color:{WHITE}}}
.vol-detail{{font-size:12px;color:{MID}}}
.vol-ratio-bar{{flex:1;min-width:120px}}
.vol-bar-track{{background:#e2e8f0;border-radius:4px;height:8px;position:relative;margin-top:4px}}
.vol-bar-fill{{height:8px;border-radius:4px;position:absolute;top:0;left:0}}

/* Trend indicators */
.trend-pills{{display:flex;gap:8px;margin-bottom:8px;flex-wrap:wrap}}
.trend-pill{{border-radius:20px;padding:5px 14px;font-size:11px;font-weight:700;color:{WHITE}}}
.ma-table{{width:100%;border-collapse:collapse;font-size:12px;margin-bottom:8px}}
.ma-table td{{border:1px solid {BORDER};padding:7px 10px}}
.ma-table .lbl{{background:#e2e8f0;font-weight:700;font-size:10px;color:#1e3a5f;width:25%}}
.ma-table .val{{width:25%}}

/* AI box */
.ai-box{{border:1px solid #bfdbfe;border-radius:5px;overflow:hidden;margin:12px 0}}
.ai-label{{background:#1e3a5f;color:{GOLD};font-size:11px;font-weight:700;padding:7px 12px}}
.ai-body{{background:#f0f7ff;color:{MID};font-size:12px;font-style:italic;
  padding:12px 14px;line-height:1.7}}

/* F&O */
.fo-note{{background:#fff7ed;border:1px solid #fed7aa;border-radius:5px;
  padding:8px 12px;font-size:11px;color:{MID};font-style:italic;margin-bottom:8px;line-height:1.5}}

/* News */
.news-bar{{background:{LIGHT};border:1px solid {BORDER};border-radius:5px;
  display:flex;justify-content:space-between;align-items:center;
  padding:8px 12px;margin-bottom:8px;flex-wrap:wrap;gap:6px;font-size:12px}}
.news-item{{font-size:12px;padding:5px 0;border-bottom:1px solid {LIGHT};
  line-height:1.55;color:{DARK}}}

/* Heatmap table */
.heatmap-wrap{{overflow-x:auto;margin-bottom:8px}}
.heatmap{{border-collapse:collapse;font-size:11px;width:100%}}
.heatmap th{{background:{NAVY};color:{WHITE};padding:5px 8px;text-align:right;font-size:10px}}
.heatmap th:first-child{{text-align:center}}
.heatmap td{{border:1px solid {BORDER};padding:5px 8px;text-align:right}}
.heatmap td:first-child{{font-weight:700;text-align:center;color:{MID}}}
.hm-ce{{background:#fef2f2}}
.hm-pe{{background:#f0fdf4}}
.hm-atm{{background:#fef9c3;font-weight:700}}
.hm-max-pain{{outline:2px solid {ORANGE}}}

/* Risk flags */
.risk-list{{display:flex;flex-direction:column;gap:6px;margin-bottom:8px}}
.risk-item{{display:flex;align-items:flex-start;gap:8px;padding:8px 12px;
  border-radius:5px;font-size:12px}}
.risk-icon{{font-size:14px;flex-shrink:0;margin-top:1px}}
.risk-text b{{display:block;font-size:12px}}
.risk-text span{{font-size:11px;color:{GREY}}}
.risk-ok{{background:#f0fdf4;border:1px solid #bbf7d0}}
.risk-warn{{background:#fff7ed;border:1px solid #fed7aa}}
.risk-danger{{background:#fef2f2;border:1px solid #fecaca}}

/* Shareholding */
.sh-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-bottom:8px}}
.sh-card{{background:{WHITE};border:1px solid {BORDER};border-radius:5px;padding:10px 12px}}
.sh-label{{font-size:10px;font-weight:700;color:#1e3a5f}}
.sh-value{{font-size:18px;font-weight:700;color:{DARK};margin:2px 0}}
.sh-change{{font-size:11px;font-weight:600}}

/* Peers table */
.peers-table{{width:100%;border-collapse:collapse;font-size:12px;margin-bottom:8px}}
.peers-table th{{background:{NAVY};color:{WHITE};padding:6px 10px;font-size:10px;text-align:left}}
.peers-table td{{border:1px solid {BORDER};padding:6px 10px}}
.peers-table tr:nth-child(even) td{{background:{LIGHT}}}

/* MF table */
.mf-table{{width:100%;border-collapse:collapse;font-size:12px;margin-bottom:8px}}
.mf-table th{{background:{NAVY};color:{WHITE};padding:6px 10px;font-size:10px;text-align:left}}
.mf-table td{{border:1px solid {BORDER};padding:6px 10px}}
.mf-table tr:nth-child(even) td{{background:{LIGHT}}}

/* Corporate events */
.events-table{{width:100%;border-collapse:collapse;font-size:12px;margin-bottom:8px}}
.events-table th{{background:{NAVY};color:{WHITE};padding:6px 10px;font-size:10px;text-align:left}}
.events-table td{{border:1px solid {BORDER};padding:6px 10px}}

/* No-data notice */
.no-data{{background:{LIGHT};border:1px solid {BORDER};border-radius:5px;
  padding:10px 14px;font-size:12px;color:{GREY};font-style:italic;margin-bottom:8px}}

/* Footer */
.footer{{border-top:1px solid {BORDER};margin-top:16px;padding-top:8px}}
.footer-main{{display:flex;justify-content:space-between;align-items:center;
  font-size:11px;color:{GREY};margin-bottom:4px;flex-wrap:wrap;gap:4px}}
.not-advice{{color:{RED};font-weight:700}}
.disclaimer{{font-size:10px;color:#94a3b8;line-height:1.5}}

@media print{{
  body{{background:{WHITE}}}
  .page{{max-width:100%;padding:8px}}
}}
@media(max-width:600px){{
  .cols-3{{grid-template-columns:repeat(2,1fr)}}
  .cols-4{{grid-template-columns:repeat(2,1fr)}}
  .cols-6{{grid-template-columns:repeat(3,1fr)}}
  .sh-grid{{grid-template-columns:repeat(2,1fr)}}
  .hero-stat{{min-width:80px}}
  .trend-pills{{flex-direction:column}}
}}
"""

"""
Landing page HTML — served at GET / on the Railway web service.
"""

from app.report.helpers import image_base64

_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Market Daak — NSE Stock Reports on Telegram</title>
<meta name="description" content="Instant NSE stock analysis reports delivered to your Telegram. Technical, fundamental, AI-powered. From ₹29.">
<style>
  :root {{
    --navy:  #0a2463;
    --navy2: #1a3a8f;
    --gold:  #f4a623;
    --green: #27ae60;
    --red:   #e74c3c;
    --orange:#e67e22;
    --teal:  #0891b2;
    --light: #f4f6fb;
    --dark:  #1e293b;
    --muted: #64748b;
    --border:#e2e8f0;
    --shadow:0 4px 24px rgba(10,36,99,.10);
    --r:     14px;
  }}
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{font-family:'Segoe UI',system-ui,-apple-system,sans-serif;background:var(--light);color:var(--dark);line-height:1.6}}
  a{{color:inherit;text-decoration:none}}

  /* ── Sticky nav ── */
  .topnav{{
    position:sticky;top:0;z-index:100;
    background:var(--navy);border-bottom:1px solid rgba(255,255,255,.08);
    padding:0 24px;height:56px;display:flex;align-items:center;justify-content:space-between
  }}
  .topnav-logo{{display:flex;align-items:center;gap:10px;color:#fff;font-weight:800;font-size:16px}}
  .topnav-logo img{{height:30px;width:auto}}
  .topnav-cta{{
    padding:8px 20px;border-radius:30px;background:var(--gold);
    color:var(--navy);font-size:13px;font-weight:700
  }}
  .topnav-cta:hover{{opacity:.88}}

  /* ── Hero ── */
  .hero{{
    background:linear-gradient(135deg,var(--navy) 0%,var(--navy2) 100%);
    color:#fff;padding:72px 24px 80px;text-align:center;position:relative;overflow:hidden
  }}
  .hero::before{{
    content:'';position:absolute;inset:0;
    background:repeating-linear-gradient(45deg,transparent,transparent 60px,rgba(255,255,255,.015) 60px,rgba(255,255,255,.015) 120px)
  }}
  .hero-inner{{position:relative;max-width:720px;margin:0 auto}}
  .hero-logo{{margin-bottom:24px}}
  .hero-logo img{{height:72px;width:auto}}
  .hero-badge{{
    display:inline-block;padding:4px 14px;border-radius:20px;
    background:rgba(244,166,35,.18);border:1px solid rgba(244,166,35,.4);
    color:var(--gold);font-size:12px;font-weight:700;letter-spacing:1px;
    text-transform:uppercase;margin-bottom:20px
  }}
  .hero h1{{font-size:clamp(28px,5vw,46px);font-weight:800;line-height:1.15;margin-bottom:18px}}
  .hero h1 span{{color:var(--gold)}}
  .hero-sub{{font-size:clamp(15px,2vw,18px);color:rgba(255,255,255,.72);max-width:560px;margin:0 auto 36px}}
  .cta-row{{display:flex;gap:14px;justify-content:center;flex-wrap:wrap}}
  .btn{{
    display:inline-flex;align-items:center;gap:8px;
    padding:14px 28px;border-radius:40px;font-size:15px;font-weight:700;
    cursor:pointer;transition:transform .15s,box-shadow .15s
  }}
  .btn:hover{{transform:translateY(-2px);box-shadow:0 8px 24px rgba(0,0,0,.2)}}
  .btn-primary{{background:var(--gold);color:var(--navy)}}
  .btn-secondary{{background:rgba(255,255,255,.12);color:#fff;border:1px solid rgba(255,255,255,.3)}}
  .hero-note{{margin-top:28px;font-size:12px;color:rgba(255,255,255,.4)}}

  /* ── Container ── */
  .container{{max-width:960px;margin:0 auto;padding:0 24px}}

  /* ── How it works ── */
  .how{{padding:72px 0 60px}}
  .section-label{{font-size:11px;font-weight:700;color:var(--gold);letter-spacing:2px;text-transform:uppercase;text-align:center;margin-bottom:8px}}
  .section-title{{font-size:clamp(22px,3vw,32px);font-weight:800;color:var(--navy);text-align:center;margin-bottom:8px}}
  .section-sub{{font-size:14px;color:var(--muted);text-align:center;margin-bottom:48px}}
  .steps{{display:grid;grid-template-columns:repeat(3,1fr);gap:28px}}
  .step{{background:#fff;border-radius:var(--r);box-shadow:var(--shadow);padding:28px 22px;text-align:center}}
  .step-num{{
    width:40px;height:40px;border-radius:50%;background:var(--navy);color:#fff;
    font-size:16px;font-weight:800;display:flex;align-items:center;justify-content:center;
    margin:0 auto 16px
  }}
  .step h3{{font-size:15px;font-weight:700;color:var(--navy);margin-bottom:8px}}
  .step p{{font-size:13px;color:var(--muted);line-height:1.6}}
  .step-cmd{{
    display:inline-block;margin-top:12px;padding:6px 14px;border-radius:6px;
    background:var(--light);font-family:monospace;font-size:13px;color:var(--navy);font-weight:700
  }}

  /* ── Pricing ── */
  .pricing{{padding:60px 0 72px;background:#fff}}
  .tier-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:24px}}
  .tier-card{{
    border-radius:var(--r);border:2px solid var(--border);
    padding:28px 22px;position:relative;background:#fff;transition:border-color .2s,box-shadow .2s
  }}
  .tier-card:hover{{border-color:var(--navy);box-shadow:var(--shadow)}}
  .tier-card.featured{{border-color:var(--gold);background:linear-gradient(160deg,#fffdf5,#fff)}}
  .tier-badge{{
    position:absolute;top:-14px;left:50%;transform:translateX(-50%);
    background:var(--gold);color:var(--navy);font-size:11px;font-weight:800;
    padding:3px 14px;border-radius:20px;letter-spacing:.5px;white-space:nowrap
  }}
  .tier-name{{font-size:12px;font-weight:700;color:var(--muted);letter-spacing:1px;text-transform:uppercase;margin-bottom:6px}}
  .tier-price{{font-size:36px;font-weight:800;color:var(--navy);line-height:1}}
  .tier-price span{{font-size:16px;font-weight:500;color:var(--muted)}}
  .tier-desc{{font-size:13px;color:var(--muted);margin:10px 0 20px;line-height:1.5}}
  .tier-features{{list-style:none}}
  .tier-features li{{
    display:flex;align-items:flex-start;gap:8px;font-size:13px;color:var(--dark);
    padding:5px 0;border-bottom:1px solid var(--border)
  }}
  .tier-features li:last-child{{border-bottom:none}}
  .tier-features .tick{{color:var(--green);font-weight:700;flex-shrink:0;margin-top:1px}}
  .tier-features .lock{{color:var(--muted);flex-shrink:0;margin-top:1px}}
  .tier-cmd{{
    display:block;margin-top:18px;padding:10px;border-radius:8px;
    background:var(--light);font-family:monospace;font-size:13px;color:var(--navy);
    font-weight:700;text-align:center
  }}

  /* ── Language strip ── */
  .lang-strip{{padding:48px 0;background:linear-gradient(135deg,var(--navy),var(--navy2));color:#fff}}
  .lang-strip .section-title{{color:#fff}}
  .lang-strip .section-sub{{color:rgba(255,255,255,.6)}}
  .lang-chips{{display:flex;flex-wrap:wrap;gap:10px;justify-content:center;margin-top:8px}}
  .lang-chip{{
    padding:6px 16px;border-radius:20px;font-size:13px;font-weight:600;
    background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.25);color:#fff
  }}

  /* ── What's inside ── */
  .inside{{padding:72px 0}}
  .inside-grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:20px}}
  .inside-card{{background:#fff;border-radius:var(--r);box-shadow:var(--shadow);padding:22px}}
  .inside-icon{{font-size:26px;margin-bottom:10px}}
  .inside-card h3{{font-size:14px;font-weight:700;color:var(--navy);margin-bottom:6px}}
  .inside-card p{{font-size:13px;color:var(--muted);line-height:1.6}}

  /* ── FAQ ── */
  .faq{{padding:60px 0;background:#fff}}
  .faq-list{{max-width:680px;margin:0 auto}}
  .faq-item{{border-bottom:1px solid var(--border);padding:18px 0}}
  .faq-item:last-child{{border-bottom:none}}
  .faq-q{{font-size:14px;font-weight:700;color:var(--navy);margin-bottom:6px}}
  .faq-a{{font-size:13px;color:var(--muted);line-height:1.7}}

  /* ── Footer ── */
  .footer{{background:var(--navy);color:rgba(255,255,255,.5);padding:28px 24px;text-align:center;font-size:12px}}
  .footer a{{color:rgba(255,255,255,.7)}}
  .footer-logo{{margin-bottom:12px}}
  .footer-logo img{{height:36px;width:auto;opacity:.85}}
  .footer-top{{margin-bottom:8px;font-size:14px;font-weight:600;color:rgba(255,255,255,.8)}}

  /* ── Disclaimer banner ── */
  .disclaimer-bar{{
    background:#7c3aed;color:#fff;text-align:center;font-size:12px;padding:8px 16px;font-weight:500
  }}

  /* ── Responsive ── */
  @media(max-width:640px){{
    .steps{{grid-template-columns:1fr}}
    .tier-grid{{grid-template-columns:1fr}}
    .inside-grid{{grid-template-columns:1fr}}
    .cta-row{{flex-direction:column;align-items:center}}
    .topnav-logo span{{display:none}}
  }}
</style>
</head>
<body>

<div class="disclaimer-bar">
  &#9888; Market Daak is NOT a SEBI-registered Investment Adviser. Reports are for educational purposes only — not investment advice.
</div>

<!-- ── Sticky nav ── -->
<nav class="topnav">
  <a class="topnav-logo" href="#">
    {LOGO_ICON_TAG}
    <span>Market Daak</span>
  </a>
  <a class="topnav-cta" href="https://t.me/MarketDaakBot" target="_blank">Open Bot &#8599;</a>
</nav>

<!-- ── Hero ── -->
<section class="hero">
  <div class="hero-inner">
    {TEXT_LOGO_TAG}
    <div class="hero-badge">Powered by AI &nbsp;&bull;&nbsp; NSE Listed Stocks</div>
    <h1>NSE Stock Reports.<br><span>In Your Telegram. Instantly.</span></h1>
    <p class="hero-sub">
      Deep technical analysis, fundamental data, AI insights, F&amp;O positioning,
      and risk assessment &mdash; delivered as a rich HTML report in seconds.
    </p>
    <div class="cta-row">
      <a class="btn btn-primary" href="https://t.me/MarketDaakBot" target="_blank">
        &#9992; Open Telegram Bot
      </a>
      <a class="btn btn-secondary" href="#pricing">View Pricing &darr;</a>
    </div>
    <div class="hero-note">From &#8377;29 per report &nbsp;&bull;&nbsp; No subscription &nbsp;&bull;&nbsp; Pay per report</div>
  </div>
</section>

<!-- ── How it works ── -->
<section class="how">
  <div class="container">
    <div class="section-label">Getting Started</div>
    <div class="section-title">Three Steps to Your Report</div>
    <div class="section-sub">No sign-up, no subscription. Just pay and receive.</div>
    <div class="steps">
      <div class="step">
        <div class="step-num">1</div>
        <h3>Open the Bot</h3>
        <p>Search <strong>@MarketDaakBot</strong> on Telegram or click the button above. Hit <em>Start</em> to begin.</p>
      </div>
      <div class="step">
        <div class="step-num">2</div>
        <h3>Request a Report</h3>
        <p>Type your NSE ticker and optional tier. The bot will show you a payment link.</p>
        <span class="step-cmd">/report INFY full</span>
      </div>
      <div class="step">
        <div class="step-num">3</div>
        <h3>Pay &amp; Receive</h3>
        <p>Complete payment via Razorpay (UPI / card / netbanking). Your HTML report arrives in seconds.</p>
      </div>
    </div>
  </div>
</section>

<!-- ── Pricing ── -->
<section class="pricing" id="pricing">
  <div class="container">
    <div class="section-label">Pricing</div>
    <div class="section-title">Pick Your Depth</div>
    <div class="section-sub">All reports include live data from NSE. No recurring charges.</div>
    <div class="tier-grid">

      <!-- Basic -->
      <div class="tier-card">
        <div class="tier-name">Basic</div>
        <div class="tier-price">&#8377;29 <span>/ report</span></div>
        <div class="tier-desc">Essential snapshot for a quick read on any NSE stock.</div>
        <ul class="tier-features">
          <li><span class="tick">&#10003;</span> Live CMP, volume &amp; change%</li>
          <li><span class="tick">&#10003;</span> RSI, MACD signal, trend direction</li>
          <li><span class="tick">&#10003;</span> Support &amp; resistance levels</li>
          <li><span class="tick">&#10003;</span> AI-generated summary &amp; verdict</li>
          <li><span class="tick">&#10003;</span> Recent news headlines</li>
          <li><span class="lock">&#9881;</span> Fundamentals (Full+)</li>
          <li><span class="lock">&#9881;</span> F&amp;O data (Full+)</li>
        </ul>
        <span class="tier-cmd">/report RELIANCE</span>
      </div>

      <!-- Full -->
      <div class="tier-card featured">
        <div class="tier-badge">Most Popular</div>
        <div class="tier-name">Full</div>
        <div class="tier-price">&#8377;49 <span>/ report</span></div>
        <div class="tier-desc">Complete analysis with fundamentals, F&amp;O, and extended technicals.</div>
        <ul class="tier-features">
          <li><span class="tick">&#10003;</span> Everything in Basic</li>
          <li><span class="tick">&#10003;</span> P/E, ROE, ROCE, D/E, EPS</li>
          <li><span class="tick">&#10003;</span> Revenue &amp; PAT growth bars</li>
          <li><span class="tick">&#10003;</span> Pros &amp; cons (AI-generated)</li>
          <li><span class="tick">&#10003;</span> F&amp;O snapshot &mdash; PCR, OI, Put/Call</li>
          <li><span class="tick">&#10003;</span> Extended MACD, Bollinger, ADX</li>
          <li><span class="lock">&#9881;</span> Sector peers, shareholding (Deep)</li>
        </ul>
        <span class="tier-cmd">/report INFY full</span>
      </div>

      <!-- Deep -->
      <div class="tier-card">
        <div class="tier-name">Deep</div>
        <div class="tier-price">&#8377;99 <span>/ report</span></div>
        <div class="tier-desc">Full institutional-grade research with interactive DCF and risk gauge.</div>
        <ul class="tier-features">
          <li><span class="tick">&#10003;</span> Everything in Full</li>
          <li><span class="tick">&#10003;</span> Sector peer comparison table</li>
          <li><span class="tick">&#10003;</span> Promoter / FII / DII / MF holdings</li>
          <li><span class="tick">&#10003;</span> Bear / Base / Bull scenario analysis</li>
          <li><span class="tick">&#10003;</span> Options heatmap (OI by strike)</li>
          <li><span class="tick">&#10003;</span> Risk gauge (0&ndash;100 score)</li>
          <li><span class="tick">&#10003;</span> Interactive DCF calculator</li>
        </ul>
        <span class="tier-cmd">/report TCS deep</span>
      </div>

    </div>
  </div>
</section>

<!-- ── Language strip ── -->
<section class="lang-strip">
  <div class="container">
    <div class="section-label" style="color:rgba(244,166,35,.8)">Regional Languages</div>
    <div class="section-title">Reports in Your Language</div>
    <div class="section-sub">The AI summary section can be delivered in 10 Indian languages.</div>
    <div class="lang-chips">
      <span class="lang-chip">Hindi</span>
      <span class="lang-chip">Tamil</span>
      <span class="lang-chip">Telugu</span>
      <span class="lang-chip">Kannada</span>
      <span class="lang-chip">Malayalam</span>
      <span class="lang-chip">Marathi</span>
      <span class="lang-chip">Gujarati</span>
      <span class="lang-chip">Bengali</span>
      <span class="lang-chip">Punjabi</span>
      <span class="lang-chip">Odia</span>
    </div>
    <p style="text-align:center;margin-top:16px;font-size:13px;color:rgba(255,255,255,.5)">
      Example: <code style="background:rgba(255,255,255,.1);padding:2px 8px;border-radius:4px">/report HDFC full hindi</code>
    </p>
  </div>
</section>

<!-- ── What's inside ── -->
<section class="inside">
  <div class="container">
    <div class="section-label">What's Inside</div>
    <div class="section-title">Every Report Section Explained</div>
    <div class="section-sub" style="margin-bottom:36px">All data is fetched live at the time of your request.</div>
    <div class="inside-grid">
      <div class="inside-card">
        <div class="inside-icon">&#128200;</div>
        <h3>Price Action &amp; Technicals</h3>
        <p>Live CMP, volume vs 10-day average, RSI with zone interpretation, MACD signal, MA20/MA50 stacking, support and resistance levels with ATR-based sizing guidance.</p>
      </div>
      <div class="inside-card">
        <div class="inside-icon">&#127970;</div>
        <h3>Fundamentals</h3>
        <p>P/E, ROE, ROCE, D/E ratio, EPS &mdash; with a visual bar showing revenue and PAT growth over the last year. Context on whether the stock trades at a premium or discount to its sector median.</p>
      </div>
      <div class="inside-card">
        <div class="inside-icon">&#129302;</div>
        <h3>AI Analysis</h3>
        <p>Claude Haiku generates a structured verdict (Bullish / Bearish / Neutral), investment pros and cons, a company characterization, and a narrative summary &mdash; all grounded in the live data.</p>
      </div>
      <div class="inside-card">
        <div class="inside-icon">&#128240;</div>
        <h3>News &amp; Sentiment</h3>
        <p>Latest headlines from Google News with sentiment score. Full reports include F&amp;O snapshot: Put-Call Ratio, total OI, max pain price, and what the positioning implies for near-term direction.</p>
      </div>
      <div class="inside-card">
        <div class="inside-icon">&#9878;</div>
        <h3>Risk Assessment</h3>
        <p>Auto-scored 0&ndash;100 risk gauge based on RSI extremes, 52-week price position, debt levels, and trend alignment. Includes a list of detected risk flags with plain-English explanations.</p>
      </div>
      <div class="inside-card">
        <div class="inside-icon">&#129518;</div>
        <h3>DCF Calculator (Deep only)</h3>
        <p>Interactive sliders for Revenue CAGR, PAT Margin, and Exit P/E. Three scenario cards &mdash; Bear / Base / Bull &mdash; update live showing target price and upside percentage from current CMP.</p>
      </div>
    </div>
  </div>
</section>

<!-- ── FAQ ── -->
<section class="faq">
  <div class="container">
    <div class="section-label">FAQ</div>
    <div class="section-title">Common Questions</div>
    <div class="section-sub" style="margin-bottom:36px">Everything you need to know before buying.</div>
    <div class="faq-list">
      <div class="faq-item">
        <div class="faq-q">Which stocks are supported?</div>
        <div class="faq-a">Any NSE-listed equity. Just use the NSE ticker symbol &mdash; RELIANCE, INFY, HDFCBANK, TATAMOTORS, etc. If the stock trades on NSE, you can generate a report for it.</div>
      </div>
      <div class="faq-item">
        <div class="faq-q">How long does it take to receive the report?</div>
        <div class="faq-a">Typically 15&ndash;45 seconds after payment confirmation. The pipeline fetches live data, runs AI analysis, and builds the HTML report in parallel. Deep reports with a candlestick chart may take up to 60 seconds.</div>
      </div>
      <div class="faq-item">
        <div class="faq-q">What format is the report delivered in?</div>
        <div class="faq-a">A single self-contained HTML file sent as a Telegram document. Open it in any browser &mdash; no internet connection needed to view it, and all charts are embedded as base64 images.</div>
      </div>
      <div class="faq-item">
        <div class="faq-q">What payment methods are accepted?</div>
        <div class="faq-a">UPI, credit/debit cards, net banking, and wallets &mdash; via Razorpay. Payments are processed securely by Razorpay; Market Daak never sees your card details.</div>
      </div>
      <div class="faq-item">
        <div class="faq-q">What if I don't receive my report?</div>
        <div class="faq-a">If report generation fails for any reason, your payment is automatically refunded via Razorpay within 5&ndash;7 business days. You'll get a Telegram notification immediately.</div>
      </div>
      <div class="faq-item">
        <div class="faq-q">Is this SEBI-registered investment advice?</div>
        <div class="faq-a">No. Market Daak is not a SEBI-registered Investment Adviser or Research Analyst. Reports are generated from publicly available data for educational and informational purposes only. Always consult a SEBI-registered professional before making investment decisions.</div>
      </div>
      <div class="faq-item">
        <div class="faq-q">How recent is the data?</div>
        <div class="faq-a">Price and technical data is fetched live from Zerodha Kite at the time of your request. Fundamental data (financials, shareholding) is updated once per day from Screener.in and Tickertape. News headlines are from the last 24&ndash;48 hours.</div>
      </div>
    </div>
  </div>
</section>

<!-- ── Footer ── -->
<footer class="footer">
  <div class="footer-logo">{FOOTER_LOGO_TAG}</div>
  <div class="footer-top">Market Daak &nbsp;&bull;&nbsp; marketdaak.in</div>
  <div>NSE stock reports via Telegram &nbsp;&bull;&nbsp; Data powered by Zerodha Kite, Screener.in, yfinance</div>
  <div style="margin-top:8px">
    &#9888; NOT investment advice &nbsp;&bull;&nbsp; Not SEBI registered &nbsp;&bull;&nbsp;
    <a href="https://t.me/MarketDaakBot" target="_blank">@MarketDaakBot</a>
  </div>
</footer>

</body>
</html>"""


def landing_page_html() -> str:
    icon_b64    = image_base64("Logo.png")
    textlogo_b64 = image_base64("text-logo.png")

    logo_icon_tag = (
        f'<img src="data:image/png;base64,{icon_b64}" alt="Market Daak">'
        if icon_b64 else '<span style="font-weight:900;color:var(--gold)">MD</span>'
    )
    text_logo_tag = (
        f'<div class="hero-logo"><img src="data:image/png;base64,{textlogo_b64}" alt="Market Daak" style="max-height:80px;width:auto"></div>'
        if textlogo_b64 else ""
    )
    footer_logo_tag = (
        f'<img src="data:image/png;base64,{icon_b64}" alt="Market Daak">'
        if icon_b64 else ""
    )

    return (
        _TEMPLATE
        .replace("{LOGO_ICON_TAG}", logo_icon_tag)
        .replace("{TEXT_LOGO_TAG}", text_logo_tag)
        .replace("{FOOTER_LOGO_TAG}", footer_logo_tag)
    )

"""
Landing page HTML — served at GET / on the Railway web service.
Financial literacy theme with full multilingual support (11 languages).
"""

import json

from app.page_translations import _PAGE_T
from app.glossary_translations import get_glossary_t

# ── Translations (hero + page-wide — merged in landing_page_html) ─────────────

_TRANSLATIONS = {
    "english": {
        "badge":    "Financial Literacy • Smart Investing",
        "h1a":      "NSE Stock Reports.",
        "h1b":      "Understand Every Number.",
        "sub":      "We break down technicals, fundamentals, F&O data, and AI analysis into plain language — so every Indian investor can make sense of the market.",
        "cta":      "Open Telegram Bot",
        "note":     "From ₹49 per report • No subscription • Pay per report",
        "learn":    "Learn as you read — every report section explains what the numbers mean for you.",
    },
    "hindi": {
        "badge":    "वित्तीय साक्षरता • स्मार्ट निवेश",
        "h1a":      "NSE स्टॉक रिपोर्ट।",
        "h1b":      "हर संख्या समझें।",
        "sub":      "हम तकनीकी, मूल, F&O डेटा और AI विश्लेषण को सरल भाषा में समझाते हैं — ताकि हर भारतीय निवेशक बाज़ार को समझ सके।",
        "cta":      "टेलीग्राम बॉट खोलें",
        "note":     "₹49 प्रति रिपोर्ट से • कोई सदस्यता नहीं • प्रति रिपोर्ट भुगतान",
        "learn":    "पढ़ते हुए सीखें — हर सेक्शन बताता है कि संख्याओं का आपके लिए क्या मतलब है।",
    },
    "tamil": {
        "badge":    "நிதி கல்வியறிவு • சிறந்த முதலீடு",
        "h1a":      "NSE பங்கு அறிக்கைகள்.",
        "h1b":      "ஒவ்வொரு எண்ணையும் புரிந்துகொள்ளுங்கள்.",
        "sub":      "தொழில்நுட்ப, அடிப்படை, F&O தரவு மற்றும் AI பகுப்பாய்வை எளிய மொழியில் விளக்குகிறோம் — இந்திய முதலீட்டாளர்கள் சந்தையை புரிந்துகொள்ள.",
        "cta":      "டெலிகிராம் போட்டை திறக்கவும்",
        "note":     "₹49 அறிக்கையிலிருந்து • சந்தா இல்லை • அறிக்கைக்கு பணம் செலுத்துங்கள்",
        "learn":    "படிக்கும்போது கற்றுக்கொள்ளுங்கள் — ஒவ்வொரு பிரிவும் எண்கள் உங்களுக்கு என்ன அர்த்தம் என்று விளக்குகிறது.",
    },
    "telugu": {
        "badge":    "ఆర్థిక అక్షరాస్యత • స్మార్ట్ పెట్టుబడి",
        "h1a":      "NSE స్టాక్ రిపోర్ట్‌లు.",
        "h1b":      "ప్రతి సంఖ్యను అర్థం చేసుకోండి.",
        "sub":      "మేము సాంకేతిక, ఫండమెంటల్, F&O డేటా మరియు AI విశ్లేషణను సరళమైన భాషలో వివరిస్తాము — ప్రతి భారతీయ పెట్టుబడిదారుడు మార్కెట్‌ను అర్థం చేసుకునేందుకు.",
        "cta":      "టెలిగ్రామ్ బాట్ తెరవండి",
        "note":     "₹49 నుండి రిపోర్ట్‌కు • సభ్యత్వం లేదు • రిపోర్ట్‌కు చెల్లించండి",
        "learn":    "చదువుతూ నేర్చుకోండి — ప్రతి విభాగం సంఖ్యలు మీకు ఏమి అర్థమవుతాయో వివరిస్తుంది.",
    },
    "kannada": {
        "badge":    "ಆರ್ಥಿಕ ಸಾಕ್ಷರತೆ • ಸ್ಮಾರ್ಟ್ ಹೂಡಿಕೆ",
        "h1a":      "NSE ಸ್ಟಾಕ್ ವರದಿಗಳು.",
        "h1b":      "ಪ್ರತಿ ಸಂಖ್ಯೆಯನ್ನು ಅರ್ಥಮಾಡಿಕೊಳ್ಳಿ.",
        "sub":      "ತಾಂತ್ರಿಕ, ಮೂಲಭೂತ, F&O ಡೇಟಾ ಮತ್ತು AI ವಿಶ್ಲೇಷಣೆಯನ್ನು ಸರಳ ಭಾಷೆಯಲ್ಲಿ ವಿವರಿಸುತ್ತೇವೆ — ಪ್ರತಿ ಭಾರತೀಯ ಹೂಡಿಕೆದಾರರಿಗೆ ಮಾರುಕಟ್ಟೆ ಅರ್ಥಮಾಡಿಕೊಳ್ಳಲು.",
        "cta":      "ಟೆಲಿಗ್ರಾಮ್ ಬಾಟ್ ತೆರೆಯಿರಿ",
        "note":     "₹49 ರಿಂದ ವರದಿಗೆ • ಚಂದಾ ಇಲ್ಲ • ವರದಿಗೆ ಪಾವತಿಸಿ",
        "learn":    "ಓದುತ್ತಾ ಕಲಿಯಿರಿ — ಪ್ರತಿ ವಿಭಾಗವು ಸಂಖ್ಯೆಗಳು ನಿಮಗೆ ಏನು ಅರ್ಥ ಎಂದು ವಿವರಿಸುತ್ತದೆ.",
    },
    "malayalam": {
        "badge":    "സാമ്പത്തിക സാക്ഷരത • സ്മാർട്ട് നിക്ഷേപം",
        "h1a":      "NSE സ്റ്റോക്ക് റിപ്പോർട്ടുകൾ.",
        "h1b":      "ഓരോ സംഖ്യയും മനസ്സിലാക്കൂ.",
        "sub":      "സാങ്കേതിക, ഫണ്ടമെന്റൽ, F&O ഡാറ്റ, AI വിശകലനം ലളിതമായ ഭാഷയിൽ വിശദീകരിക്കുന്നു — ഓരോ ഇന്ത്യൻ നിക്ഷേപകനും വിപണി മനസ്സിലാക്കാൻ.",
        "cta":      "ടെലിഗ്രാം ബോട്ട് തുറക്കുക",
        "note":     "₹49 മുതൽ റിപ്പോർട്ടിന് • സബ്സ്ക്രിപ്ഷൻ ഇല്ല • റിപ്പോർട്ടിന് പണം നൽകുക",
        "learn":    "വായിക്കുമ്പോൾ പഠിക്കൂ — ഓരോ വിഭാഗവും സംഖ്യകൾ നിങ്ങൾക്ക് എന്തർഥം വഹിക്കുന്നുവെന്ന് വിശദീകരിക്കുന്നു.",
    },
    "marathi": {
        "badge":    "आर्थिक साक्षरता • स्मार्ट गुंतवणूक",
        "h1a":      "NSE स्टॉक अहवाल.",
        "h1b":      "प्रत्येक संख्या समजून घ्या.",
        "sub":      "तांत्रिक, मूलभूत, F&O डेटा आणि AI विश्लेषण सोप्या भाषेत सांगतो — प्रत्येक भारतीय गुंतवणूकदाराला बाजार समजण्यासाठी.",
        "cta":      "टेलीग्राम बॉट उघडा",
        "note":     "₹49 प्रति अहवालापासून • सदस्यता नाही • प्रति अहवाल पैसे द्या",
        "learn":    "वाचताना शिका — प्रत्येक विभाग संख्यांचा तुमच्यासाठी अर्थ काय हे सांगतो.",
    },
    "gujarati": {
        "badge":    "નાણાકીય સાક્ષરતા • સ્માર્ટ રોકાણ",
        "h1a":      "NSE સ્ટૉક રિપોર્ટ.",
        "h1b":      "દરેક સંખ્યા સમજો.",
        "sub":      "ટેકનિકલ, ફંડામેન્ટલ, F&O ડેટા અને AI વિશ્લેષણ સરળ ભાષામાં સમજાવીએ છીએ — દરેક ભારતીય રોકાણકારને બજાર સમજવા માટે.",
        "cta":      "ટેલિગ્રામ બૉટ ખોલો",
        "note":     "₹49 પ્રતિ રિપોર્ટથી • કોઈ સભ્યપદ નહીં • પ્રતિ રિપોર્ટ ચૂકવો",
        "learn":    "વાંચતા વાંચતા શીખો — દરેક વિભાગ સમજાવે છે કે સંખ્યાઓ તમારા માટે શું અર્થ ધરાવે છે.",
    },
    "bengali": {
        "badge":    "আর্থিক সাক্ষরতা • স্মার্ট বিনিয়োগ",
        "h1a":      "NSE স্টক রিপোর্ট।",
        "h1b":      "প্রতিটি সংখ্যা বুঝুন।",
        "sub":      "প্রযুক্তিগত, মৌলিক, F&O ডেটা এবং AI বিশ্লেষণ সহজ ভাষায় ব্যাখ্যা করি — প্রতিটি ভারতীয় বিনিয়োগকারীর জন্য বাজার বোঝার সুযোগ।",
        "cta":      "টেলিগ্রাম বট খুলুন",
        "note":     "₹49 প্রতি রিপোর্ট থেকে • কোনো সাবস্ক্রিপশন নেই • প্রতি রিপোর্টে পেমেন্ট",
        "learn":    "পড়তে পড়তে শিখুন — প্রতিটি বিভাগ ব্যাখ্যা করে সংখ্যাগুলো আপনার জন্য কী অর্থ বহন করে।",
    },
    "punjabi": {
        "badge":    "ਵਿੱਤੀ ਸਾਖਰਤਾ • ਸਮਾਰਟ ਨਿਵੇਸ਼",
        "h1a":      "NSE ਸਟਾਕ ਰਿਪੋਰਟਾਂ।",
        "h1b":      "ਹਰ ਅੰਕੜਾ ਸਮਝੋ।",
        "sub":      "ਅਸੀਂ ਤਕਨੀਕੀ, ਮੂਲ, F&O ਡੇਟਾ ਅਤੇ AI ਵਿਸ਼ਲੇਸ਼ਣ ਨੂੰ ਸਰਲ ਭਾਸ਼ਾ ਵਿੱਚ ਸਮਝਾਉਂਦੇ ਹਾਂ — ਹਰ ਭਾਰਤੀ ਨਿਵੇਸ਼ਕ ਲਈ ਬਾਜ਼ਾਰ ਸਮਝਣ ਵਾਸਤੇ।",
        "cta":      "ਟੈਲੀਗ੍ਰਾਮ ਬੋਟ ਖੋਲ੍ਹੋ",
        "note":     "₹49 ਪ੍ਰਤੀ ਰਿਪੋਰਟ ਤੋਂ • ਕੋਈ ਸਬਸਕ੍ਰਿਪਸ਼ਨ ਨਹੀਂ • ਪ੍ਰਤੀ ਰਿਪੋਰਟ ਭੁਗਤਾਨ",
        "learn":    "ਪੜ੍ਹਦੇ ਹੋਏ ਸਿੱਖੋ — ਹਰ ਭਾਗ ਦੱਸਦਾ ਹੈ ਕਿ ਅੰਕੜਿਆਂ ਦਾ ਤੁਹਾਡੇ ਲਈ ਕੀ ਅਰਥ ਹੈ।",
    },
    "odia": {
        "badge":    "ଆର୍ଥିକ ସାକ୍ଷରତା • ସ୍ମାର୍ଟ ନିବେଶ",
        "h1a":      "NSE ଷ୍ଟକ ରିପୋର୍ଟ।",
        "h1b":      "ପ୍ରତ୍ୟେକ ସଂଖ୍ୟା ବୁଝନ୍ତୁ।",
        "sub":      "ଆମେ ବୈଷୟିକ, ମୌଳିକ, F&O ଡେଟା ଏବଂ AI ବିଶ୍ଳେଷଣକୁ ସରଳ ଭାଷାରେ ବ୍ୟାଖ୍ୟା କରୁ — ପ୍ରତ୍ୟେକ ଭାରତୀୟ ନିବେଶକ ବଜାର ବୁଝିବାପାଇଁ।",
        "cta":      "ଟେଲିଗ୍ରାମ ବଟ ଖୋଲନ୍ତୁ",
        "note":     "₹49 ରୁ ରିପୋର୍ଟ ପ୍ରତି • କୌଣସି ସଦସ୍ୟତା ନାହିଁ • ରିପୋର୍ଟ ପ୍ରତି ଦେୟ",
        "learn":    "ପଢ଼ୁ ପଢ଼ୁ ଶିଖନ୍ତୁ — ପ୍ରତ୍ୟେକ ବିଭାଗ ବ୍ୟାଖ୍ୟା କରେ ଯେ ସଂଖ୍ୟାଗୁଡ଼ିକ ଆପଣଙ୍କ ପାଇଁ କ'ଣ ଅର୍ଥ ରଖେ।",
    },
}

_LANG_BUTTONS = [
    ("english",   "EN",  "English"),
    ("hindi",     "हि",  "हिन्दी"),
    ("tamil",     "த",   "தமிழ்"),
    ("telugu",    "తె",  "తెలుగు"),
    ("kannada",   "ಕ",   "ಕನ್ನಡ"),
    ("malayalam", "മ",   "മലയാളം"),
    ("marathi",   "म",   "मराठी"),
    ("gujarati",  "ગ",   "ગુજરાતી"),
    ("bengali",   "ব",   "বাংলা"),
    ("punjabi",   "ਪ",   "ਪੰਜਾਬੀ"),
    ("odia",      "ଓ",   "ଓଡ଼ିଆ"),
]

# ── Glossary terms ────────────────────────────────────────────────────────────

_GLOSSARY = [
    # Technical
    {"cat": "Technical", "cat_color": "#0891b2", "key": "rsi",
     "abbr": "RSI", "name": "Relative Strength Index",
     "body": "A momentum indicator (0–100) that shows whether a stock is overbought or oversold. Above 70 means the stock has risen fast and may cool down. Below 30 means it has fallen sharply and may bounce.",
     "watch": "RSI crossing 50 upward signals growing buying momentum."},
    {"cat": "Technical", "cat_color": "#0891b2", "key": "macd",
     "abbr": "MACD", "name": "Moving Average Convergence Divergence",
     "body": "Tracks the relationship between two moving averages (12-day and 26-day EMA). When the MACD line crosses above the signal line, it's a bullish sign. When it crosses below, it's bearish.",
     "watch": "A MACD histogram turning green after being red signals a potential trend reversal."},
    {"cat": "Technical", "cat_color": "#0891b2", "key": "ma",
     "abbr": "MA", "name": "Moving Average (MA20 / MA50)",
     "body": "The average closing price over the last 20 or 50 days. When the current price is above both MAs and MA20 is above MA50, the stock is in a strong uptrend. The reverse signals a downtrend.",
     "watch": "Price bouncing off MA50 from above is often a healthy pullback — a potential entry point."},
    {"cat": "Technical", "cat_color": "#0891b2", "key": "adx",
     "abbr": "ADX", "name": "Average Directional Index",
     "body": "Measures the strength of a trend — not its direction. ADX above 25 means a strong trend is in place. Below 20 means the stock is ranging (no clear direction). A rising ADX means the trend is strengthening.",
     "watch": "High RSI + high ADX = strong directional move, not just noise."},
    {"cat": "Technical", "cat_color": "#0891b2", "key": "atr",
     "abbr": "ATR", "name": "Average True Range",
     "body": "Measures how much a stock moves on average each day. A high ATR means high volatility — bigger daily swings. Used to size stop-losses: a tighter stop doesn't make sense on a high-ATR stock.",
     "watch": "Set stop-loss at 1–1.5× ATR below entry to give the trade room to breathe."},
    {"cat": "Technical", "cat_color": "#0891b2", "key": "sr",
     "abbr": "S/R", "name": "Support &amp; Resistance",
     "body": "Support is a price level where the stock has repeatedly found buyers (floor). Resistance is where sellers repeatedly appear (ceiling). When a resistance is broken, it often becomes the new support.",
     "watch": "A stock breaking resistance with high volume is a strong bullish signal."},
    # Fundamental
    {"cat": "Fundamental", "cat_color": "#27ae60", "key": "pe",
     "abbr": "P/E", "name": "Price-to-Earnings Ratio",
     "body": "How many rupees you pay for every ₹1 of the company's annual earnings. A P/E of 20 means you pay ₹20 for ₹1 of profit. Compare it to the sector average — below sector P/E can mean undervalued, above can mean overvalued.",
     "watch": "A falling P/E while earnings grow is a classic value opportunity."},
    {"cat": "Fundamental", "cat_color": "#27ae60", "key": "roe",
     "abbr": "ROE", "name": "Return on Equity",
     "body": "How efficiently a company generates profit from shareholders' money. ROE of 20% means the company earns ₹20 for every ₹100 of equity. Above 15% is generally considered good for Indian companies.",
     "watch": "Consistently high ROE (15%+) with low debt is a quality business indicator."},
    {"cat": "Fundamental", "cat_color": "#27ae60", "key": "roce",
     "abbr": "ROCE", "name": "Return on Capital Employed",
     "body": "Similar to ROE but uses total capital (equity + debt). Shows how well the company uses all the money it has — including borrowed money. A good company should have ROCE above its borrowing cost.",
     "watch": "ROCE consistently above 15% suggests the business creates real value."},
    {"cat": "Fundamental", "cat_color": "#27ae60", "key": "de",
     "abbr": "D/E", "name": "Debt-to-Equity Ratio",
     "body": "How much debt the company carries relative to its own money. D/E of 1.0 means equal debt and equity. High D/E (above 2) can be risky — interest payments eat into profits, especially if earnings fall.",
     "watch": "D/E rising over several quarters while profits are flat is a red flag."},
    {"cat": "Fundamental", "cat_color": "#27ae60", "key": "eps",
     "abbr": "EPS", "name": "Earnings Per Share",
     "body": "The company's net profit divided by the total number of shares. Growing EPS quarter-over-quarter means the company is becoming more profitable. Dividing the stock price by EPS gives you the P/E ratio.",
     "watch": "EPS growing faster than revenue means margins are expanding — a quality signal."},
    {"cat": "Fundamental", "cat_color": "#27ae60", "key": "mcap",
     "abbr": "Mkt Cap", "name": "Market Capitalisation",
     "body": "The total market value of a company's shares (stock price × total shares). Large cap (₹20,000 Cr+) = stable. Mid cap (₹5,000–20,000 Cr) = growth potential. Small cap (below ₹5,000 Cr) = higher risk and reward.",
     "watch": "The same P/E means different things for a large-cap vs a small-cap stock."},
    # F&O
    {"cat": "F&O", "cat_color": "#e67e22", "key": "pcr",
     "abbr": "PCR", "name": "Put-Call Ratio",
     "body": "The ratio of Put options traded to Call options traded. PCR above 1 means more traders are buying Puts (hedging against a fall) — can signal bearish sentiment OR extreme pessimism that often precedes a bounce. PCR below 0.7 can signal complacency.",
     "watch": "PCR above 1.5 is often a contrarian bullish signal — extreme fear can mean the worst is priced in."},
    {"cat": "F&O", "cat_color": "#e67e22", "key": "oi",
     "abbr": "OI", "name": "Open Interest",
     "body": "The total number of outstanding (unsettled) options or futures contracts. Rising OI with rising price = new money entering on the long side (bullish). Rising OI with falling price = new short positions (bearish).",
     "watch": "High OI at a specific strike price acts like a magnet — price tends to gravitate toward it near expiry."},
    {"cat": "F&O", "cat_color": "#e67e22", "key": "maxpain",
     "abbr": "Max Pain", "name": "Max Pain Price",
     "body": "The price at which the maximum number of options contracts (both Puts and Calls) expire worthless — causing the most financial pain to option buyers. Historically, prices tend to drift toward max pain as expiry approaches.",
     "watch": "If CMP is far above max pain, expect selling pressure as expiry nears (and vice versa)."},
    # Ownership
    {"cat": "Ownership", "cat_color": "#7c3aed", "key": "fii",
     "abbr": "FII", "name": "Foreign Institutional Investors",
     "body": "Large foreign funds (pension funds, hedge funds, mutual funds) investing in Indian markets. FII buying usually signals confidence in India's economy. Sustained FII outflows can put downward pressure on the market.",
     "watch": "Rising FII holding in a stock, combined with rising price, is a strong institutional conviction signal."},
    {"cat": "Ownership", "cat_color": "#7c3aed", "key": "dii",
     "abbr": "DII", "name": "Domestic Institutional Investors",
     "body": "Indian institutions — mutual funds, insurance companies, banks — investing in the market. DIIs often buy when FIIs sell, acting as a domestic stabiliser. Sustained DII buying in a dip can mean Indian funds see value.",
     "watch": "FII selling + DII buying = institutions disagree on short-term outlook. Often a neutral or accumulation phase."},
    {"cat": "Ownership", "cat_color": "#7c3aed", "key": "promoter",
     "abbr": "Promoter", "name": "Promoter Holding",
     "body": "The percentage of shares held by the founders and controlling family/group. High promoter holding (60%+) can mean strong founder conviction. Falling promoter holding (pledging or selling shares) can be a warning sign.",
     "watch": "Promoter pledging shares as collateral for loans is a significant risk — watch for this in corporate events."},
    {"cat": "Ownership", "cat_color": "#7c3aed", "key": "mf",
     "abbr": "MF", "name": "Mutual Fund Holding",
     "body": "The percentage of a company's shares held by Indian mutual funds. Rising MF holding means professional Indian fund managers are accumulating. A stock in many mutual fund portfolios has wide institutional sponsorship.",
     "watch": "Large MF entry into a small-cap stock often marks the start of a multi-year re-rating."},
    {"cat": "Valuation", "cat_color": "#0a2463", "key": "dcf",
     "abbr": "DCF", "name": "Discounted Cash Flow",
     "body": "A valuation method that estimates a stock's intrinsic value by forecasting future cash flows and discounting them to today's value. It answers: 'What is this company worth today if we account for all its future profits?'",
     "watch": "If DCF value > CMP, the stock may be undervalued. If CMP >> DCF value, it's priced for perfection."},
    {"cat": "Valuation", "cat_color": "#0a2463", "key": "whl52",
     "abbr": "52W H/L", "name": "52-Week High / Low",
     "body": "The highest and lowest price a stock has traded at in the past year. Stocks near their 52W high are in strong momentum. Stocks near 52W lows may be value plays or value traps — fundamentals determine which.",
     "watch": "Breaking above a 52W high with volume is one of the most reliable breakout signals."},
]


# ── HTML template ─────────────────────────────────────────────────────────────

def _build_multilingual_hero(t: dict) -> str:
    """Build hero inner HTML for one language."""
    return (
        f'<div class="hero-badge">{t["badge"]}</div>'
        f'<h1>{t["h1a"]}<br><span>{t["h1b"]}</span></h1>'
        f'<p class="hero-sub">{t["sub"]}</p>'
        f'<div class="cta-row">'
        f'<a class="btn btn-primary" href="https://t.me/MarketDakBot" target="_blank">&#9992; {t["cta"]}</a>'
        f'<a class="btn btn-secondary" href="#pricing">₹49 – ₹99 &#8595;</a>'
        f'</div>'
        f'<div class="hero-note">{t["note"]}</div>'
        f'<div class="hero-learn">{t["learn"]}</div>'
    )


def _build_glossary() -> str:
    cats = {}
    for term in _GLOSSARY:
        cats.setdefault(term["cat"], []).append(term)

    tab_ids   = [cat.lower().replace(" ", "-").replace("&", "") for cat in cats]
    first     = True

    tabs_html = ""
    for (cat, terms), tid in zip(cats.items(), tab_ids):
        active = " active" if first else ""
        tabs_html += (
            f'<button class="gloss-tab{active}" '
            f'onclick="glossTab(\'{tid}\')" id="gtab-{tid}">{cat}</button>'
        )
        first = False

    panels_html = ""
    first = True
    for (cat, terms), tid in zip(cats.items(), tab_ids):
        active = " active" if first else ""
        color = terms[0]["cat_color"]
        cards = ""
        for t in terms:
            k = t["key"]
            cards += (
                f'<div class="gloss-card">'
                f'<div class="gloss-header">'
                f'<span class="gloss-abbr" style="background:{color}15;color:{color};border-color:{color}40">{t["abbr"]}</span>'
                f'<span class="gloss-name">{t["name"]}</span>'
                f'</div>'
                f'<p class="gloss-body" data-i18n="g_{k}_b">{t["body"]}</p>'
                f'<div class="gloss-watch" data-i18n="g_{k}_w">&#128270; <strong>What to watch:</strong> {t["watch"]}</div>'
                f'</div>'
            )
        panels_html += f'<div class="gloss-panel{active}" id="gpanel-{tid}">{cards}</div>'
        first = False

    js = """<script>
function glossTab(id){
  document.querySelectorAll('.gloss-tab').forEach(function(b){b.classList.remove('active')});
  document.querySelectorAll('.gloss-panel').forEach(function(p){p.classList.remove('active')});
  document.getElementById('gtab-'+id).classList.add('active');
  document.getElementById('gpanel-'+id).classList.add('active');
}
</script>"""

    return (
        f'<div class="gloss-tabs">{tabs_html}</div>'
        f'{panels_html}'
        f'{js}'
    )


def landing_page_html() -> str:
    from app.report.helpers import image_base64

    icon_b64 = image_base64("Logo.png")
    logo_icon = (
        f'<img src="data:image/png;base64,{icon_b64}" alt="MD" style="height:32px;width:auto">'
        if icon_b64 else '<strong style="color:var(--gold)">MD</strong>'
    )
    text_logo = ""
    footer_logo = (
        f'<img src="data:image/png;base64,{icon_b64}" alt="MD" style="height:36px;width:auto;opacity:.7">'
        if icon_b64 else ""
    )

    # Build language switcher buttons
    lang_btns = "".join(
        f'<button class="lang-btn{"  lang-active" if lang == "english" else ""}" '
        f'data-lang="{lang}" onclick="setLang(\'{lang}\')" title="{native}">{label}</button>'
        for lang, label, native in _LANG_BUTTONS
    )

    # Build multilingual hero blocks
    hero_parts = []
    for lang, t in _TRANSLATIONS.items():
        hidden = "" if lang == "english" else ' style="display:none"'
        hero_parts.append(
            f'<div class="hero-content" data-lang="{lang}"{hidden}>'
            f'{_build_multilingual_hero(t)}</div>'
        )
    hero_blocks = "".join(hero_parts)

    glossary_cards = _build_glossary()

    # Merge hero + page translations for JS injection
    all_trans: dict = {}
    for lang, hero_t in _TRANSLATIONS.items():
        all_trans[lang] = {**hero_t, **_PAGE_T.get(lang, _PAGE_T["english"]), **get_glossary_t(lang)}
    js_trans_json = json.dumps(all_trans, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Market Dak — NSE Stock Reports on Telegram</title>
<meta name="description" content="Instant NSE stock analysis reports in plain language. Learn as you invest. From ₹49.">
<style>
  :root {{
    --navy:  #0a2463;
    --navy2: #1a3a8f;
    --gold:  #f4a623;
    --green: #27ae60;
    --red:   #e74c3c;
    --orange:#e67e22;
    --teal:  #0891b2;
    --purple:#7c3aed;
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
    padding:0 16px;height:56px;display:flex;align-items:center;gap:12px
  }}
  .topnav-logo{{display:flex;align-items:center;gap:10px;color:#fff;font-weight:800;font-size:15px;letter-spacing:-.3px;flex-shrink:0}}
  .topnav-logo img{{height:30px;width:auto;display:block}}
  .lang-switcher{{display:flex;gap:4px;flex-wrap:nowrap;overflow-x:auto;flex:1;scrollbar-width:none}}
  .lang-switcher::-webkit-scrollbar{{display:none}}
  .lang-btn{{
    border:none;cursor:pointer;padding:4px 9px;border-radius:20px;
    font-size:12px;font-weight:600;background:rgba(255,255,255,.1);
    color:rgba(255,255,255,.75);white-space:nowrap;transition:background .15s,color .15s;flex-shrink:0
  }}
  .lang-btn:hover{{background:rgba(255,255,255,.2);color:#fff}}
  .lang-active{{background:var(--gold) !important;color:var(--navy) !important;font-weight:800}}
  .topnav-sample{{
    padding:7px 14px;border-radius:30px;border:1px solid rgba(255,255,255,.3);
    color:#fff;font-size:12px;font-weight:600;white-space:nowrap;flex-shrink:0;text-decoration:none
  }}
  .topnav-sample:hover{{background:rgba(255,255,255,.15)}}
  .topnav-cta{{
    padding:7px 16px;border-radius:30px;background:var(--gold);
    color:var(--navy);font-size:12px;font-weight:700;white-space:nowrap;flex-shrink:0
  }}
  .topnav-cta:hover{{opacity:.88}}

  /* ── Hero ── */
  .hero{{
    background:linear-gradient(135deg,var(--navy) 0%,var(--navy2) 100%);
    color:#fff;padding:64px 24px 72px;text-align:center;position:relative;overflow:hidden
  }}
  .hero::before{{
    content:'';position:absolute;inset:0;
    background:repeating-linear-gradient(45deg,transparent,transparent 60px,rgba(255,255,255,.015) 60px,rgba(255,255,255,.015) 120px)
  }}
  .hero-inner{{position:relative;max-width:720px;margin:0 auto}}
  .hero-logo{{margin-bottom:20px}}
  .hero-badge{{
    display:inline-block;padding:4px 14px;border-radius:20px;
    background:rgba(244,166,35,.18);border:1px solid rgba(244,166,35,.4);
    color:var(--gold);font-size:12px;font-weight:700;letter-spacing:1px;
    text-transform:uppercase;margin-bottom:20px
  }}
  .hero h1{{font-size:clamp(26px,5vw,44px);font-weight:800;line-height:1.15;margin-bottom:18px}}
  .hero h1 span{{color:var(--gold)}}
  .hero-sub{{font-size:clamp(14px,2vw,17px);color:rgba(255,255,255,.72);max-width:580px;margin:0 auto 32px}}
  .cta-row{{display:flex;gap:14px;justify-content:center;flex-wrap:wrap}}
  .btn{{
    display:inline-flex;align-items:center;gap:8px;
    padding:13px 26px;border-radius:40px;font-size:14px;font-weight:700;
    cursor:pointer;transition:transform .15s,box-shadow .15s
  }}
  .btn:hover{{transform:translateY(-2px);box-shadow:0 8px 24px rgba(0,0,0,.2)}}
  .btn-primary{{background:var(--gold);color:var(--navy)}}
  .btn-secondary{{background:rgba(255,255,255,.12);color:#fff;border:1px solid rgba(255,255,255,.3)}}
  .hero-note{{margin-top:24px;font-size:12px;color:rgba(255,255,255,.4)}}
  .hero-learn{{
    margin-top:16px;font-size:13px;color:rgba(255,255,255,.6);
    background:rgba(255,255,255,.07);border-radius:8px;padding:10px 16px;
    display:inline-block
  }}

  /* ── Container ── */
  .container{{max-width:960px;margin:0 auto;padding:0 24px}}

  /* ── Section headings ── */
  .section-label{{font-size:11px;font-weight:700;color:var(--gold);letter-spacing:2px;text-transform:uppercase;text-align:center;margin-bottom:8px}}
  .section-title{{font-size:clamp(20px,3vw,30px);font-weight:800;color:var(--navy);text-align:center;margin-bottom:8px}}
  .section-sub{{font-size:14px;color:var(--muted);text-align:center;margin-bottom:44px}}

  /* ── How it works ── */
  .how{{padding:72px 0 60px}}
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
  .tier-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;max-width:1100px;margin:0 auto}}
  .tier-card{{
    border-radius:var(--r);border:2px solid var(--border);
    padding:22px 18px;position:relative;background:#fff;transition:border-color .2s,box-shadow .2s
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

  /* ── Sample Reports ── */
  .samples{{padding:72px 0;background:#fff}}
  .sample-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;max-width:1100px;margin:32px auto 0}}
  .sample-card{{
    display:block;text-decoration:none;color:inherit;
    background:#fff;border:2px solid #e8edf5;border-radius:var(--r);
    padding:32px 28px;transition:box-shadow .2s,border-color .2s;position:relative;overflow:hidden
  }}
  .sample-card:hover{{box-shadow:0 8px 32px rgba(10,36,99,.12);border-color:var(--navy)}}
  .sample-card--deep{{border-color:#e8d5a0}}
  .sample-card--deep:hover{{border-color:var(--gold);box-shadow:0 8px 32px rgba(244,166,35,.18)}}
  .sample-badge{{
    display:inline-block;font-size:11px;font-weight:800;letter-spacing:1px;text-transform:uppercase;
    background:var(--navy);color:#fff;border-radius:20px;padding:4px 12px;margin-bottom:16px
  }}
  .sample-badge--deep{{background:var(--gold);color:#fff}}
  .sample-ticker{{font-size:28px;font-weight:800;color:var(--navy);margin-bottom:4px}}
  .sample-price{{font-size:22px;font-weight:700;color:var(--gold);margin-bottom:20px}}
  .sample-includes{{display:flex;flex-direction:column;gap:8px;margin-bottom:24px}}
  .sample-includes div{{font-size:14px;color:#444;display:flex;align-items:center;gap:6px}}
  .sample-cta{{
    font-size:14px;font-weight:700;color:var(--navy);
    border-top:1px solid #e8edf5;padding-top:16px;margin-top:4px
  }}
  .sample-card--deep .sample-cta{{color:#b8861a}}

  /* ── Glossary tabs ── */
  .glossary{{padding:72px 0;background:var(--light)}}
  .gloss-tabs{{display:flex;gap:8px;flex-wrap:wrap;justify-content:center;margin-bottom:32px}}
  .gloss-tab{{
    padding:8px 20px;border-radius:24px;border:2px solid var(--border);
    background:#fff;font-size:13px;font-weight:700;cursor:pointer;
    color:var(--muted);transition:all .15s
  }}
  .gloss-tab:hover{{border-color:var(--navy);color:var(--navy)}}
  .gloss-tab.active{{border-color:var(--navy);background:var(--navy);color:#fff}}
  .gloss-panel{{display:none}}
  .gloss-panel.active{{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}}
  .gloss-card{{
    background:#fff;border-radius:10px;
    box-shadow:0 2px 12px rgba(10,36,99,.07);padding:16px
  }}
  .gloss-header{{display:flex;align-items:center;gap:10px;margin-bottom:8px}}
  .gloss-abbr{{
    padding:3px 10px;border-radius:6px;border:1px solid;
    font-size:11px;font-weight:800;letter-spacing:.5px;white-space:nowrap;flex-shrink:0
  }}
  .gloss-name{{font-size:13px;font-weight:700;color:var(--navy)}}
  .gloss-body{{font-size:12px;color:var(--muted);line-height:1.7;margin-bottom:8px}}
  .gloss-watch{{
    font-size:11px;color:var(--dark);background:var(--light);
    border-radius:6px;padding:6px 10px;line-height:1.5
  }}
  @media(max-width:640px){{.gloss-panel.active{{grid-template-columns:1fr}}}}

  /* ── Languages ── */
  .lang-strip{{padding:48px 0;background:linear-gradient(135deg,var(--navy),var(--navy2));color:#fff}}
  .lang-strip .section-title{{color:#fff}}
  .lang-strip .section-sub{{color:rgba(255,255,255,.6)}}
  .lang-chips{{display:flex;flex-wrap:wrap;gap:10px;justify-content:center;margin-top:8px}}
  .lang-chip{{
    padding:6px 16px;border-radius:20px;font-size:13px;font-weight:600;
    background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.25);color:#fff
  }}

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
  .footer-top{{margin-bottom:8px;font-size:14px;font-weight:600;color:rgba(255,255,255,.8)}}

  /* ── Disclaimer banner ── */
  .disclaimer-bar{{
    background:#7c3aed;color:#fff;text-align:center;font-size:12px;padding:8px 16px;font-weight:500
  }}

  /* ── Responsive ── */
  @media(max-width:900px){{
    .tier-grid{{grid-template-columns:repeat(2,1fr)}}
    .sample-grid{{grid-template-columns:repeat(2,1fr)}}
  }}
  @media(max-width:640px){{
    .steps{{grid-template-columns:1fr}}
    .tier-grid{{grid-template-columns:1fr;max-width:100%}}
    .sample-grid{{grid-template-columns:1fr}}
    .gloss-panel.active{{grid-template-columns:1fr}}
    .cta-row{{flex-direction:column;align-items:center}}
    .topnav-logo span{{display:none}}
  }}
</style>
</head>
<body>

<div class="disclaimer-bar" data-i18n="disclaimer">
  &#9888; Market Dak is NOT a SEBI-registered Investment Adviser. Reports are for educational purposes only &mdash; not investment advice.
</div>

<!-- ── Sticky nav ── -->
<nav class="topnav">
  <a class="topnav-logo" href="#">
    {logo_icon}
    <span>Market Dak</span>
  </a>
  <div class="lang-switcher">{lang_btns}</div>
  <a class="topnav-sample" href="#samples" data-i18n="sample_nav">Samples</a>
  <a class="topnav-cta" href="https://t.me/MarketDakBot" target="_blank" data-i18n="nav_cta">Bot &#8599;</a>
</nav>

<!-- ── Hero ── -->
<section class="hero">
  <div class="hero-inner">
    {text_logo}
    {hero_blocks}
  </div>
</section>

<!-- ── How it works ── -->
<section class="how">
  <div class="container">
    <div class="section-label" data-i18n="steps_label">Getting Started</div>
    <div class="section-title" data-i18n="steps_title">Three Steps to Your Report</div>
    <div class="section-sub" data-i18n="steps_sub">No sign-up, no subscription. Just pay and receive.</div>
    <div class="steps">
      <div class="step">
        <div class="step-num">1</div>
        <h3 data-i18n="step1_title">Open the Bot</h3>
        <p data-i18n="step1_body">Search <strong>@MarketDakBot</strong> on Telegram or click the button above. Hit <em>Start</em> to begin.</p>
      </div>
      <div class="step">
        <div class="step-num">2</div>
        <h3 data-i18n="step2_title">Request a Report</h3>
        <p data-i18n="step2_body">Type your NSE ticker and optional tier. The bot will show you a Razorpay payment link.</p>
        <span class="step-cmd">/report INFY deep</span>
      </div>
      <div class="step">
        <div class="step-num">3</div>
        <h3 data-i18n="step3_title">Pay &amp; Learn</h3>
        <p data-i18n="step3_body">Pay via UPI / card / netbanking. Your HTML report arrives in seconds &mdash; with explanations alongside every number.</p>
      </div>
    </div>
  </div>
</section>

<!-- ── Pricing ── -->
<section class="pricing" id="pricing">
  <div class="container">
    <div class="section-label" data-i18n="pricing_label">Pricing</div>
    <div class="section-title" data-i18n="pricing_title">Pick Your Depth</div>
    <div class="section-sub" data-i18n="pricing_sub">All reports include end-of-day NSE data and plain-English explanations. No recurring charges.</div>
    <div class="tier-grid">

      <div class="tier-card" style="border-color:#0891b2">
        <div class="tier-name" style="color:#0891b2">Know Your Company (KYC)</div>
        <div class="tier-price">&#8377;49 <span>/ report</span></div>
        <div class="tier-desc">Company profile in plain language &mdash; who they are, what they do, who runs it, ownership, and recent news.</div>
        <ul class="tier-features">
          <li><span class="tick">&#10003;</span> Business overview &amp; AI explanation</li>
          <li><span class="tick">&#10003;</span> Board of directors &amp; management</li>
          <li><span class="tick">&#10003;</span> Promoter / FII / DII shareholding</li>
          <li><span class="tick">&#10003;</span> Revenue breakdown by geo &amp; segment</li>
          <li><span class="tick">&#10003;</span> 4-year revenue &amp; profit trend</li>
          <li><span class="tick">&#10003;</span> Key financial ratios (P/E, ROE, D/E)</li>
          <li><span class="tick">&#10003;</span> Business strengths &amp; key risks</li>
          <li><span class="tick">&#10003;</span> Latest 8 news headlines</li>
        </ul>
        <span class="tier-cmd">/report RELIANCE kyc</span>
      </div>

      <div class="tier-card featured">
        <div class="tier-badge" data-i18n="pricing_popular">Most Popular</div>
        <div class="tier-name">Full Analysis</div>
        <div class="tier-price">&#8377;49 <span>/ report</span></div>
        <div class="tier-desc" data-i18n="full_desc">Complete technical &amp; F&amp;O analysis &mdash; price action, momentum, news, and AI verdict in plain language.</div>
        <ul class="tier-features">
          <li><span class="tick">&#10003;</span> Closing price, volume &amp; change%</li>
          <li><span class="tick">&#10003;</span> RSI, MACD, trend &amp; MA stacking</li>
          <li><span class="tick">&#10003;</span> Support &amp; resistance levels</li>
          <li><span class="tick">&#10003;</span> P/E, ROE, ROCE, D/E, EPS</li>
          <li><span class="tick">&#10003;</span> F&amp;O snapshot &mdash; PCR, OI, Put/Call</li>
          <li><span class="tick">&#10003;</span> News headlines &amp; sentiment</li>
          <li><span class="tick">&#10003;</span> AI summary, pros &amp; cons, verdict</li>
        </ul>
        <span class="tier-cmd">/report RELIANCE</span>
      </div>

      <div class="tier-card" style="border-color:#27ae60">
        <div class="tier-name" style="color:#27ae60">Fundamental Analysis</div>
        <div class="tier-price">&#8377;79 <span>/ report</span></div>
        <div class="tier-desc">Deep financial health check &mdash; 5-year P&amp;L trend, balance sheet, cash flow, ratios, peer comparison, and AI valuation verdict.</div>
        <ul class="tier-features">
          <li><span class="tick">&#10003;</span> 5-year P&amp;L trend with CAGR</li>
          <li><span class="tick">&#10003;</span> Balance sheet &amp; cash flow analysis</li>
          <li><span class="tick">&#10003;</span> 12 key ratios (OPM, ROE, ROCE, D/E…)</li>
          <li><span class="tick">&#10003;</span> Sector peer comparison table</li>
          <li><span class="tick">&#10003;</span> Shareholding pattern (promoter/FII/DII)</li>
          <li><span class="tick">&#10003;</span> Revenue segments from annual report</li>
          <li><span class="tick">&#10003;</span> Valuation snapshot &amp; AI verdict</li>
        </ul>
        <span class="tier-cmd">/report RELIANCE fundamental</span>
      </div>

      <div class="tier-card sample-card--deep" style="border-color:#e8d5a0">
        <div class="tier-name">Deep Analysis</div>
        <div class="tier-price">&#8377;99 <span>/ report</span></div>
        <div class="tier-desc" data-i18n="deep_desc">Institutional-grade research with interactive DCF, risk gauge, sector peers, and full ownership breakdown.</div>
        <ul class="tier-features">
          <li><span class="tick">&#10003;</span> Everything in Full</li>
          <li><span class="tick">&#10003;</span> 3-month candlestick price chart</li>
          <li><span class="tick">&#10003;</span> Sector peer comparison table</li>
          <li><span class="tick">&#10003;</span> Promoter / FII / DII / MF holdings</li>
          <li><span class="tick">&#10003;</span> Bear / Base / Bull scenario analysis</li>
          <li><span class="tick">&#10003;</span> Options heatmap (OI by strike)</li>
          <li><span class="tick">&#10003;</span> Risk gauge (0&ndash;100 score)</li>
          <li><span class="tick">&#10003;</span> Interactive DCF calculator</li>
        </ul>
        <span class="tier-cmd">/report RELIANCE deep</span>
      </div>

    </div>
  </div>
</section>

<!-- ── Sample Reports ── -->
<section class="samples" id="samples">
  <div class="container">
    <div class="section-label" data-i18n="sample_label">See Before You Buy</div>
    <div class="section-title" data-i18n="sample_title">Sample Reports</div>
    <div class="section-sub" data-i18n="sample_sub">Actual reports generated for INFY. Click to open in a new tab &mdash; no payment required.</div>
    <div class="sample-grid">

      <a class="sample-card" href="/sample/kyc" data-sample-tier="kyc" target="_blank" rel="noopener" style="border-color:#bee3f8">
        <div class="sample-badge" style="background:#0891b2">KYC Report</div>
        <div class="sample-ticker">INFY</div>
        <div class="sample-price" style="color:#0891b2">₹49</div>
        <div class="sample-includes">
          <div>🏢 Business overview &amp; what they do</div>
          <div>👥 Board of directors (Nandan, Salil…)</div>
          <div>📊 Promoter / FII / DII ownership</div>
          <div>🌍 Revenue segments (geo &amp; business)</div>
          <div>📰 Latest 8 news headlines</div>
        </div>
        <div class="sample-cta" style="color:#0891b2" data-i18n="sample_cta">Open Sample &#8599;</div>
      </a>

      <a class="sample-card" href="/sample/full" data-sample-tier="full" target="_blank" rel="noopener">
        <div class="sample-badge" data-i18n="sample_full_badge">Full Report</div>
        <div class="sample-ticker">INFY</div>
        <div class="sample-price">₹49</div>
        <div class="sample-includes" data-i18n="sample_full_inc">
          <div>📊 End-of-day price &amp; technical indicators</div>
          <div>📰 Latest news &amp; sentiment</div>
          <div>💹 F&amp;O snapshot (PCR, OI, Max Pain)</div>
          <div>🤖 AI narrative &amp; verdict</div>
          <div>📈 Financial ratios</div>
        </div>
        <div class="sample-cta" data-i18n="sample_cta">Open Sample &#8599;</div>
      </a>

      <a class="sample-card" href="/sample/fundamental" data-sample-tier="fundamental" target="_blank" rel="noopener" style="border-color:#c6f6d5">
        <div class="sample-badge" style="background:#27ae60">Fundamental Report</div>
        <div class="sample-ticker">INFY</div>
        <div class="sample-price" style="color:#27ae60">₹79</div>
        <div class="sample-includes">
          <div>📉 5-year P&amp;L, balance sheet, cash flow</div>
          <div>📊 12 financial ratios with benchmarks</div>
          <div>🏢 Peer comparison table</div>
          <div>🌍 Revenue segments from annual report</div>
          <div>🤖 AI valuation verdict</div>
        </div>
        <div class="sample-cta" style="color:#27ae60" data-i18n="sample_cta">Open Sample &#8599;</div>
      </a>

      <a class="sample-card sample-card--deep" href="/sample/deep" data-sample-tier="deep" target="_blank" rel="noopener">
        <div class="sample-badge sample-badge--deep" data-i18n="sample_deep_badge">Deep Report</div>
        <div class="sample-ticker">INFY</div>
        <div class="sample-price">₹99</div>
        <div class="sample-includes" data-i18n="sample_deep_inc">
          <div>✅ Everything in Full, plus:</div>
          <div>📉 Candlestick chart (3 months)</div>
          <div>🏢 Sector peer comparison</div>
          <div>👥 Shareholding trend (FII/DII/MF)</div>
          <div>🔢 Interactive DCF calculator</div>
        </div>
        <div class="sample-cta" data-i18n="sample_cta">Open Sample &#8599;</div>
      </a>

    </div>
  </div>
</section>

<!-- ── Glossary ── -->
<section class="glossary" id="glossary">
  <div class="container">
    <div class="section-label" data-i18n="gloss_label">Financial Literacy</div>
    <div class="section-title" data-i18n="gloss_title">Terms Used in Every Report</div>
    <div class="section-sub" data-i18n="gloss_sub">Every number in your report is explained inline — but here is the full glossary for reference.</div>
    {glossary_cards}
  </div>
</section>

<!-- ── Languages ── -->
<section class="lang-strip">
  <div class="container">
    <div class="section-label" style="color:rgba(244,166,35,.8)" data-i18n="lang_label">Regional Languages</div>
    <div class="section-title" data-i18n="lang_title">Reports in Your Language</div>
    <div class="section-sub" data-i18n="lang_sub">The AI summary section is delivered in 10 Indian languages. Switch the language in the nav above to see this page in your language.</div>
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
      Example: <code style="background:rgba(255,255,255,.1);padding:2px 8px;border-radius:4px">/report HDFC deep hindi</code>
    </p>
  </div>
</section>

<!-- ── FAQ ── -->
<section class="faq">
  <div class="container">
    <div class="section-label" data-i18n="faq_label">FAQ</div>
    <div class="section-title" data-i18n="faq_title">Common Questions</div>
    <div class="section-sub" style="margin-bottom:36px" data-i18n="faq_sub">Everything you need to know before buying.</div>
    <div class="faq-list">
      <div class="faq-item">
        <div class="faq-q" data-i18n="faq1_q">Which stocks are supported?</div>
        <div class="faq-a" data-i18n="faq1_a">Any NSE-listed equity. Just use the NSE ticker symbol &mdash; RELIANCE, INFY, HDFCBANK, TATAMOTORS, etc.</div>
      </div>
      <div class="faq-item">
        <div class="faq-q" data-i18n="faq2_q">Do I need to know finance to read the reports?</div>
        <div class="faq-a" data-i18n="faq2_a">No. Every section includes a plain-English interpretation panel. The glossary above covers every term used in the report.</div>
      </div>
      <div class="faq-item">
        <div class="faq-q" data-i18n="faq3_q">How long does it take to receive the report?</div>
        <div class="faq-a" data-i18n="faq3_a">Typically 15&ndash;45 seconds after payment. Deep reports may take up to 60 seconds.</div>
      </div>
      <div class="faq-item">
        <div class="faq-q" data-i18n="faq4_q">What format is the report delivered in?</div>
        <div class="faq-a" data-i18n="faq4_a">A single self-contained HTML file sent as a Telegram document. Open it in any browser &mdash; no internet needed after download.</div>
      </div>
      <div class="faq-item">
        <div class="faq-q" data-i18n="faq5_q">What payment methods are accepted?</div>
        <div class="faq-a" data-i18n="faq5_a">UPI, credit/debit cards, net banking, and wallets &mdash; via Razorpay. Market Dak never sees your card details.</div>
      </div>
      <div class="faq-item">
        <div class="faq-q" data-i18n="faq6_q">What if I don't receive my report?</div>
        <div class="faq-a" data-i18n="faq6_a">If generation fails, your payment is automatically refunded via Razorpay within 5&ndash;7 business days.</div>
      </div>
      <div class="faq-item">
        <div class="faq-q" data-i18n="faq7_q">Is this SEBI-registered investment advice?</div>
        <div class="faq-a" data-i18n="faq7_a">No. Market Dak is not a SEBI-registered Adviser. Reports are for educational and informational purposes only. Always consult a registered professional.</div>
      </div>
    </div>
  </div>
</section>

<!-- ── Footer ── -->
<footer class="footer">
  <div class="footer-logo">{footer_logo}</div>
  <div class="footer-top">Market Dak &nbsp;&bull;&nbsp; marketdak.in</div>
  <div data-i18n="footer_sub">NSE stock reports via Telegram &nbsp;&bull;&nbsp; Data: NSE bhavcopy, Screener.in, yfinance</div>
  <div style="margin-top:8px">
    <span data-i18n="footer_legal">&#9888; NOT investment advice &nbsp;&bull;&nbsp; Not SEBI registered</span>
    &nbsp;&bull;&nbsp; <a href="https://t.me/MarketDakBot" target="_blank">@MarketDakBot</a>
  </div>
</footer>

<script>
var TRANSLATIONS = __JSTRANS__;
function setLang(lang) {{
  var t = TRANSLATIONS[lang] || TRANSLATIONS['english'];
  document.querySelectorAll('[data-i18n]').forEach(function(el) {{
    var key = el.getAttribute('data-i18n');
    if (t[key] !== undefined) el.innerHTML = t[key];
  }});
  document.querySelectorAll('.hero-content').forEach(function(el) {{
    el.style.display = el.getAttribute('data-lang') === lang ? '' : 'none';
  }});
  document.querySelectorAll('.lang-btn').forEach(function(btn) {{
    btn.classList.toggle('lang-active', btn.getAttribute('data-lang') === lang);
  }});
  document.querySelectorAll('[data-sample-tier]').forEach(function(el) {{
    var tier = el.getAttribute('data-sample-tier');
    el.href = lang === 'english' ? '/sample/' + tier : '/sample/' + tier + '/' + lang;
  }});
  document.documentElement.lang = lang.substring(0, 2);
}}
</script>

</body>
</html>"""

    return html.replace("__JSTRANS__", js_trans_json)

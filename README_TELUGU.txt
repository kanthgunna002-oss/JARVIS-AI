JARVIS AI Trading - corrected starter build

1. ఈ ZIP ను కొత్త folder లో Extract చేయండి.
2. start_windows.bat పై double-click చేయండి.
3. ఇది Python 3.12 isolated .venv లో streamlit, python-dotenv, growwapi install చేస్తుంది.
4. Groww SDK import test విజయవంతమైతే Streamlit Dashboard తెరుచుకుంటుంది.
5. Live orders OFF లోనే ఉంటాయి. .env లో ENABLE_LIVE_ORDERS=false అలాగే ఉంచండి.

ముఖ్యమైన పరిమితి:
ఈ build ఇంకా పూర్తి production trading bot కాదు. AI signal engine, verified market feed, background target/stop monitoring, order reconciliation, duplicate-order prevention, emergency broker-side cancellation/exit flow ఇంకా అమర్చాల్సి ఉంది. నిజమైన డబ్బుతో ఉపయోగించే ముందు ఇవన్నీ నిర్మించి paper testing చేయాలి.
API credentials ను .env లో మీ కంప్యూటర్‌లో మాత్రమే ఉంచండి; చాట్‌లో పంపకండి.

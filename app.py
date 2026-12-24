
import os
import streamlit as st
from dotenv import load_dotenv
from groww_client import GrowwClient

load_dotenv(override=True)

st.set_page_config(
    page_title="JARVIS AI Trading",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 JARVIS AI — Groww Trading Terminal")
st.caption("API Connection Test | SAFE MODE")

st.sidebar.header("Connection Status")

st.sidebar.success("SAFE MODE — ON")
st.sidebar.error("LIVE ORDERS — DISABLED")

key_ok = bool(os.getenv("GROWW_API_KEY"))
secret_ok = bool(os.getenv("GROWW_API_SECRET"))

if key_ok and secret_ok:
    st.sidebar.success("API Credentials: Configured locally")
else:
    st.sidebar.warning("API Credentials: Missing")

st.sidebar.info(
    "API credentials are stored locally. "
    "Never share them."
)

st.subheader("Groww API Connection")

st.write(
    "ఈ పరీక్ష Groww Account Profile మాత్రమే చదువుతుంది. "
    "ఎలాంటి Buy/Sell Order పంపదు."
)

if st.button("TEST GROWW CONNECTION", type="primary"):
    if not key_ok or not secret_ok:
        st.error("API Key or Secret missing in .env file.")
    else:
        with st.spinner("Connecting to Groww..."):
            try:
                client = GrowwClient()
                result = client.test_connection()

                if result["success"]:
                    st.success("GROWW API CONNECTED SUCCESSFULLY")

                    profile = result.get("profile", {})

                    if isinstance(profile, dict):
                        st.write(
                            "NSE Enabled:",
                            profile.get("nse_enabled", "Not available")
                        )
                        st.write(
                            "BSE Enabled:",
                            profile.get("bse_enabled", "Not available")
                        )
                        st.write(
                            "Active Segments:",
                            profile.get("active_segments", "Not available")
                        )
                    else:
                        st.success("Profile response received.")

                else:
                    st.error("Groww API connection failed.")
                    st.code(result["message"])

            except Exception as error:
                st.error("Groww API Authentication failed.")
                st.code(str(error))

st.divider()

st.subheader("Safety Status")
st.success("Live Orders: BLOCKED")
st.write("1. No live orders can be submitted from this test dashboard.")
st.write("2. API connection test is read-only.")
st.write("3. AI signals and automatic exit monitoring are not yet active.")

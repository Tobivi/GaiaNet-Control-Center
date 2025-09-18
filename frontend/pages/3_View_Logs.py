import streamlit as st
import requests

st.set_page_config(
    page_title="View Logs | GaiaNet Control Center",
    page_icon="📜",
    layout="wide"
)

BACKEND_URL = st.secrets.get("BACKEND_URL", "http://localhost:8000")

@st.cache_data(ttl=10) 
def get_logs(log_type: str):
    try:
        response = requests.get(f"{BACKEND_URL}/logs/{log_type}")
        response.raise_for_status()
        return response.json().get("log_content", "No logs found.")
    except requests.RequestException as e:
        return f"Error fetching logs: {e}"

st.title("📜 View Node Logs")
st.markdown("View the real-time logs for your node's services.")

log_type = st.radio(
    "Select a log to view:",
    ("Chat Server", "Embedding Server"),
    horizontal=True
)

if log_type:
    log_key = "chat" if log_type == "Chat Server" else "embedding"
    
    with st.spinner(f"Fetching {log_type} logs..."):
        log_content = get_logs(log_key)
        st.code(log_content, language="log", line_numbers=True)

    if st.button("🔄 Refresh Logs"):
        st.cache_data.clear()
        st.rerun()
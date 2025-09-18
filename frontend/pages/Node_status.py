import streamlit as st
import requests

st.set_page_config(
    page_title="Node Status | GaiaNet Control Center",
    page_icon="ℹ️",
    layout="wide"
)

BACKEND_URL = st.secrets.get("BACKEND_URL", "http://localhost:8000")

def get_status():
    """Fetches the current status from our backend."""
    try:
        response = requests.get(f"{BACKEND_URL}/status")
        response.raise_for_status()
        return response.json()
    except requests.RequestException:
        return None

st.title("ℹ️ Node Status")
st.markdown("Live status of your GaiaNet node.")

if st.button("🔄 Refresh Status"):
    st.rerun()

status_data = get_status()

if status_data:
    col1, col2 = st.columns(2)
    
    with col1:
        
        if status_data.get("is_running"):
            st.success("✅ Node is Online")
        else:
            st.error("❌ Node is Offline")
    
    with col2:
        st.info(f"🧠 **Current Model:** {status_data.get('running_model_name', 'N/A')}")

    st.divider()

    st.subheader("Service Details")
    
    
    chat_pid = status_data.get("chat_server_pid")
    embedding_pid = status_data.get("embedding_server_pid")
    
    c1, c2 = st.columns(2)
    with c1:
        st.metric(
            label="Chat Server Status",
            value="Running" if chat_pid else "Stopped",
            delta=f"PID: {chat_pid}" if chat_pid else "N/A"
        )
    with c2:
        st.metric(
            label="Embedding Server Status",
            value="Running" if embedding_pid else "Stopped",
            delta=f"PID: {embedding_pid}" if embedding_pid else "N/A"
        )
else:
    st.error("Could not connect to the backend server to get status.")
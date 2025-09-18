
import streamlit as st
import requests

st.set_page_config(
    page_title="Chat | GaiaNet Control Center",
    page_icon="💬",
    layout="wide"
)

BACKEND_URL = st.secrets.get("BACKEND_URL", "http://localhost:8000")
GAIANET_API_URL = "http://localhost:8080/v1/chat/completions"

@st.cache_data(ttl=15)
def get_node_status():
    """Fetches the current status from our backend to see if the node is running."""
    try:
        response = requests.get(f"{BACKEND_URL}/status")
        response.raise_for_status()
        return response.json()
    except requests.RequestException:
        return None

st.title("💬 Chat with your GaiaNet Agent")

status_data = get_node_status()

if not status_data or not status_data.get("is_running"):
    st.error("Your GaiaNet node is currently offline. Please deploy a model from the 'Deployer' page and ensure it has started successfully.")
    st.stop()

current_model_name = status_data.get("running_model_name")
st.success(f"Connected to the currently active model: **{current_model_name}**")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("What would you like to ask your agent?"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    
    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        full_response = ""
        try:
            
            payload = {
                "model": current_model_name,
                "messages": st.session_state.messages
            }
            
            response = requests.post(GAIANET_API_URL, json=payload)
            response.raise_for_status()
            
            
            full_response = response.json()["choices"][0]["message"]["content"]
            message_placeholder.markdown(full_response)

        except requests.RequestException as e:
            full_response = f"Error communicating with the GaiaNet node: {e}"
            message_placeholder.error(full_response)
        except (KeyError, IndexError):
            full_response = "Error: Received an unexpected response format from the model."
            message_placeholder.error(full_response)
    
    
    st.session_state.messages.append({"role": "assistant", "content": full_response})
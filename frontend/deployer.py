import streamlit as st
import requests

st.set_page_config(
    page_title="Deployer | GaiaNet Control Center",
    page_icon="🚀",
    layout="wide"
)

BACKEND_URL = st.secrets.get("BACKEND_URL", "http://localhost:8000")
API_KEY = st.secrets.get("API_KEY", "default-secret-key-for-local-dev")

@st.cache_data(ttl=3600)
def fetch_models():
    """Fetches the list of pre-configured nodes from our backend."""
    try:
        response = requests.get(f"{BACKEND_URL}/models")
        response.raise_for_status()
        return response.json().get("models", [])
    except requests.RequestException as e:
        st.error(f"Failed to connect to the backend. Is it running? Error: {e}")
        return []

def deploy_model_and_stream_logs(model_name: str, placeholder):
    """Connects to the backend streaming endpoint for pre-configured models."""
    headers = {"X-API-KEY": API_KEY}
    payload = {"name": model_name}
    
    full_log = ""
    try:
        response = requests.post(
            f"{BACKEND_URL}/deploy", 
            json=payload, 
            headers=headers, 
            stream=True,
            timeout=1800
        )
        response.raise_for_status()

        with placeholder.container():
            st.markdown("### 🔴 Live Deployment Log")
            log_box = st.empty()
            
            for line in response.iter_lines():
                if line:
                    decoded_line = line.decode('utf-8')
                    if decoded_line.startswith('data: '):
                        message = decoded_line[6:]
                        if "🎉" in message:
                            st.balloons()
                        full_log += message + "\n"
                        log_box.code(full_log, language="log")
                        
    except requests.RequestException as e:
        error_detail = str(e)
        if e.response is not None:
            try: error_detail = e.response.json().get("detail", e.response.text)
            except: error_detail = e.response.text
        placeholder.error(f"Request failed: {error_detail}")
    except Exception as e:
        placeholder.error(f"An unexpected error occurred: {str(e)}")

def deploy_custom_model_and_stream_logs(model_url: str, model_name: str, ctx_size: int, prompt_template: str, placeholder):
    """Connects to the backend streaming endpoint and displays live logs."""
    headers = {"X-API-KEY": API_KEY}
    payload = {
        "model_url": model_url,
        "model_name": model_name,
        "ctx_size": ctx_size,
        "prompt_template": prompt_template
    }
    
    full_log = ""
    try:
        response = requests.post(
            f"{BACKEND_URL}/deploy-custom", 
            json=payload, 
            headers=headers, 
            stream=True,
            timeout=1800
        )
        response.raise_for_status()

        with placeholder.container():
            st.markdown("### 🔴 Live Deployment Log")
            log_box = st.empty()
            
            for line in response.iter_lines():
                if line:
                    decoded_line = line.decode('utf-8')
                    if decoded_line.startswith('data: '):
                        message = decoded_line[6:]
                        if "🎉" in message:
                            st.balloons()
                        full_log += message + "\n"
                        log_box.code(full_log, language="log")
                    
    except requests.RequestException as e:
        error_detail = str(e)
        if e.response is not None:
            try: error_detail = e.response.json().get("detail", e.response.text)
            except: error_detail = e.response.text
        placeholder.error(f"Request failed: {error_detail}")
    except Exception as e:
        placeholder.error(f"An unexpected error occurred: {str(e)}")


st.title("🚀 GaiaNet Node Deployer")
st.markdown("Select a model from the official collection or deploy your own custom GGUF model.")

st.header("1. Deploy from the Official Collection")
models = fetch_models()

if not models:
    st.warning("Could not fetch node configurations from the backend.")
else:
    selected_model_name = st.selectbox(
        label="Choose a node configuration to deploy:",
        options=models
    )

    if st.button("🛰️ Deploy this Configuration", use_container_width=True):
        
        log_placeholder = st.empty()
        deploy_model_and_stream_logs(
            model_name=selected_model_name,
            placeholder=log_placeholder
        )

st.divider()

st.header("2. Deploy a Custom GGUF Model")
st.markdown("Provide a direct download URL to a GGUF model file from Hugging Face.")

with st.form("custom_model_form"):
    st.info("Example URL: `https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/mistral-7b-instruct-v0.2.Q4_K_M.gguf`")
    
    custom_model_url = st.text_input(
        "GGUF Model Direct Download URL", 
        placeholder="https://huggingface.co/.../resolve/main/....gguf"
    )
    custom_model_name = st.text_input(
        "Model Name", 
        placeholder="Mistral-7B-Instruct-v0.2",
        help="A short, memorable name for this model."
    )
    custom_ctx_size = st.number_input(
        "Context Size (ctx_size)", 
        min_value=1024, 
        max_value=32768, 
        value=8192, 
        step=1024
    )
    custom_prompt_template = st.selectbox(
        "Prompt Template",
        options=["chatml", "llama-2", "mistral", "alpaca"],
        index=0,
        help="Choose the template that matches your model. 'chatml' is a good default for many models."
    )
    
    submitted = st.form_submit_button("🚀 Deploy Custom Model", type="primary", use_container_width=True)
    
    if submitted:
        if not custom_model_url or not custom_model_name:
            st.error("Please provide both a Model URL and a Model Name.")
        else:
            log_placeholder = st.empty()
            deploy_custom_model_and_stream_logs(
                model_url=custom_model_url,
                model_name=custom_model_name,
                ctx_size=custom_ctx_size,
                prompt_template=custom_prompt_template,
                placeholder=log_placeholder
            )
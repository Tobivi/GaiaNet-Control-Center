import streamlit as st
import requests

st.set_page_config(
    page_title="Chatbot Factory | GaiaNet Control Center",
    page_icon="🤖",
    layout="wide"
)

BACKEND_URL = st.secrets.get("BACKEND_URL", "http://localhost:8000")
API_KEY = st.secrets.get("API_KEY", "default-secret-key-for-local-dev")
headers = {"X-API-KEY": API_KEY}

def get_node_status():
    try:
        response = requests.get(f"{BACKEND_URL}/status")
        return response.json() if response.ok else None
    except requests.RequestException:
        return None

st.title("🤖 Chatbot Factory")
st.markdown("Build a custom RAG-powered chatbot by uploading your own documents.")

status = get_node_status()
if not status or not status.get("is_running"):
    st.error("Your GaiaNet node is offline. You must have a running node to build and chat with a RAG agent.")
    st.stop()

st.header("1. Build Your Chatbot's Brain")
st.info(f"The currently active embedding model is **{status.get('embedding_model_name', 'N/A')}**. This will be used to build the knowledge base.")

uploaded_files = st.file_uploader(
    "Choose your knowledge base documents (e.g., .pdf, .txt, .md files):",
    accept_multiple_files=True,
    type=['pdf', 'txt', 'md'] 
)

if uploaded_files:
    if st.button("🛠️ Build Chatbot from Uploaded Files", type="primary"):
        files_to_send = [("files", (file.name, file.getvalue(), file.type)) for file in uploaded_files]
        
        with st.spinner(f"Building chatbot with **{len(uploaded_files)} document(s)**. This may take a few minutes..."):
            try:
                response = requests.post(f"{BACKEND_URL}/build-from-files", files=files_to_send, headers=headers)
                response.raise_for_status()
                
                st.session_state.rag_chatbot_ready = True
                
                new_status = get_node_status()
                st.session_state.current_rag_dataset = new_status.get("current_rag_dataset", "your uploaded files")
                
                st.success(response.json().get("message"))
                
            except requests.RequestException as e:
                error_detail = "An unknown error occurred."
                if e.response is not None:
                    error_detail = e.response.json().get('detail', str(e))
                st.error(f"Failed to build chatbot: {error_detail}")

st.divider()
st.header("2. Chat with Your Custom Agent")

if st.session_state.get("rag_chatbot_ready"):
    st.success(f"Your chatbot, powered by **{st.session_state.current_rag_dataset}**, is ready!")
    
    if "rag_messages" not in st.session_state:
        st.session_state.rag_messages = []

    for message in st.session_state.rag_messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Ask your custom agent a question..."):
        st.session_state.rag_messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"): st.markdown(prompt)

        with st.chat_message("assistant"):
            message_placeholder = st.empty()
            with st.spinner("Thinking..."):
                try:
                    payload = {"query": prompt, "model_name": status.get("running_model_name")}
                    response = requests.post(f"{BACKEND_URL}/rag-chat", json=payload, headers=headers)
                    response.raise_for_status()
                    full_response = response.json()["choices"][0]["message"]["content"]
                    message_placeholder.markdown(full_response)
                    st.session_state.rag_messages.append({"role": "assistant", "content": full_response})
                except requests.RequestException as e:
                    error_msg = e.response.json().get('detail', str(e))
                    message_placeholder.error(error_msg)
else:
    st.warning("You must build a chatbot before you can chat with it.")
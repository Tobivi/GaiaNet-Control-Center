# GaiaNet AI Control Center

An all-in-one web-based dashboard to deploy, manage, monitor, and interact with your GaiaNet node. This application provides a user-friendly interface to control your local node, deploy pre-configured models, test custom models, and even build and chat with RAG-powered agents using your own documents.

## Features

**One-Click Official Deployments**: Select any pre-configured node from the official node-configs repository and deploy it instantly.

**Custom Model Deployer**: Deploy any custom GGUF model from a direct URL, with live-streaming logs of the installation process.

**Live Node Status**: A dedicated page to check if your chat and embedding servers are online, which models are running, and their process IDs.

**Real-time Log Viewer**: View the latest logs from your chat and embedding servers directly in your browser to easily debug issues.

**Local Chat Interface**: A built-in chat page that automatically connects to the currently active model on your node.

**Chatbot Factory (RAG)**: Upload your own documents (PDF, TXT, MD) to create a custom knowledge base and build a specialized chatbot that answers questions based on your data.

## 🛠️ Architecture

This application uses a modern Python web stack:

**Backend (backend/)**: A powerful FastAPI server that acts as the brain. It runs on the same machine as your GaiaNet node and is responsible for:

- Executing gaianet shell commands.
- Fetching model and dataset information from public repositories.
- Handling the RAG pipeline (document processing, embedding, and retrieval).
- Serving status and log information.

**Frontend (frontend/)**: A beautiful, multi-page Streamlit application that provides the user interface. It communicates with the FastAPI backend to provide a seamless user experience.

## 🚀 Setup and Installation

### Prerequisites

- You must have the GaiaNet CLI installed and initialized on your system. This application is a controller for the existing CLI.
- You must have Python 3.8+ and pip installed.

### Step 1: Clone or Set Up the Project

Create your project directory and place the backend and frontend folders inside it.

### Step 2: Install Dependencies

You will need to install the required Python libraries for both the frontend and backend. It's recommended to use a Python virtual environment.

```bash
# Create and activate a virtual environment (optional but recommended)
python3 -m venv venv
source venv/bin/activate

# Install backend requirements
pip install -r backend/requirements.txt

# Install frontend requirements
pip install -r frontend/requirements.txt
```

## How to Run Locally

You need to run the backend and frontend in two separate terminal windows.

### Terminal 1: Run the FastAPI Backend

Open your first terminal, navigate to the backend directory, and run the server.

```bash
# Navigate to the backend directory
cd path/to/your/project/backend

# Run the FastAPI server
python main.py
```

The backend server will start on http://localhost:8000. Leave this terminal running to see live logs of the operations.

### Terminal 2: Run the Streamlit Frontend

Open a second terminal, navigate to the frontend directory, and run the main app script.

```bash
# Navigate to the frontend directory
cd path/to/your/project/frontend

# Create your local secrets file (only needs to be done once)
mkdir -p .streamlit
echo '[secrets]' > .streamlit/secrets.toml
echo 'BACKEND_URL = "http://localhost:8000"' >> .streamlit/secrets.toml
echo 'API_KEY = "default-secret-key-for-local-dev"' >> .streamlit/secrets.toml

# Run the Streamlit app
streamlit run deployer.py
```

This will automatically open a new tab in your web browser with the GaiaNet Control Center running.

## How to Use the Application

**Deployer Page**: Start here. Choose a pre-configured node or use the form to deploy a custom GGUF model.

**Node Status Page**: After starting a deployment, come here to see if the chat and embedding servers are online.

**View Logs Page**: If a server fails to start, check this page to see the error logs.

**Chat Page**: Once the node is online, talk to your base model here.

**Chatbot Factory Page**: Upload your own documents to create a specialized RAG agent, then chat with it on the same page!
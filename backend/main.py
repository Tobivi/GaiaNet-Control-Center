import os
import subprocess
import requests
import pathlib
import json
import asyncio
from typing import List
from fastapi import FastAPI, Security, HTTPException, Depends, UploadFile, File
from fastapi.responses import StreamingResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel
import uvicorn
import faiss
import numpy as np
import fitz

GAIANET_HOME = pathlib.Path.home() / "gaianet"
NODE_CONFIGS_API_URL = "https://api.github.com/repos/GaiaNet-AI/node-configs/contents/"
GAIANET_EMBEDDING_URL = "http://localhost:9069/v1/embeddings"
GAIANET_CHAT_URL = "http://localhost:8080/v1/chat/completions"


RAG_INDEX = None
RAG_DOCUMENTS = []
CURRENT_RAG_DATASET = None

MODEL_CACHE = []

API_KEY = os.getenv("API_KEY", "default-secret-key-for-local-dev")
API_KEY_NAME = "X-API-KEY"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=True)

app = FastAPI(
    title="GaiaNet RAG Deployer API",
    description="An API to deploy nodes and build RAG chatbots on top of them."
)

class DeployRequest(BaseModel): name: str
class RagChatRequest(BaseModel): query: str; model_name: str
class CustomDeployRequest(BaseModel):
    model_url: str
    model_name: str
    ctx_size: int = 8192
    prompt_template: str = "chatml"

async def get_api_key(api_key: str = Security(api_key_header)):
    if api_key == API_KEY: return api_key
    else: raise HTTPException(status_code=403, detail="Could not validate credentials")


def fetch_models_from_repo_dirs():
    global MODEL_CACHE
    try:
        response = requests.get(NODE_CONFIGS_API_URL)
        response.raise_for_status()
        repo_contents = response.json()
        model_folders = sorted([item['name'] for item in repo_contents if item['type'] == 'dir' and not item['name'].startswith('.')])
        MODEL_CACHE = model_folders
    except requests.RequestException as e: print(f"Error fetching repo contents: {e}")

def get_process_pid(pattern: str):
    try:
        result = subprocess.run(['pgrep', '-f', pattern], capture_output=True, text=True)
        return int(result.stdout.strip().split('\n')[0]) if result.stdout else None
    except Exception: return None

@app.on_event("startup")
def on_startup():
    fetch_models_from_repo_dirs()

@app.get("/models", summary="Get Available Pre-configured Nodes")
def get_models(): return {"models": MODEL_CACHE}

@app.get("/status", summary="Get Node Status")
def get_node_status():
    try:
        with open(GAIANET_HOME / "config.json", 'r') as f: config = json.load(f)
        chat_model = config.get("chat_name", "Unknown")
        embedding_model = config.get("embedding_name", "Unknown")
    except FileNotFoundError: chat_model, embedding_model = "Unknown", "Unknown"
    
    chat_pid = get_process_pid("wasmedge.*--port.*9068")
    embedding_pid = get_process_pid("wasmedge.*--port.*9069")
    is_running = bool(chat_pid and embedding_pid)

    return {
        "is_running": is_running,
        "running_model_name": chat_model if is_running else "Not Running",
        "embedding_model_name": embedding_model if is_running else "Not Running",
        "chat_server_pid": chat_pid,
        "embedding_server_pid": embedding_pid,
        "current_rag_dataset": CURRENT_RAG_DATASET
    }

@app.get("/logs/{log_type}", summary="Get Node Service Logs")
def get_service_logs(log_type: str):
    if log_type not in ["chat", "embedding"]:
        raise HTTPException(status_code=400, detail="Invalid log type specified. Use 'chat' or 'embedding'.")
    
    log_file_path = GAIANET_HOME / f"{log_type}.log"
    
    try:
        with open(log_file_path, 'r') as f:
            lines = f.readlines()
            log_content = "".join(lines[-200:])
        return {"log_content": log_content}
    except FileNotFoundError:
        return {"log_content": f"Log file not found at: {log_file_path}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read log file: {str(e)}")

@app.post("/deploy", summary="Deploy a Pre-configured Node", dependencies=[Depends(get_api_key)])
async def deploy_model_streaming(request: DeployRequest):
    async def event_stream():
        try:
            config_url = f"https://raw.githubusercontent.com/GaiaNet-AI/node-configs/main/{request.name}/config.json"

            yield "data: **Step 1:** Stopping current node...\n\n"
            stop_process = await asyncio.create_subprocess_exec("gaianet", "stop", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            await stop_process.wait()
            yield "data: **Step 1:** Current node stopped.\n\n"
            
            yield f"data: **Step 2:** Initializing from configuration '{request.name}'...\n\n"
            init_command = ["gaianet", "init", "--config", config_url]
            init_process = await asyncio.create_subprocess_exec(*init_command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
            
            while True:
                line = await init_process.stdout.readline()
                if not line: break
                yield f"data: {line.decode().strip()}\n\n"
            
            await init_process.wait()
            if init_process.returncode != 0: raise Exception(f"`gaianet init` failed for config {request.name}.")
            
            yield "data: **Step 3:** Starting GaiaNet node...\n\n"
            start_process = await asyncio.create_subprocess_exec("gaianet", "start", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
            
            while True:
                line = await start_process.stdout.readline()
                if not line: break
                yield f"data: {line.decode().strip()}\n\n"

            await start_process.wait()
            if start_process.returncode != 0: raise Exception("`gaianet start` failed.")
            
            yield f"data: --- \n"
            yield f"data: 🎉 **Deployment Complete for '{request.name}'!**\n\n"

        except Exception as e:
            error_message = str(e).replace("\n", " ")
            yield f"data: ❌ **ERROR:** {error_message}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")

@app.post("/build-from-files", summary="Build RAG from uploaded documents", dependencies=[Depends(get_api_key)])
async def build_from_files(files: List[UploadFile] = File(...)):
    global RAG_INDEX, RAG_DOCUMENTS, CURRENT_RAG_DATASET
    
    documents = []
    filenames = []
    for file in files:
        filenames.append(file.filename)
        try:
            file_bytes = await file.read()
            if file.content_type == "application/pdf" or file.filename.lower().endswith(".pdf"):
                text = ""
                with fitz.open(stream=file_bytes, filetype="pdf") as doc:
                    for page in doc:
                        text += page.get_text()
                documents.append(text)
            else:
                documents.append(file_bytes.decode('utf-8', errors='ignore'))
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to read or process file: {file.filename}. Error: {e}")

    if not documents:
        raise HTTPException(status_code=400, detail="No documents were provided or they were all empty.")

    try:
        print(f"Embedding {len(documents)} documents using the GaiaNet node...")
        status = get_node_status()
        embedding_model_name = status.get("embedding_model_name")
        if not embedding_model_name or embedding_model_name == "Unknown":
            raise HTTPException(status_code=400, detail="Embedding model not running or not found.")
            
        response = requests.post(GAIANET_EMBEDDING_URL, json={"input": documents, "model": embedding_model_name})
        response.raise_for_status()
        embeddings = np.array([item['embedding'] for item in response.json()['data']], dtype='float32')

        print("Building FAISS index...")
        index = faiss.IndexFlatL2(embeddings.shape[1])
        index.add(embeddings)
        RAG_INDEX = index
        RAG_DOCUMENTS = documents
        CURRENT_RAG_DATASET = f"Custom ({', '.join(filenames)})"
        
        return {"status": "success", "message": f"Successfully built chatbot with {len(documents)} uploaded documents."}
    except requests.RequestException as e:
        error_detail = f"Failed to connect to the embedding service: {e}"
        if e.response is not None:
             error_detail = f"Embedding service returned an error: {e.response.text}"
        raise HTTPException(status_code=500, detail=f"Failed to build RAG index: {error_detail}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to build RAG index: {str(e)}")

@app.post("/deploy-custom", summary="Deploy a custom GGUF model", dependencies=[Depends(get_api_key)])
async def deploy_custom_model_streaming(request: CustomDeployRequest):
    async def event_stream():
        try:
            yield "data: **Step 1:** Stopping current node...\n\n"
            stop_process = await asyncio.create_subprocess_exec("gaianet", "stop", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            await stop_process.wait()
            yield "data: **Step 1:** Current node stopped.\n\n"
            
            yield "data: **Step 2:** Configuring new model...\n\n"
            config_command = ["gaianet", "config", "--chat-url", request.model_url, "--chat-ctx-size", str(request.ctx_size), "--prompt-template", request.prompt_template]
            config_process = await asyncio.create_subprocess_exec(*config_command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            await config_process.wait()
            yield "data: **Step 2:** New model configured.\n\n"

            yield "data: **Step 3:** Updating configuration file...\n\n"
            config_path = GAIANET_HOME / "config.json"
            with open(config_path, 'r') as f:
                config_data = json.load(f)
            config_data["chat_name"] = request.model_name
            with open(config_path, 'w') as f:
                json.dump(config_data, f, indent=4)
            yield "data: **Step 3:** Configuration file updated.\n\n"

            yield "data: **Step 4:** Initializing node (downloading model, this may take a while)...\n\n"
            init_process = await asyncio.create_subprocess_exec("gaianet", "init", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
            
            while True:
                line = await init_process.stdout.readline()
                if not line: break
                yield f"data: {line.decode().strip()}\n\n"
            
            await init_process.wait()
            if init_process.returncode != 0: raise Exception("`gaianet init` command failed.")
            yield "data: **Step 4:** Node initialized successfully.\n\n"

            yield "data: **Step 5:** Starting GaiaNet node...\n\n"
            start_process = await asyncio.create_subprocess_exec("gaianet", "start", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            await start_process.wait()
            yield "data: **Step 5:** Node started.\n\n"
            
            yield f"data: --- \n"
            yield f"data: 🎉 **Deployment Complete for '{request.model_name}'!**\n\n"

        except Exception as e:
            error_message = str(e).replace("\n", " ")
            yield f"data: ❌ **ERROR:** {error_message}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.post("/rag-chat", summary="Chat with the RAG pipeline", dependencies=[Depends(get_api_key)])
def rag_chat(request: RagChatRequest):
    if not RAG_INDEX or not RAG_DOCUMENTS:
        raise HTTPException(status_code=400, detail="No RAG dataset loaded. Please build a chatbot first.")
    
    
    try:
        status = get_node_status()
        embedding_model_name = status.get("embedding_model_name")
        response = requests.post(GAIANET_EMBEDDING_URL, json={"input": [request.query], "model": embedding_model_name}, timeout=60)
        response.raise_for_status()
        query_vector = np.array([response.json()['data'][0]['embedding']], dtype='float32')
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=503, detail=f"Could not connect to the Embedding Server: {e}")
    except (KeyError, IndexError) as e:
        raise HTTPException(status_code=500, detail=f"Received an unexpected response from the Embedding Server: {e}")

    
    try:
        k = 3
        distances, indices = RAG_INDEX.search(query_vector, k)
        retrieved_docs = [RAG_DOCUMENTS[i] for i in indices[0]]
        context = "\n---\n".join(retrieved_docs)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to search the document index: {e}")

    
    try:
        augmented_prompt = (
            f"You are a helpful assistant. Use the following context to answer the user's question. "
            f"If the answer is not in the context, say you don't know.\n\n"
            f"CONTEXT:\n{context}\n\n"
            f"USER QUESTION:\n{request.query}"
        )
        
        payload = {"model": request.model_name, "messages": [{"role": "user", "content": augmented_prompt}]}
        chat_response = requests.post(GAIANET_CHAT_URL, json=payload, timeout=180)
        chat_response.raise_for_status()
        
        return chat_response.json()
    except requests.exceptions.RequestException as e:
        error_detail = str(e)
        
        if e.response is not None:
            try: error_detail = e.response.json().get("detail", e.response.text)
            except: error_detail = e.response.text
        raise HTTPException(status_code=503, detail=f"Could not connect to the Chat Server: {error_detail}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred during the RAG chat process: {e}")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
# AI Commit Inspector for GitLab

An AI-powered service that analyzes code changes in a private GitLab instance, providing insights, detecting potential issues, and offering suggestions directly within the GitLab UI.

🚀 AI Commit Inspector for GitLab
AI-powered, privacy-first commit analysis — detect risks, suggest improvements, and view results directly inside your GitLab UI.

<!-- Replace with actual screenshot -->

<p align="center">
  <a href="https://python.org"><img src="https://img.shields.io/badge/Python-3.10+-blue.svg?logo=python" alt="Python 3.10+"></a>
  <a href="https://github.com/ollama/ollama"><img src="https://img.shields.io/badge/Ollama-Local%20LLM-success?logo=openai" alt="Ollama Local"></a>
  <a href="https://creativecommons.org/licenses/by-nc/4.0/"><img src="https://img.shields.io/badge/License-CC--BY--NC%204.0-orange" alt="Non-Commercial License"></a>
</p>


✨ Key Features
🔍 **Automated Code Review** – Analyzes commits and MRs for regressions, risks, and vulnerabilities.
🛡 **100% Local & Private** – Runs on your own Ollama instance, no cloud upload.
📚 **RAG-Powered Context** – Uses ChromaDB to give AI the full picture, even in huge repos.
🖥 **In-GitLab UI** – Browser extension injects AI results right into merge request pages.
🔐 **Security-Aware** – Integrates with GitLab SAST to highlight vulnerabilities.
⚙ **Custom Rules** – Tailor AI focus for sensitive files like `settings.py`.
🚀 **CI/CD Ready** – Comes with `.gitlab-ci.yml` for automated checks.

📦 Quick Start
```bash
# 1. Clone the repo
git clone https://github.com/dhia-mahdaoui/AI-Commit-Inspector-for-GitLab.git && cd AI-Commit-Inspector-for-GitLab

# 2. Create & activate virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env  # Then edit .env with your settings

# 5. Run backend
uvicorn backend.main:app --reload --port 8000
```

🔗 Connect with GitLab
Go to **Settings → Webhooks** in your GitLab project.
Set URL to `https://<your-server>/webhook`
Add the secret token from `.env`.
Enable **Push events** + **Merge request events**.
Save & push a commit — AI analysis will trigger automatically.

🌐 Load the Browser Extension
Open `chrome://extensions` (or your browser’s equivalent).
Enable **Developer Mode**.
Click **Load unpacked** → select the `extension/` folder.
Open the extension popup, set your backend URL (e.g., `http://localhost:8000`), and save.

🧠 How It Works
<details>
<summary>Click to expand technical architecture</summary>

## Detailed Logic and AI Interaction

This section provides a deeper dive into how the AI Commit Inspector processes code changes and interacts with the Large Language Model (LLM).

### Backend Service (`backend/main.py`)

The FastAPI backend orchestrates the entire analysis pipeline:

-   **Webhook Handling (`/webhook` endpoint):** Receives push events from GitLab. It validates the webhook secret and then queues the analysis as a background task to avoid blocking the webhook response.
-   **Direct Analysis (`/analyze/{commit_sha}` endpoint):** Allows triggering an analysis for a specific commit and project path directly, bypassing the need for a GitLab webhook. This is useful for manual re-analysis or integration with other tools.
-   **Analysis Pipeline (`run_analysis_pipeline` and `run_analysis_pipeline_from_commit` functions):** This is the core logic where the AI interaction happens.
    1.  **Webhook Processing (`webhook_handler.process_push_event`):** Extracts essential commit context (project ID, SHA, repo URL, branch) and the raw diff content from the GitLab payload.
    2.  **Concurrent Operations (SAST & RAG):** To optimize performance, two key operations run concurrently:
        -   **SAST Integration (`sast_integration.get_sast_issues`):** This module is responsible for identifying potential security vulnerabilities. It constructs a specific prompt using `prompt_builder.build_sast_prompt` that includes the code diff. This prompt is then sent to the Ollama LLM (`ollama_client.generate_text`). The LLM is instructed to return its findings as a JSON array of issues, which are then parsed and structured.
        -   **Context Retrieval (RAG - `retriever.query_index`):** To overcome LLM context window limitations and provide relevant background, this component retrieves similar code snippets from a ChromaDB vector store. It takes the current diff content, generates an embedding for it using the Ollama embedding model (`ollama_client.generate_embedding` via `embedder.get_embeddings`), and queries the vector database for the most relevant stored code chunks. These retrieved documents provide additional context to the LLM.
    3.  **Main LLM Query (`prompt_builder.build_summary_prompt`):** Once the SAST issues and retrieved context are available, a comprehensive prompt is built. This prompt combines the original code diff, the relevant retrieved code context, and the identified SAST issues. This rich context allows the LLM to provide a more informed and accurate analysis.
    4.  **LLM Text Generation (`ollama_client.generate_text`):** The constructed prompt is sent to the configured Ollama model (e.g., `mistral`). The LLM processes this input and generates a detailed analysis report in markdown format.
    5.  **LLM Response Parsing (`llm_parser.parse_llm_markdown`):** The raw markdown output from the LLM is then parsed into a structured Python object (`ParsedLLMOutput`). This involves extracting content from predefined sections like "Summary of Changes," "Potential Issues and Risks," "Security Analysis," and "Suggestions for Improvement," and cleaning up markdown formatting.
-   **Status and Report Endpoints:**
    -   `/status/{commit_sha}`: Provides the current analysis status (pending, in progress, complete, failed) and the structured results if available.
    -   `/stats/{commit_sha}`: Renders a detailed HTML report of the analysis using Jinja2 templates.
-   **In-memory Storage:** For demonstration purposes, analysis results are stored in a simple in-memory dictionary (`analysis_status`). **Note:** This is not production-ready and would need to be replaced with a persistent and scalable data store (e.g., Redis, PostgreSQL) for real-world deployments.

### Ollama Client (`backend/ollama_client.py`)

This module acts as the interface to your local Ollama instance:

-   **`generate_text`:** Sends a given prompt to the Ollama API's chat endpoint and retrieves the LLM's text response. It includes retry logic to handle transient network issues or Ollama server unavailability.
-   **`generate_embedding` / `generate_embeddings_batch`:** Interacts with Ollama's embeddings endpoint to convert text into numerical vector representations. These embeddings are crucial for the RAG system to perform semantic searches.

### Prompt Builder (`backend/prompt_builder.py`)

This module is responsible for dynamically constructing the prompts sent to the LLM:

-   It uses Jinja2-like templates (stored in `backend/prompts/`) to define the structure of the prompts.
-   Functions like `build_summary_prompt`, `build_issue_analysis_prompt`, `build_conflict_resolution_prompt`, and `build_sast_prompt` inject relevant context (diffs, retrieved documents, SAST issues) into these templates, ensuring the LLM receives all necessary information for its analysis.

### LLM Parser (`backend/llm_parser.py`)

This module processes the raw markdown output from the LLM:

-   It uses regular expressions to reliably extract content from specific sections (e.g., "### Summary of Changes").
-   It cleans markdown formatting (like bolding, inline code, and code blocks) to provide clean, readable text for display.
-   It parses markdown lists into structured Python lists.

### Retriever (`backend/retriever.py`)

This module manages the Retrieval-Augmented Generation (RAG) component:

-   It uses `chromadb.PersistentClient` to interact with a local ChromaDB vector database, which stores embeddings of your codebase.
-   **`add_documents`:** When new code is indexed (e.g., during initial setup or as part of a larger indexing process), this method chunks the code (using `diff_extractor.chunk_python_file` for Python files to extract functions and classes) and adds these chunks' embeddings to the ChromaDB collection. It also maintains a mapping to the original "parent" documents.
-   **`query`:** Given a query (e.g., the current code diff), it finds the most semantically similar code chunks in the vector database. It then retrieves the full "parent" documents corresponding to these chunks, providing the LLM with broader context.
-   It utilizes `OllamaEmbeddingFunction` to integrate with the application's `Embedder` for generating embeddings.

### Embedder (`backend/embeddings/embedder.py`)

A simple singleton wrapper that provides a consistent interface for generating embeddings, abstracting away the underlying Ollama client.

### Diff Extractor (`backend/diff_extractor.py`)

This module intelligently extracts relevant code chunks from diffs:

-   For Python files, it attempts to use Python's Abstract Syntax Tree (AST) parsing (`_extract_python_chunks`) to identify and extract entire functions or classes that are affected by the diff. This provides the LLM with complete logical units of code rather than just raw diff lines.
-   For non-Python files or if AST parsing fails, it falls back to extracting raw "context hunks" (`_extract_context_hunks`) directly from the diff content.

### SAST Integration (`backend/sast_integration.py`)

This module leverages the LLM for dynamic Static Application Security Testing (SAST):

-   It takes a code diff and constructs a prompt (`prompt_builder.build_sast_prompt`) specifically designed to ask the LLM to identify security vulnerabilities within those changes.
-   It expects the LLM to return its findings in a strict JSON format, which is then parsed and validated.

### Browser Extension (`extension/` directory)

The browser extension is responsible for integrating the analysis results directly into the GitLab UI:

-   **`manifest.json`:** Defines the extension's metadata, permissions (e.g., `storage`, `notifications`), and `host_permissions` to allow communication with your GitLab instance and the backend service.
-   **`content_script.js`:** This script is injected into GitLab merge request and commit pages.
    -   It automatically detects the commit SHA from the page URL or DOM.
    -   It polls the backend's `/status/{commit_sha}` endpoint to check the analysis progress.
    -   If an analysis is not found, it triggers one via the backend's `/analyze/{commit_sha}` endpoint.
    -   It dynamically creates and injects the AI analysis UI directly onto the GitLab page, displaying the summary, risks, security analysis, and suggestions. It also provides a "View Full Report" button to expand the detailed analysis.
-   **`background.js`:** Runs in the background and handles cross-extension communication:
    -   Listens for messages from `content_script.js` (e.g., when an analysis is complete or fails).
    -   On completion, it stores the full analysis data in the browser's local storage and opens the detailed report in a new tab using the backend's `/stats/{commit_sha}` endpoint.
    -   Displays browser notifications to alert the user about analysis status.
-   **`popup.js`:** Controls the UI for the extension's browser toolbar popup:
    -   Allows users to configure the backend service URL.
    -   Displays the connection status to the backend.
    -   Shows a summary of the latest analysis report (fetched from local storage) directly in the popup.
-   **`options.js`:** Manages the "Advanced Settings" page for the extension:
    -   Enables users to define and manage "Custom Rules." These rules allow users to provide specific instructions to the AI for certain file patterns (e.g., "Pay extra attention to changes in `settings.py` for sensitive configurations").
    -   These custom rules are stored in the browser's synchronized storage (`chrome.storage.sync`) and can be enabled/disabled.
    -   The `content_script.js` would ideally fetch and apply these rules when building the prompt for the LLM, though the current implementation of `prompt_builder` doesn't explicitly fetch these rules from the extension's storage. This would be an area for future enhancement.

</details>

📂 Project Structure
```bash
.
├── backend/        # FastAPI backend + AI pipeline
├── extension/      # GitLab browser extension
├── .env.example
├── requirements.txt
└── README.md
```

## Full Installation Guide & Advanced Configuration

### Prerequisites

Before you begin, ensure you have the following installed and configured:

-   **Python 3.10+**
-   **Git**
-   **Ollama**: A running instance of Ollama. You can download it from [ollama.com](https://ollama.com).
    -   You will need to have a model pulled, for example: `ollama pull mistral`
-   **GitLab Account**: An account on your target GitLab instance with permissions to create projects and personal access tokens.
-   **A Web Browser**: A modern web browser that supports extensions, such as Google Chrome or Mozilla Firefox.

### Installation & Setup

Follow these steps to get the project running locally.

#### 1. Backend Setup

First, set up and configure the Python backend service.

**a. Clone the Repository**

```bash
git clone <your-repository-url>
cd <repository-name>
```

**b. Create a Virtual Environment**

It's highly recommended to use a virtual environment to manage dependencies.

```bash
python -m venv venv
source venv/bin/activate
# On Windows, use: venv\Scripts\activate
```

**c. Install Dependencies**

```bash
pip install -r requirements.txt
```

**d. Configure Environment Variables**

The backend is configured using environment variables. For local development, create a file named `.env` in the project root by copying the example file:

```bash
cp .env.example .env
```

Then, edit the `.env` file and add your specific values.

**Required `.env` variables:**
```env
# Your GitLab instance URL
GITLAB_URL="https://code.drupart.com.tr"

# Your GitLab Personal Access Token with 'api' scope
GITLAB_PRIVATE_TOKEN="your_gitlab_private_token"

# A secret string for securing your webhook
GITLAB_WEBHOOK_SECRET="a-very-strong-and-unique-secret"

# The Ollama API URL
OLLAMA_API_URL="http://localhost:11434"

# The Ollama model to use for analysis
OLLAMA_MODEL="mistral"
```

#### 2. Browser Extension Setup

**a. Load the Extension**

1.  Open your browser (e.g., Chrome).
2.  Navigate to the extensions management page (`chrome://extensions`).
3.  Enable **"Developer mode"** using the toggle switch.
4.  Click the **"Load unpacked"** button.
5.  In the file dialog, select the `extension` folder from this project's directory.

**b. Configure the Extension**

1.  Click on the AI Commit Inspector icon in your browser's toolbar to open the popup.
2.  In the **"Backend URL"** field, enter the URL where your backend service will be running (e.g., `http://localhost:8000`).
3.  Click **"Save"**. The status should update to "Backend Connected" once the backend is running.

### Running the Backend

With the configuration in place, you can now run the backend server.

From the project's root directory (with your virtual environment activated):

```bash
uvicorn backend.main:app --reload --port 8000
```

The server will start on `http://localhost:8000`. The `--reload` flag will automatically restart the server when you make code changes.

### Usage

To see the AI Commit Inspector in action:

#### 1. Configure a GitLab Webhook

1.  Navigate to your project in GitLab.
2.  Go to **Settings > Webhooks**.
3.  **URL**: Enter the publicly accessible URL of your backend, followed by `/webhook`. If you are running locally, you might need to use a tool like `ngrok` to expose your `localhost:8000` to the internet (e.g., `https://<ngrok-id>.ngrok.io/webhook`).
4.  **Secret token**: Enter the same secret you defined in your `.env` file for `GITLAB_WEBHOOK_SECRET`.
5.  **Trigger**: Select the events that should trigger the analysis. "Push events" and "Merge request events" are good choices.
6.  Click **"Add webhook"**.

#### 2. Trigger an Analysis

Push a commit to a branch or open a new merge request in your configured GitLab project.

#### 3. View the Results

Navigate to the commit or merge request page in GitLab. The browser extension will automatically detect the page and inject the analysis UI, showing the status and the final report from the AI.

### Advanced Configuration

-   **Custom Rules**: Click the extension icon and go to "Advanced Settings" to create custom rules that provide specific instructions to the AI for certain files.
-   **Ollama Settings**: You can change the Ollama API URL and the embedding model used for RAG by setting the `OLLAMA_API_URL` and `OLLAMA_EMBED_MODEL` environment variables.
-   **Vector DB**: The ChromaDB path and other RAG settings can be configured via environment variables in `backend/config.py`.

🖼 Screenshots
In-GitLab MR View	Full Report Page

🤝 Contributing
Pull requests welcome! For major changes, open an issue first to discuss.
Don’t forget to update tests and docs when adding features.

## 📜 License


**You are free to:**
- **Share** — copy and redistribute the material in any medium or format  
- **Adapt** — remix, transform, and build upon the material  

**Under the following terms:**
- **Attribution** — give appropriate credit, link to the license, and indicate changes.  
- **NonCommercial** — you may not use the material for commercial purposes.  

Full license text: [CC BY-NC 4.0 Legal Code](https://creativecommons.org/licenses/by-nc/4.0/legalcode)



<p align="center">
  <a href="https://github.com/dhia-mahdaoui/AI-Commit-Inspector-for-GitLab">
    AI Commit Inspector for GitLab
  </a> © 2025 by 
  <a href="https://www.linkedin.com/in/dhia-mahdaoui">Dhia Eddine Mahdaoui</a> 
  is licensed under 
  <a href="https://creativecommons.org/licenses/by-nc/4.0/">CC BY-NC 4.0</a>
</p>

<p align="center">
  <a href="https://creativecommons.org/licenses/by-nc/4.0/">
    <img src="https://mirrors.creativecommons.org/presskit/icons/cc.svg" alt="Creative Commons" width="40">
    <img src="https://mirrors.creativecommons.org/presskit/icons/by.svg" alt="Attribution" width="40">
    <img src="https://mirrors.creativecommons.org/presskit/icons/nc.svg" alt="NonCommercial" width="40">
  </a>
</p>

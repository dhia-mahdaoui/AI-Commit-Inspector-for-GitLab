import asyncio
import gitlab
from fastapi import FastAPI, Request, HTTPException, BackgroundTasks
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from typing import Dict, Any, List
from pydantic import BaseModel

from . import config
from .utils.logger import get_logger
from .utils.models import StatusResponse, LLMResponse, Issue, ParsedLLMOutput, CommitContext, DiffChunk
from .utils.helpers import get_gitlab_client
from . import webhook_handler
from . import sast_integration
from . import retriever
from . import prompt_builder
from . import llm_parser
from fastapi.middleware.cors import CORSMiddleware
from .ollama_client import OllamaClient

# Initialize FastAPI app and logger
app = FastAPI(
    title="AI Commit Inspector",
    description="An AI-powered service to analyze code changes from GitLab.",
    version="0.1.0",
)
logger = get_logger(__name__)

# --- Template and Static File Setup ---
templates = Jinja2Templates(directory="backend/templates")
app.mount("/static", StaticFiles(directory="backend/static"), name="static")

# Configure CORS
origins = [
    "http://localhost",
    "http://localhost:8000",
    config.GITLAB_URL, # Allow requests from the GitLab domain
    "chrome-extension://*", # Allow all Chrome extensions to connect
    "moz-extension://*", # Allow all Firefox extensions to connect
    "ms-browser-extension://*", # Allow all Edge extensions to connect
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- In-memory Storage ---
# WARNING: This is for demonstration purposes only and is NOT production-ready.
# 1. Lack of Persistence: All analysis data is lost if the server restarts.
# 2. Scalability Issues: Cannot be shared across multiple server instances.
# 3. Memory Leaks: The dictionary will grow indefinitely, consuming memory.
# For a production environment, replace this with a persistent and scalable
# data store like Redis (for caching/queuing) or a database (like PostgreSQL).
analysis_status: Dict[str, Dict[str, Any]] = {}


class AnalyzeRequest(BaseModel):
    project_path: str


async def run_analysis_pipeline_from_commit(commit_sha: str, project_path: str):
    """
    A modified analysis pipeline that fetches commit data directly from GitLab.
    """
    logger.info(f"Starting direct analysis for commit: {commit_sha} in project {project_path}")
    analysis_status[commit_sha] = {"status": "in_progress", "analysis": None, "error_message": None}

    try:
        gl = get_gitlab_client()
        project = gl.projects.get(project_path)
        commit = project.commits.get(commit_sha)
        diffs = commit.diff()

        diff_chunks = []
        if diffs:
            for diff_item in diffs:
                chunk = DiffChunk(
                    file_path=diff_item['new_path'],
                    diff_content=diff_item['diff']
                )
                diff_chunks.append(chunk)

        commit_context = CommitContext(
            project_id=project.id,
            commit_sha=commit_sha,
            repo_url=project.web_url,
            repo_name=project.path_with_namespace,
            branch_name="unknown",  # Not available in this context
            diffs=diff_chunks,
        )

        # The rest of the pipeline is the same
        diff_content_for_query = "\n".join([d.diff_content for d in commit_context.diffs])
        sast_task = sast_integration.get_sast_issues(diff_content_for_query)
        retriever_task = asyncio.to_thread(retriever.query_index, diff_content_for_query)

        sast_issues, retrieved_docs = await asyncio.gather(sast_task, retriever_task)

        if not diff_content_for_query.strip():
            llm_response = LLMResponse(
                analysis=ParsedLLMOutput(
                    summary_of_changes="No discernible code changes found.",
                    potential_issues_and_risks=[],
                    security_analysis="",
                    suggestions_for_improvement=[]
                ),
                raw_output="No diff content.",
                sast_issues=sast_issues
            )
        else:
            prompt = prompt_builder.build_summary_prompt(
                diff_hunk=diff_content_for_query,
                retrieved_docs=retrieved_docs,
                sast_issues=sast_issues
            )
            ollama_client = OllamaClient()
            llm_summary_text = await asyncio.to_thread(ollama_client.generate_text, prompt)
            parsed_analysis = llm_parser.parse_llm_markdown(llm_summary_text)
            llm_response = LLMResponse(
                analysis=parsed_analysis,
                raw_output=llm_summary_text,
                sast_issues=sast_issues
            )

        analysis_status[commit_sha] = {"status": "complete", "analysis": llm_response}
        logger.info(f"Direct analysis complete for commit: {commit_sha}")

    except Exception as e:
        logger.error(f"Direct analysis pipeline failed for commit {commit_sha}: {e}", exc_info=True)
        analysis_status[commit_sha] = {"status": "failed", "error_message": str(e)}


async def run_analysis_pipeline(commit_sha: str, payload: Dict[str, Any]):
    """
    The main analysis pipeline for processing a single commit from a webhook.
    """
    logger.info(f"Starting analysis for commit: {commit_sha}")
    analysis_status[commit_sha] = {"status": "in_progress", "analysis": None, "error_message": None}

    try:
        # Step 1: Process the webhook to get commit context and diffs.
        # This is a blocking call, so it's run in a thread to not block the event loop.
        logger.info(f"[{commit_sha}] Step 1: Processing webhook and extracting diffs...")
        commit_context = await asyncio.to_thread(webhook_handler.process_push_event, payload)
        logger.info(f"Successfully processed webhook for commit {commit_context.commit_sha}.")

        # OPTIMIZATION: Run SAST scan and context retrieval concurrently.
        # These two operations are I/O-bound and independent of each other.
        # Running them in parallel reduces total pipeline latency.
        logger.info(f"[{commit_sha}] Steps 2 & 3: Running SAST scan and retrieving context concurrently...")

        # Create coroutines for the tasks that will be run concurrently
        diff_content_for_query = "\n".join([d.diff_content for d in commit_context.diffs])
        sast_task = sast_integration.get_sast_issues(diff_content_for_query) # sast_integration.get_sast_issues is now an async function
        retriever_task = asyncio.to_thread(retriever.query_index, diff_content_for_query)

        # Execute both tasks in parallel and wait for their results
        sast_issues, retrieved_docs = await asyncio.gather(sast_task, retriever_task)
        logger.info(f"[{commit_sha}] SAST scan found {len(sast_issues)} issues. Retriever found {len(retrieved_docs)} documents.")

        # Step 4: Build the prompt and query the LLM
        if not diff_content_for_query.strip():
            logger.warning(f"[{commit_sha}] No diff content found. Skipping LLM analysis.")
            llm_response = LLMResponse(
                analysis=ParsedLLMOutput(
                    summary_of_changes="No discernible code changes found for this commit.",
                    potential_issues_and_risks=[],
                    security_analysis="",
                    suggestions_for_improvement=[]
                ),
                raw_output="No commit diffs were available for analysis. This might be an empty commit or an issue with diff extraction.",
                sast_issues=sast_issues
            )
        else:
            # Step 4: Build the prompt and query the LLM
            logger.info(f"[{commit_sha}] Step 4: Building prompt and querying LLM...")
            prompt = prompt_builder.build_summary_prompt(
                diff_hunk=diff_content_for_query,
                retrieved_docs=retrieved_docs,
                sast_issues=sast_issues
            )

            ollama_client = OllamaClient()
            llm_summary_text = await asyncio.to_thread(ollama_client.generate_text, prompt)

            # Step 5: Parse the LLM's response
            logger.info(f"[{commit_sha}] Step 5: Parsing LLM response...")
            parsed_analysis = llm_parser.parse_llm_markdown(llm_summary_text)

            llm_response = LLMResponse(
                analysis=parsed_analysis,
                raw_output=llm_summary_text,
                sast_issues=sast_issues
            )

        # Store the final, successful result
        analysis_status[commit_sha] = {"status": "complete", "analysis": llm_response}
        logger.info(f"Analysis complete for commit: {commit_sha}")

    except Exception as e:
        logger.error(f"Analysis pipeline failed for commit {commit_sha}: {e}", exc_info=True)
        analysis_status[commit_sha] = {"status": "failed", "error_message": str(e)}


@app.post("/webhook", status_code=202)
async def receive_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Receives GitLab webhook events, validates them, and queues the analysis.
    """
    gitlab_token = request.headers.get("X-Gitlab-Token")
    if config.GITLAB_WEBHOOK_SECRET and gitlab_token != config.GITLAB_WEBHOOK_SECRET:
        logger.warning("Received webhook with invalid secret token.")
        raise HTTPException(status_code=403, detail="Invalid secret token")

    try:
        payload = await request.json()
    except Exception:
        logger.error("Failed to parse webhook JSON payload.")
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    commit_sha = payload.get("after")
    if not commit_sha or commit_sha == "0000000000000000000000000000000000000000":
        logger.info("Webhook skipped: not a valid commit push event.")
        return {"status": "skipped", "reason": "No valid commit SHA in payload."}

    logger.info(f"Webhook received for commit: {commit_sha}. Queuing for analysis.")
    analysis_status[commit_sha] = {"status": "pending", "analysis": None, "error_message": None}

    background_tasks.add_task(run_analysis_pipeline, commit_sha, payload)

    return {"status": "queued", "commit_sha": commit_sha}


@app.post("/analyze/{commit_sha}", status_code=202)
async def analyze_commit_directly(commit_sha: str, request: AnalyzeRequest, background_tasks: BackgroundTasks):
    """
    Triggers an analysis for a specific commit SHA and project path,
    bypassing the need for a webhook.
    """
    if commit_sha in analysis_status and analysis_status[commit_sha]["status"] in ["in_progress", "complete"]:
        return {"status": "already_processed", "commit_sha": commit_sha}

    logger.info(f"Direct analysis request for commit: {commit_sha} in project {request.project_path}")
    analysis_status[commit_sha] = {"status": "pending", "analysis": None, "error_message": None}

    background_tasks.add_task(run_analysis_pipeline_from_commit, commit_sha, request.project_path)

    return {"status": "queued", "commit_sha": commit_sha}


@app.get("/status/{commit_sha}", response_model=StatusResponse)
async def get_analysis_status(commit_sha: str):
    """
    Returns the analysis status and results for a given commit SHA.
    """
    status_info = analysis_status.get(commit_sha)
    if not status_info:
        raise HTTPException(status_code=404, detail=f"Analysis for commit SHA '{commit_sha}' not found.")

    return StatusResponse(commit_sha=commit_sha, **status_info)


@app.get("/stats/{commit_sha}", response_class=HTMLResponse)
async def get_analysis_report_html(request: Request, commit_sha: str):
    """
    Returns a detailed HTML report for a given commit SHA using a template.
    """
    status_info = analysis_status.get(commit_sha)
    if not status_info:
        return templates.TemplateResponse("error.html", {"request": request, "message": "Analysis not found."}, status_code=404)

    if status_info["status"] != "complete":
        return templates.TemplateResponse("error.html", {"request": request, "message": f"Analysis for {commit_sha[:7]} is {status_info['status']}."})

    return templates.TemplateResponse("full_report.html", {
        "request": request,
        "commit_sha": commit_sha,
        "analysis": status_info["analysis"]
    })


@app.on_event("startup")
async def startup_event():
    logger.info("AI Commit Inspector service starting up.")

@app.get("/")
async def root():
    return {"message": "AI Commit Inspector service is running. Use /webhook for events or /status/{commit_sha} for analysis status."}

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("AI Commit Inspector service shutting down.")

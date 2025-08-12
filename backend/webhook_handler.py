import gitlab

from . import config
from .utils.logger import get_logger
from .utils.models import CommitContext, DiffChunk
from .utils.helpers import get_gitlab_client

logger = get_logger(__name__)

def process_push_event(payload: dict) -> CommitContext:
    """
    Processes a GitLab push event payload.
    - Extracts repository and commit information.
    - Fetches commit diffs from the GitLab API.
    - Returns a structured CommitContext object.
    """
    commit_sha = payload.get("after")
    project_id = payload.get("project", {}).get("id")
    repo_url = payload.get("project", {}).get("web_url")
    repo_name = payload.get("project", {}).get("path_with_namespace")
    branch_name = payload.get("ref", "refs/heads/main").split("/")[-1]

    if not all([commit_sha, project_id, repo_url, repo_name]):
        raise ValueError("Webhook payload is missing required fields for a push event (commit_sha, project_id, etc.).")

    logger.info(f"Processing push event for commit {commit_sha} in project '{repo_name}'")

    try:
        gl = get_gitlab_client()
        project = gl.projects.get(project_id)
        commit = project.commits.get(commit_sha)

        # Fetch the diff for the commit
        diffs = commit.diff()

        diff_chunks = []
        if not diffs:
            logger.warning(f"No diffs found for commit {commit_sha}. This might be an empty commit.")
        else:
            for diff_item in diffs:
                chunk = DiffChunk(
                    file_path=diff_item['new_path'],
                    diff_content=diff_item['diff']
                )
                diff_chunks.append(chunk)
                logger.info(f"Diff content for {chunk.file_path} (length: {len(chunk.diff_content)}):\n{chunk.diff_content}") # Log full diff content
            logger.info(f"Extracted {len(diff_chunks)} diff chunks for commit {commit_sha}.")

        return CommitContext(
            project_id=project_id,
            commit_sha=commit_sha,
            repo_url=repo_url,
            repo_name=repo_name,
            branch_name=branch_name,
            diffs=diff_chunks,
        )

    except gitlab.exceptions.GitlabError as e:
        logger.error(f"A GitLab API error occurred while processing commit {commit_sha}: {e}", exc_info=True)
        raise  # Re-raise to be caught by the pipeline runner
    except Exception as e:
        logger.error(f"An unexpected error occurred in webhook handler for commit {commit_sha}: {e}", exc_info=True)
        raise

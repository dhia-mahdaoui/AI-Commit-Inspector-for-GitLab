import pytest
import asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import MagicMock, patch

from backend.main import app  # Import the FastAPI app
from backend.utils.models import CommitContext, DiffChunk

# --- Mock Data ---

MOCK_WEBHOOK_PAYLOAD = {
    "after": "a_real_commit_sha_1234567890abcdef",
    "project": {
        "id": 123,
        "web_url": config.GITLAB_URL + "/test/repo",
        "path_with_namespace": "test/repo"
    },
    "ref": "refs/heads/main"
}

MOCK_LLM_RESPONSE_TEXT = """
## Summary of Changes
This change adds a new feature.

## Potential Issues & Risks
- This might break existing functionality.
- There is a performance concern.

## Security Analysis
A hardcoded secret was found.

## Suggestions for Improvement
- Use environment variables for secrets.
- Add more tests.
"""

MOCK_COMMIT_CONTEXT = CommitContext(
    project_id=123,
    commit_sha="a_real_commit_sha_1234567890abcdef",
    repo_url=config.GITLAB_URL + "/test/repo",
    repo_name="test/repo",
    branch_name="main",
    diffs=[DiffChunk(file_path="a.py", diff_content="...")]
)

# --- Tests ---

@pytest.mark.asyncio
@patch('backend.main.webhook_handler.process_push_event', return_value=MOCK_COMMIT_CONTEXT)
@patch('backend.main.sast_integration.get_sast_issues', return_value=[])
@patch('backend.main.retriever.query_index', return_value=["def old_function(): pass"])
@patch('backend.main.OllamaClient')
async def test_full_pipeline_integration(MockOllamaClient, mock_query_index, mock_get_sast_issues, mock_process_push_event):
    """
    Tests the full backend pipeline from webhook to status check.
    Mocks the main functions from each module to test their integration.
    """
    # Configure the mock OllamaClient instance
    mock_ollama_instance = MockOllamaClient.return_value
    mock_ollama_instance.generate_text.return_value = MOCK_LLM_RESPONSE_TEXT

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Trigger the webhook
        response = await client.post(
            "/webhook",
            json=MOCK_WEBHOOK_PAYLOAD,
            headers={"X-Gitlab-Token": config.GITLAB_WEBHOOK_SECRET}
        )
        assert response.status_code == 202
        assert response.json()["status"] == "queued"

        commit_sha = response.json()["commit_sha"]

        # 2. Poll the status endpoint until complete
        final_response = None
        for _ in range(10):  # Poll up to 10 times (5 seconds total)
            await asyncio.sleep(0.5)
            response = await client.get(f"/status/{commit_sha}")
            if response.json()["status"] == "complete":
                final_response = response.json()
                break

        assert final_response is not None, "Pipeline did not complete in time."

        # 3. Assert the final response
        assert final_response["status"] == "complete"
        assert final_response["analysis"] is not None

        analysis = final_response["analysis"]
        assert analysis["raw_output"] == MOCK_LLM_RESPONSE_TEXT

        parsed = analysis["analysis"]
        assert parsed["summary_of_changes"] == "This change adds a new feature."
        assert "This might break existing functionality." in parsed["potential_issues_and_risks"]
        assert len(parsed["suggestions_for_improvement"]) == 2

        # 4. Assert that the mocked functions were called
        mock_process_push_event.assert_called_once_with(MOCK_WEBHOOK_PAYLOAD)
        mock_get_sast_issues.assert_called_once_with(MOCK_COMMIT_CONTEXT.project_id)
        mock_query_index.assert_called_once()
        mock_ollama_instance.generate_text.assert_called_once()

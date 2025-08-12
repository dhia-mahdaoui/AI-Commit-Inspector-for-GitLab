import gitlab
from .. import config
from ..utils.logger import get_logger

logger = get_logger(__name__)

def get_gitlab_client():
    """Initializes and returns a GitLab API client."""
    gl = gitlab.Gitlab(config.GITLAB_URL, private_token=config.GITLAB_PRIVATE_TOKEN)
    # Optional: Verify authentication
    try:
        gl.auth()
        logger.info("Successfully authenticated with GitLab.")
    except gitlab.exceptions.GitlabAuthenticationError as e:
        logger.error(f"GitLab authentication failed: {e}")
        raise
    return gl

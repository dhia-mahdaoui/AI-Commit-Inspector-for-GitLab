from typing import List, Dict, Any
from ..utils.models import Issue
from ..utils.logger import get_logger

logger = get_logger(__name__)

def parse_vulnerability_findings(findings: List[Dict[str, Any]]) -> List[Issue]:
    """
    Parses a list of GitLab vulnerability findings (from the API) into a
    list of standardized Issue objects.
    """
    issues = []
    if not findings:
        return issues

    logger.info(f"Parsing {len(findings)} vulnerability findings...")
    for finding in findings:
        if not isinstance(finding, dict):
            logger.warning(f"Skipping a malformed finding of type {type(finding).__name__}.")
            continue

        try:
            location = finding.get('location', {})
            file_path = location.get('file')
            line = location.get('start_line')

            # A finding is not useful without a specific location
            if not all([file_path, line]):
                logger.warning(f"Skipping vulnerability finding due to missing location data: {finding.get('id')}")
                continue

            # Use description, fall back to title, then a generic message
            description = finding.get('description') or finding.get('title') or "No description provided."

            issue = Issue(
                file_path=file_path,
                line=int(line),
                severity=finding.get('severity', 'unknown').lower(),
                description=description,
                rule_id=str(finding.get('id')) if finding.get('id') is not None else None,
                tool='gitlab_secret_detection'
            )
            issues.append(issue)
        except (TypeError, ValueError) as e:
            logger.error(f"Failed to parse a valid-looking vulnerability finding: {finding}. Error: {e}", exc_info=True)
            continue

    logger.info(f"Successfully parsed {len(issues)} issues from the findings.")
    return issues

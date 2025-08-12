from typing import List, Dict, Any

import gitlab

from ..utils.helpers import get_gitlab_client
from ..utils.logger import get_logger

logger = get_logger(__name__)


def get_secret_detection_findings(project_id: int) -> List[Dict[str, Any]]:
    """
    Fetches secret detection findings for a given project using the GitLab REST API
    via direct HTTP GET requests.
    """
    try:
        gl_rest = get_gitlab_client()
        
        all_findings = []
        page = 1
        per_page = 50 # Max per_page for GitLab API is 100

        while True:
            # Construct query parameters for the API call
            query_params = {
                'report_type': 'secret_detection',
                'scope': 'all',
                'page': page,
                'per_page': per_page
            }

            # Make a direct HTTP GET request to the vulnerability findings endpoint
            # The endpoint is /projects/:id/vulnerabilities
            response = gl_rest.http_get(f'/projects/{project_id}/vulnerabilities', query_params=query_params)
            findings_page = response.json() # http_get returns a requests.Response object

            if not findings_page:
                break
            
            for finding_data in findings_page:
                # Map REST API response to the expected format
                location = {}
                if 'raw_metadata' in finding_data and 'location' in finding_data['raw_metadata']:
                    raw_location = finding_data['raw_metadata']['location']
                    location = {
                        "file": raw_location.get('file'),
                        "startLine": raw_location.get('start_line'),
                        "endLine": raw_location.get('end_line'),
                        "vulnerableCode": raw_location.get('vulnerable_code')
                    }

                all_findings.append({
                    "id": finding_data.get('id'),
                    "title": finding_data.get('name'),
                    "description": finding_data.get('description'),
                    "severity": finding_data.get('severity').upper() if finding_data.get('severity') else None,
                    "state": finding_data.get('state').upper() if finding_data.get('state') else None,
                    "confidence": finding_data.get('confidence').upper() if finding_data.get('confidence') else None,
                    "solution": finding_data.get('solution'),
                    "identifiers": [{"name": ident.get('name'), "url": ident.get('url')} for ident in finding_data.get('identifiers', [])],
                    "location": location
                })
            
            # Check for next page using response headers
            # GitLab API typically uses X-Next-Page or Link header for pagination
            # For simplicity, if the number of findings returned is less than per_page, assume it's the last page.
            if len(findings_page) < per_page:
                break
            
            page += 1

        logger.info(f"Successfully fetched {len(all_findings)} secret detection findings for project {project_id} via REST API.")
        return all_findings

    except gitlab.exceptions.GitlabError as e:
        logger.error(f"GitLab API error while fetching findings for project {project_id}: {e}", exc_info=True)
        return []
    except Exception as e:
        logger.error(f"An unexpected error occurred while fetching findings for project {project_id}: {e}", exc_info=True)
        return []

import pytest
from backend.sast.parse_report import parse_vulnerability_findings
from backend.utils.models import Issue

# --- Mock Data ---

MOCK_FINDING_VALID = {
    "id": 123,
    "title": "Hardcoded AWS Access Key",
    "description": "A hardcoded AWS access key ID was found.",
    "severity": "critical",
    "location": {
        "file": "src/config/aws.py",
        "start_line": 25
    },
    "identifiers": [{"type": "gitleaks_rule_id", "name": "AWS Access Key"}]
}

MOCK_FINDING_MISSING_LOCATION = {
    "id": 124,
    "title": "Some other finding",
    "description": "This one is missing location data.",
    "severity": "high"
}

MOCK_FINDING_MISSING_LINE = {
    "id": 125,
    "title": "Finding with file but no line",
    "description": "Location data is incomplete.",
    "severity": "medium",
    "location": {
        "file": "src/utils.py"
    }
}

MOCK_FINDINGS_LIST = [
    MOCK_FINDING_VALID,
    MOCK_FINDING_MISSING_LOCATION,
    MOCK_FINDING_MISSING_LINE
]

# --- Tests ---

def test_parse_valid_finding():
    """Tests that a valid finding is parsed into an Issue object correctly."""
    issues = parse_vulnerability_findings([MOCK_FINDING_VALID])
    assert len(issues) == 1
    issue = issues[0]
    assert isinstance(issue, Issue)
    assert issue.file_path == "src/config/aws.py"
    assert issue.line == 25
    assert issue.severity == "critical"
    assert issue.description == "A hardcoded AWS access key ID was found."
    assert issue.tool == "gitlab_secret_detection"
    assert issue.rule_id == '123'

def test_parse_skips_finding_with_missing_location():
    """Tests that a finding with a completely missing 'location' key is skipped."""
    issues = parse_vulnerability_findings([MOCK_FINDING_MISSING_LOCATION])
    assert len(issues) == 0

def test_parse_skips_finding_with_incomplete_location():
    """Tests that a finding with a location object missing 'file' or 'start_line' is skipped."""
    issues = parse_vulnerability_findings([MOCK_FINDING_MISSING_LINE])
    assert len(issues) == 0

def test_parse_mixed_valid_and_invalid_findings():
    """Tests a list containing both valid and invalid findings."""
    issues = parse_vulnerability_findings(MOCK_FINDINGS_LIST)
    assert len(issues) == 1
    assert issues[0].file_path == "src/config/aws.py"

def test_parse_empty_list():
    """Tests that an empty list of findings results in an empty list of issues."""
    issues = parse_vulnerability_findings([])
    assert len(issues) == 0

def test_parse_with_non_dict_item_in_list():
    """Tests that the parser can handle malformed items in the findings list."""
    bad_list = [MOCK_FINDING_VALID, "not_a_dict", None]
    issues = parse_vulnerability_findings(bad_list)
    assert len(issues) == 1 # Should gracefully skip the bad entries
    assert issues[0].rule_id == '123'

// content_script.js

// Configuration
const POLLING_INTERVAL = 5000; // 5 seconds
let backendUrl = "http://localhost:8000"; // Default value

// Load the backend URL from storage at the beginning
chrome.storage.sync.get({ backendUrl: 'http://localhost:8000' }, (result) => {
    if (result.backendUrl) {
        backendUrl = result.backendUrl;
        console.log(`AI Inspector: Backend URL set to ${backendUrl}`);
    }
});

/**
 * Extracts the relevant commit SHA from the current GitLab page.
 * Supports both commit pages and merge request pages.
 * @returns {string|null} The commit SHA or null if not found.
 */
function getCommitSha() {
    const path = window.location.pathname;
    const commitRegex = /\/commit\/([a-f0-9]{40})/;
    const mrRegex = /\/merge_requests\/(\d+)/;

    // 1. Check for a direct commit page URL
    let match = path.match(commitRegex);
    if (match && match[1]) {
        console.log("AI Inspector: Detected a commit page.");
        return match[1];
    }

    // 2. Check for a Merge Request page URL and find the latest commit SHA in the DOM
    match = path.match(mrRegex);
    if (match) {
        console.log("AI Inspector: Detected a Merge Request page.");
        // GitLab MR pages often show the latest commit in several places. We try a few selectors.
        // 1. Try to find the commit SHA from the "Copy commit SHA" button's data attribute.
        const copyShaButton = document.querySelector('button[title="Copy commit SHA"]');
        if (copyShaButton && copyShaButton.dataset.clipboardText) {
            console.log("AI Inspector: Found commit SHA from copy button.");
            return copyShaButton.dataset.clipboardText.trim();
        }

        // 2. Fallback: This selector targets the commit link in the "Commits" tab/dropdown.
        const commitLink = document.querySelector('.js-mr-commits-dropdown .commit-sha, .commits-dropdown .commit-sha');
        if (commitLink && commitLink.textContent) {
            console.log("AI Inspector: Found commit SHA in commits dropdown.");
            return commitLink.textContent.trim();
        }
        // 3. Fallback: Look for the commit hash in the main header of the MR.
        const headerCommitLink = document.querySelector('.detail-page-header-actions a.commit-sha');
        if (headerCommitLink && headerCommitLink.href) {
             const hrefMatch = headerCommitLink.href.match(commitRegex);
             if(hrefMatch && hrefMatch[1]) {
                console.log("AI Inspector: Found commit SHA in page header.");
                return hrefMatch[1];
             }
        }
        // 4. New fallback: Search for any element containing a 40-character SHA
        const allTextElements = document.querySelectorAll('body *:not(script):not(style)');
        for (const element of allTextElements) {
            if (element.textContent) {
                const textMatch = element.textContent.match(commitRegex);
                if (textMatch && textMatch[1]) {
                    console.log("AI Inspector: Found commit SHA by general text search.");
                    return textMatch[1];
                }
            }
        }

        console.error("AI Inspector: Could not find commit SHA on the Merge Request page. The UI structure may have changed.");
        return null;
    }

    console.log("AI Inspector: Not on a supported commit or MR page.");
    return null;
}

/**
 * Fetches the analysis status from the backend API.
 * @param {string} commitSha - The commit SHA to check.
 * @returns {Promise<object>} A promise that resolves to the analysis data.
 */
async function fetchAnalysis(commitSha) {
    try {
        const response = await fetch(`${backendUrl}/status/${commitSha}`);
        if (response.status === 404) {
            // If not found, trigger the analysis
            await triggerAnalysis(commitSha);
            return { status: 'pending', commit_sha: commitSha, error_message: 'Analysis not found, triggering now.' };
        }
        if (!response.ok) {
            throw new Error(`Backend returned an error: ${response.statusText}`);
        }
        return await response.json();
    } catch (error) {
        console.error("AI Inspector: Error fetching analysis:", error);
        return { status: 'error', error_message: `Could not connect to the backend at ${backendUrl}. Please ensure it is running.` };
    }
}

/**
 * Triggers the analysis on the backend.
 * @param {string} commitSha - The commit SHA to analyze.
 */
async function triggerAnalysis(commitSha) {
    try {
        const response = await fetch(`${backendUrl}/analyze/${commitSha}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ project_path: window.location.pathname.split('/-/')[0].substring(1) })
        });
        if (!response.ok) {
            throw new Error(`Backend returned an error: ${response.statusText}`);
        }
        console.log(`AI Inspector: Analysis triggered for commit ${commitSha}`);
    } catch (error) {
        console.error("AI Inspector: Error triggering analysis:", error);
    }
}

/**
 * Creates and injects the UI element for displaying the analysis.
 * @param {object} analysisData - The data returned from the backend.
 */
function displayAnalysis(analysisData, isInitialView = true) {
    let uiContainer = document.getElementById('ai-inspector-ui');

    if (!uiContainer) {
        uiContainer = document.createElement('div');
        uiContainer.id = 'ai-inspector-ui';
        uiContainer.className = 'ai-inspector-container';

        const targetElement = document.querySelector('.content-wrapper .content') || document.querySelector('#content-body');
        if (targetElement) {
            targetElement.prepend(uiContainer);
        } else {
            console.error("AI Inspector: Could not find a target element to inject the UI.");
            return;
        }
    }

    let content = '<h3>AI Commit Analysis</h3>';
    switch (analysisData.status) {
        case 'complete':
            const structuredAnalysis = analysisData.analysis.analysis;
            const commitSha = analysisData.commit_sha;

            if (!structuredAnalysis) {
                content += `<p>The LLM response could not be parsed. See raw output below:</p><div>${analysisData.analysis.raw_output.replace(/\n/g, '<br>')}</div>`;
                break;
            }

            if (isInitialView) {
                // Initial, collapsed view
                content += `
                    <div class="analysis-header">
                        <h2>Analysis Report for Commit <code>${commitSha.substring(0, 7)}</code></h2>
                    </div>
                    <div class="analysis-section">
                        <h3>Summary of Changes</h3>
                        <div class="summary-content">${structuredAnalysis.summary_of_changes}</div>
                    </div>
                    <div class="report-footer">
                        <button id="view-full-report-btn" class="ai-inspector-link">View Full Report</button>
                    </div>
                `;
            } else {
                // Expanded, full report view
                const sastIssues = analysisData.analysis.sast_issues || [];
                const risksHtml = '<ul>' + structuredAnalysis.potential_issues_and_risks.map(item => `<li>${item}</li>`).join('') + '</ul>';
                const suggestionsHtml = '<ul>' + structuredAnalysis.suggestions_for_improvement.map(item => `<li>${item}</li>`).join('') + '</ul>';
                let issuesHtml = '';

                if (sastIssues.length > 0) {
                    issuesHtml = '<h4>Detected Vulnerabilities</h4><ul>';
                    sastIssues.forEach(issue => {
                        const severityClass = `severity-${issue.severity.toLowerCase()}`;
                        issuesHtml += `<li class="${severityClass}"><strong>${issue.severity.toUpperCase()}</strong>: ${issue.description} (File: ${issue.file_path}, Line: ${issue.line})</li>`;
                    });
                    issuesHtml += '</ul>';
                } else {
                    issuesHtml = '<p>No specific vulnerabilities detected by SAST.</p>';
                }

                content += `
                    <div class="analysis-header">
                        <h2>Analysis Report for Commit <code>${commitSha.substring(0, 7)}</code></h2>
                    </div>
                    <div class="analysis-section">
                        <h3>Summary of Changes</h3>
                        <div class="summary-content">${structuredAnalysis.summary_of_changes}</div>
                    </div>
                    <div class="analysis-section">
                        <h3>Security Analysis</h3>
                        <p>${structuredAnalysis.security_analysis}</p>
                    </div>
                    <div class="analysis-section">${issuesHtml}</div>
                    <div class="analysis-section">
                        <h3>Potential Issues & Risks</h3>
                        ${risksHtml}
                    </div>
                    <div class="analysis-section">
                        <h3>Suggestions for Improvement</h3>
                        ${suggestionsHtml}
                    </div>
                     <div class="report-footer">
                        <a href="${backendUrl}/stats/${commitSha}" target="_blank" class="ai-inspector-link">Open in New Tab</a>
                    </div>
                `;
            }
            break;
        case 'in_progress':
        case 'pending':
            content += `<p><strong>Analysis is in progress...</strong> (Status: ${analysisData.status}). Auto-refreshing.</p>`;
            break;
        case 'not_found':
            content += `<p><strong>Analysis not found.</strong> This commit may not have been processed by the inspector.</p>`;
            break;
        case 'failed':
            content += `<p><strong>Analysis Failed:</strong> ${analysisData.error_message || 'An unknown error occurred.'}</p>`;
            break;
        case 'error':
            content += `<p><strong>Error:</strong> ${analysisData.error_message}</p>`;
            break;
        default:
            content += `<p>Loading AI analysis...</p>`;
    }

    uiContainer.innerHTML = content;

    if (analysisData.status === 'complete' && isInitialView) {
        const viewReportBtn = document.getElementById('view-full-report-btn');
        if (viewReportBtn) {
            viewReportBtn.addEventListener('click', () => {
                displayAnalysis(analysisData, false); // Re-render with the full view
            });
        }
    }
}

/**
 * Polls the backend for analysis results until a final status is reached.
 * @param {string} commitSha - The commit SHA to poll for.
 */
function pollForResults(commitSha) {
    let attempts = 0;
    const maxAttempts = 24; // Poll for a maximum of 2 minutes (24 * 5s)

    const poller = setInterval(async () => {
        attempts++;
        console.log(`AI Inspector: Polling for results (attempt ${attempts})...`);
        const result = await fetchAnalysis(commitSha);
        displayAnalysis(result);

        if (result.status === 'complete' || result.status === 'failed' || result.status === 'not_found' || attempts >= maxAttempts) {
            clearInterval(poller);
            if (result.status === 'complete') {
                chrome.runtime.sendMessage({
                    action: "analysisComplete",
                    commitSha: commitSha,
                    summary: result.analysis.analysis.summary_of_changes || "Analysis complete.",
                    analysisData: result // Send the full result object
                });
            } else if (result.status === 'failed') {
                chrome.runtime.sendMessage({
                    action: "analysisFailed",
                    commitSha: commitSha,
                    error: result.error_message || "Analysis failed."
                });
            }
            if (attempts >= maxAttempts) {
                console.log("AI Inspector: Polling timed out.");
            }
        }
    }, POLLING_INTERVAL);
}

/**
 * Main function to initialize the content script.
 */
function main() {
    // Use a small delay to ensure the GitLab page has finished rendering its dynamic content.
    setTimeout(() => {
        console.log("AI Inspector: Content script activated.");
        const commitSha = getCommitSha();
        if (commitSha) {
            console.log(`AI Inspector: Found commit SHA: ${commitSha}`);
            // Immediately display a pending status
            displayAnalysis({ status: 'pending', commit_sha: commitSha });
            // Start polling. The fetchAnalysis function will trigger the analysis if it's not found.
            pollForResults(commitSha);
        }
    }, 500);
}

main();

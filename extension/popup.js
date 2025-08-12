document.addEventListener('DOMContentLoaded', () => {
    const backendUrlInput = document.getElementById('backendUrl');
    const saveButton = document.getElementById('save');
    const statusDiv = document.getElementById('status');
    const optionsLink = document.getElementById('optionsLink');
    const reportDisplayDiv = document.getElementById('reportDisplay');

    // --- Backend Status Check ---
    const checkBackendStatus = (url) => {
        if (!url) {
            statusDiv.textContent = 'Backend URL not configured.';
            statusDiv.style.color = '#db5700'; // Orange color for warning
            return;
        }

        statusDiv.textContent = 'Checking connection...';
        statusDiv.style.color = '#555'; // Neutral color

        fetch(url, { method: 'GET', mode: 'cors', timeout: 5000 })
            .then(response => {
                statusDiv.textContent = 'Backend Connected';
                statusDiv.style.color = 'green';
            })
            .catch(error => {
                console.error('Backend connection failed:', error);
                statusDiv.textContent = 'Error: Cannot connect to backend.';
                statusDiv.style.color = 'red';
            });
    };

    // --- Display Analysis Report in Popup ---
    const displayAnalysisInPopup = (analysisData, backendUrl) => {
        if (!analysisData || !analysisData.analysis || !analysisData.analysis.analysis) {
            reportDisplayDiv.innerHTML = '<p>No analysis report available yet. Please visit a GitLab Merge Request or Commit page to trigger an analysis.</p>';
            return;
        }

        const structuredAnalysis = analysisData.analysis.analysis;
        const sastIssues = analysisData.analysis.sast_issues || [];
        const commitSha = analysisData.commit_sha;

        let content = `<h4>Analysis for Commit: ${commitSha.substring(0, 7)}...</h4>`;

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
            <div class="analysis-section">
                <h4>Summary of Changes</h4>
                <p class="summary-content">${structuredAnalysis.summary_of_changes}</p>
            </div>

            <div class="analysis-section">
                <h4>Security Analysis</h4>
                <p class="summary-content">${structuredAnalysis.security_analysis}</p>
            </div>

            <div class="analysis-section">
                ${issuesHtml}
            </div>

            <details class="ai-inspector-details analysis-section">
                <summary><strong>Potential Issues & Risks (${structuredAnalysis.potential_issues_and_risks.length})</strong></summary>
                ${risksHtml}
            </details>

            <details class="ai-inspector-details analysis-section">
                <summary><strong>Suggestions for Improvement (${structuredAnalysis.suggestions_for_improvement.length})</strong></summary>
                ${suggestionsHtml}
            </details>
            <p><a href="${backendUrl}/stats/${commitSha}" target="_blank" class="ai-inspector-link">View Full Report on Backend</a></p>
        `;
        reportDisplayDiv.innerHTML = content;
    };

    // --- Load settings and check status on popup open ---
    chrome.storage.sync.get({ backendUrl: 'http://localhost:8000' }, (result) => {
        const savedUrl = result.backendUrl;
        backendUrlInput.value = savedUrl;
        checkBackendStatus(savedUrl);
    });

    // Load latest analysis report
    chrome.storage.local.get('latestAnalysis', (result) => {
        // Pass the backendUrl to the display function
        chrome.storage.sync.get({ backendUrl: 'http://localhost:8000' }, (urlResult) => {
            displayAnalysisInPopup(result.latestAnalysis, urlResult.backendUrl);
        });
    });

    // --- Event Listeners ---
    saveButton.addEventListener('click', () => {
        const url = backendUrlInput.value.trim();
        if (url) {
            chrome.storage.sync.set({ backendUrl: url }, () => {
                statusDiv.textContent = 'URL Saved.';
                statusDiv.style.color = 'blue';
                setTimeout(() => {
                    checkBackendStatus(url);
                }, 1000);
            });
        }
    });

    if (optionsLink) {
        optionsLink.addEventListener('click', (e) => {
            e.preventDefault();
            if (chrome.runtime.openOptionsPage) {
                chrome.runtime.openOptionsPage();
            } else {
                window.open(chrome.runtime.getURL('options.html'));
            }
        });
    }
});

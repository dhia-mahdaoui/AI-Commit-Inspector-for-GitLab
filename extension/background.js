// background.js

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
    if (request.action === "analysisComplete") {
        // Store the full analysis data in local storage
        chrome.storage.local.set({ latestAnalysis: request.analysisData }, () => {
            console.log("AI Inspector: Analysis data saved to local storage.");
        });

        // Fetch backendUrl and open the report in a new tab
        chrome.storage.sync.get({ backendUrl: 'http://localhost:8000' }, (result) => {
            const reportUrl = `${result.backendUrl}/stats/${request.analysisData.commit_sha}`;
            chrome.tabs.create({ url: reportUrl });
        });

        chrome.notifications.create({
            type: "basic",
            iconUrl: "images/icon48.png",
            title: "AI Commit Inspector",
            message: `Analysis for commit ${request.analysisData.commit_sha.substring(0, 7)}... is complete!`,
            priority: 2
        });
    } else if (request.action === "analysisFailed") {
        chrome.notifications.create({
            type: "basic",
            iconUrl: "images/icon48.png",
            title: "AI Commit Inspector",
            message: `Analysis for commit ${request.commitSha.substring(0, 7)}... failed: ${request.error}`,
            priority: 2
        });
    }
});

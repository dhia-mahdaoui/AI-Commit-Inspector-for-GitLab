document.addEventListener('DOMContentLoaded', () => {
    // --- Element References ---
    const ruleForm = document.getElementById('rule-form');
    const ruleList = document.getElementById('rule-list');
    const ruleIdInput = document.getElementById('rule-id');
    const ruleNameInput = document.getElementById('rule-name');
    const filePatternInput = document.getElementById('file-pattern');
    const rulePromptInput = document.getElementById('rule-prompt');
    const formTitle = document.getElementById('form-title');
    const cancelEditButton = document.getElementById('cancel-edit');

    // --- Data Access ---
    const getRules = (callback) => {
        chrome.storage.sync.get({ rules: [] }, (data) => callback(data.rules));
    };

    const saveRules = (rules, callback) => {
        chrome.storage.sync.set({ rules }, () => {
            if (chrome.runtime.lastError) console.error('Error saving rules:', chrome.runtime.lastError);
            else if (callback) callback();
        });
    };

    // --- Utility ---
    const escapeHTML = (str) => {
        if (!str) return '';
        return str.replace(/[&<>"']/g, (match) => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
        }[match]));
    };

    // --- DOM Manipulation (Optimized) ---
    const updateNoRulesMessage = () => {
        const message = ruleList.querySelector('.no-rules-message');
        const hasItems = !!ruleList.querySelector('.rule-item');
        if (message) message.style.display = hasItems ? 'none' : 'block';
    };

    const buildRuleElement = (rule) => {
        const ruleItem = document.createElement('div');
        ruleItem.className = `rule-item ${!rule.enabled ? 'disabled' : ''}`;
        ruleItem.dataset.id = rule.id;
        ruleItem.innerHTML = `
            <div class="rule-item-details">
                <p class="rule-item-name">${escapeHTML(rule.name)}</p>
                <span class="rule-item-pattern">${escapeHTML(rule.pattern)}</span>
            </div>
            <div class="rule-item-actions">
                <label class="toggle-switch">
                    <input type="checkbox" class="toggle-enabled" ${rule.enabled ? 'checked' : ''}>
                    <span class="slider"></span>
                </label>
                <button class="btn btn-secondary edit-btn">Edit</button>
                <button class="btn btn-danger delete-btn">Delete</button>
            </div>`;
        return ruleItem;
    };

    const addRuleToDOM = (rule) => {
        const ruleElement = buildRuleElement(rule);
        if (rule.enabled) {
            ruleList.prepend(ruleElement);
        } else {
            ruleList.appendChild(ruleElement);
        }
        updateNoRulesMessage();
    };

    const updateRuleInDOM = (rule) => {
        const oldElement = ruleList.querySelector(`.rule-item[data-id="${rule.id}"]`);
        if (oldElement) {
            const newElement = buildRuleElement(rule);
            oldElement.replaceWith(newElement);
        }
    };

    const removeRuleFromDOM = (ruleId) => {
        const ruleElement = ruleList.querySelector(`.rule-item[data-id="${ruleId}"]`);
        if (ruleElement) ruleElement.remove();
        updateNoRulesMessage();
    };

    const toggleRuleInDOM = (ruleId, isEnabled) => {
        const ruleElement = ruleList.querySelector(`.rule-item[data-id="${ruleId}"]`);
        if (ruleElement) {
            ruleElement.classList.toggle('disabled', !isEnabled);
            // Move to top if enabled, bottom if disabled, to maintain visual grouping
            if (isEnabled) {
                ruleList.prepend(ruleElement);
            } else {
                ruleList.appendChild(ruleElement);
            }
        }
    };

    const renderAllRules = (rules) => {
        ruleList.innerHTML = '<p class="no-rules-message">No custom rules defined yet.</p>';
        rules.sort((a, b) => b.enabled - a.enabled);
        rules.forEach(rule => {
            const ruleElement = buildRuleElement(rule);
            ruleList.appendChild(ruleElement);
        });
        updateNoRulesMessage();
    };

    // --- Form Handling ---
    const resetForm = () => {
        formTitle.textContent = 'Add New Rule';
        ruleForm.reset();
        ruleIdInput.value = '';
        cancelEditButton.style.display = 'none';
    };

    const populateFormForEdit = (rule) => {
        formTitle.textContent = 'Edit Rule';
        ruleIdInput.value = rule.id;
        ruleNameInput.value = rule.name;
        filePatternInput.value = rule.pattern;
        rulePromptInput.value = rule.prompt;
        cancelEditButton.style.display = 'inline-block';
        window.scrollTo(0, 0);
        ruleNameInput.focus();
    };

    ruleForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const id = ruleIdInput.value;
        const ruleData = {
            name: ruleNameInput.value.trim(),
            pattern: filePatternInput.value.trim(),
            prompt: rulePromptInput.value.trim(),
        };

        if (!ruleData.name || !ruleData.pattern || !ruleData.prompt) {
            alert('Please fill out all fields.');
            return;
        }

        getRules(rules => {
            if (id) { // Editing
                const index = rules.findIndex(r => r.id == id);
                if (index > -1) {
                    const updatedRule = { ...rules[index], ...ruleData };
                    rules[index] = updatedRule;
                    saveRules(rules, () => {
                        updateRuleInDOM(updatedRule);
                        resetForm();
                    });
                }
            } else { // Adding
                const newRule = { ...ruleData, id: Date.now(), enabled: true };
                rules.push(newRule);
                saveRules(rules, () => {
                    addRuleToDOM(newRule);
                    resetForm();
                });
            }
        });
    });

    cancelEditButton.addEventListener('click', resetForm);

    // --- Event Delegation for Rule Actions ---
    ruleList.addEventListener('click', (e) => {
        const target = e.target;
        const ruleItem = target.closest('.rule-item');
        if (!ruleItem) return;
        const ruleId = Number(ruleItem.dataset.id);

        if (target.classList.contains('delete-btn')) {
            if (confirm('Are you sure you want to delete this rule?')) {
                getRules(rules => {
                    const updatedRules = rules.filter(r => r.id !== ruleId);
                    saveRules(updatedRules, () => removeRuleFromDOM(ruleId));
                });
            }
        } else if (target.classList.contains('edit-btn')) {
            getRules(rules => {
                const ruleToEdit = rules.find(r => r.id === ruleId);
                if (ruleToEdit) populateFormForEdit(ruleToEdit);
            });
        } else if (target.matches('.toggle-enabled')) {
            const isEnabled = target.checked;
            getRules(rules => {
                const ruleToToggle = rules.find(r => r.id === ruleId);
                if (ruleToToggle) {
                    ruleToToggle.enabled = isEnabled;
                    saveRules(rules, () => toggleRuleInDOM(ruleId, isEnabled));
                }
            });
        }
    });

    // --- Initial Load ---
    getRules(renderAllRules);
});

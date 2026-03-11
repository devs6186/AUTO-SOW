/**
 * AUTO-SOW Frontend Application Logic
 */

document.addEventListener('DOMContentLoaded', () => {
    // --- DOM Elements ---
    const form = document.getElementById('generate-form');
    const submitBtn = document.getElementById('generate-btn');
    const spinner = submitBtn.querySelector('.spinner');
    const btnText = submitBtn.querySelector('.btn-text');
    const errorMsg = document.getElementById('error-message');
    
    // Output States
    const emptyState = document.getElementById('empty-state');
    const resultsState = document.getElementById('results-state');
    const statusIndicator = document.getElementById('status-indicator');
    
    // Tabs
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabPanes = document.querySelectorAll('.tab-pane');
    
    // Content Areas
    const contentSow = document.getElementById('content-sow');
    const contentMom = document.getElementById('content-mom');
    const contentQuestions = document.getElementById('content-questions');
    const contentEvidence = document.getElementById('content-evidence');
    
    // Copy Buttons
    const copyBtns = document.querySelectorAll('.copy-btn');

    // --- Tab Functionality ---
    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            // Remove active class from all
            tabBtns.forEach(b => b.classList.remove('active'));
            tabPanes.forEach(p => p.classList.remove('active'));
            
            // Add active class to clicked
            btn.classList.add('active');
            const targetId = btn.getAttribute('data-target');
            document.getElementById(targetId).classList.add('active');
        });
    });

    // --- Copy Functionality ---
    copyBtns.forEach(btn => {
        btn.addEventListener('click', async () => {
            const targetId = btn.getAttribute('data-source');
            const targetDiv = document.getElementById(targetId);
            
            let textToCopy = '';
            if (targetDiv.tagName.toLowerCase() === 'code') {
                textToCopy = targetDiv.textContent; // Raw code for JSON
            } else {
                textToCopy = targetDiv.innerText; // Formatted text for Markdown
            }

            try {
                await navigator.clipboard.writeText(textToCopy);
                
                // Visual feedback
                const originalText = btn.innerHTML;
                btn.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg> Copied!`;
                btn.classList.add('copied');
                
                setTimeout(() => {
                    btn.innerHTML = originalText;
                    btn.classList.remove('copied');
                }, 2000);
            } catch (err) {
                console.error('Failed to copy text: ', err);
            }
        });
    });

    // --- Form Helper: Parse JSON carefully ---
    const parseJSONField = (inputElement, defaultVal) => {
        const val = inputElement.value.trim();
        if (!val) return defaultVal;
        try {
            return JSON.parse(val);
        } catch (e) {
            throw new Error(`Invalid JSON in ${inputElement.previousElementSibling.textContent}`);
        }
    };

    // --- Form Submission ---
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        // Reset Error State
        errorMsg.classList.add('hidden');
        errorMsg.textContent = '';
        
        // Prepare UI state
        submitBtn.disabled = true;
        btnText.textContent = 'Analyzing Transcript...';
        spinner.classList.remove('hidden');
        emptyState.classList.remove('hidden');
        resultsState.classList.add('hidden');
        statusIndicator.classList.add('hidden');

        try {
            // Build Payload
            const transcript = document.getElementById('transcript').value;
            const ocrTexts = parseJSONField(document.getElementById('ocr-texts'), []);
            const templateSow = parseJSONField(document.getElementById('template-sow'), {});
            const templateMom = parseJSONField(document.getElementById('template-mom'), {});
            const approved = document.getElementById('approved-client').checked;

            const payload = {
                transcript: transcript,
                screenshot_ocr_texts: Array.isArray(ocrTexts) ? ocrTexts : [],
                template_sow: templateSow,
                template_mom: templateMom,
                field_map: null, 
                approved_for_client: approved
            };

            // Call API
            const response = await fetch('/generate/json', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.detail || `Server Error: ${response.status}`);
            }

            const data = await response.json();
            
            // Handle Insufficient Evidence Case
            if (data.insufficient_evidence) {
                throw new Error("Insufficient evidence: " + data.insufficient_message);
            }

            // Render Results
            renderResults(data);

            // Update UI State
            emptyState.classList.add('hidden');
            resultsState.classList.remove('hidden');

        } catch (error) {
            console.error(error);
            errorMsg.textContent = error.message.replace('Error: ', '');
            errorMsg.classList.remove('hidden');
        } finally {
            // Restore Button State
            submitBtn.disabled = false;
            btnText.textContent = 'Generate Documents';
            spinner.classList.add('hidden');
        }
    });

    // --- Rendering Results ---
    function renderResults(data) {
        // Set Markdown content
        contentSow.innerHTML = marked.parse(data.sow_document || '*No SOW generated*');
        contentMom.innerHTML = marked.parse(data.mom_document || '*No MOM generated*');
        contentQuestions.innerHTML = marked.parse(data.reviewer_question_list || '*No reviewer questions*');
        
        // Format Evidence JSON with syntax highlighting via basic indentation
        contentEvidence.textContent = JSON.stringify(data.evidence_map || [], null, 2);

        // Update Status Indicator
        statusIndicator.classList.remove('hidden', 'approved', 'review', 'error');
        
        const headerText = (data.status_header || '').toUpperCase();
        if (headerText.includes('APPROVED FOR CLIENT DELIVERY')) {
            statusIndicator.classList.add('approved');
            statusIndicator.querySelector('.status-text').textContent = 'Approved for Client Delivery';
        } else if (headerText.includes('REVIEW REQUIRED')) {
            statusIndicator.classList.add('review');
            statusIndicator.querySelector('.status-text').textContent = 'Internal Review Required';
        } else {
            statusIndicator.classList.add('error');
            statusIndicator.querySelector('.status-text').textContent = headerText || 'Unknown Status';
        }
        
        // Auto-switch to SOW tab as default generated view
        tabBtns[0].click();
    }
});

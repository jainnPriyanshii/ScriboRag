// ScriboRAG Front-End Application Logic

const API_BASE = 'http://127.0.0.1:8080';

// Global elements
const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('fileInput');
const uploadProgressContainer = document.getElementById('uploadProgressContainer');
const uploadingFilename = document.getElementById('uploadingFilename');
const uploadPercentage = document.getElementById('uploadPercentage');
const uploadProgressBar = document.getElementById('uploadProgressBar');
const uploadStatus = document.getElementById('uploadStatus');

const documentList = document.getElementById('documentList');
const docFilterSelect = document.getElementById('docFilterSelect');
const documentCount = document.getElementById('documentCount');
const emptyDocsState = document.getElementById('emptyDocsState');

const healthDot = document.getElementById('healthDot');
const healthText = document.getElementById('healthText');

const metricDocs = document.getElementById('metricDocs');
const metricChunks = document.getElementById('metricChunks');
const metricSearchTime = document.getElementById('metricSearchTime');
const metricGenTime = document.getElementById('metricGenTime');

const messagesContainer = document.getElementById('messagesContainer');
const chatForm = document.getElementById('chatForm');
const chatInput = document.getElementById('chatInput');
const sendBtn = document.getElementById('sendBtn');
const clearChatBtn = document.getElementById('clearChatBtn');
const chatFocusSubtitle = document.getElementById('chatFocusSubtitle');
const recentList = document.getElementById('recentList');

const toast = document.getElementById('toast');
const toastIcon = document.getElementById('toastIcon');
const toastMessage = document.getElementById('toastMessage');

// State Manager
let isHealthy = false;
let activeDocuments = [];
let recentQuestions = JSON.parse(localStorage.getItem('recent_questions')) || [];
let activeStreamController = null;

// Initialization
document.addEventListener('DOMContentLoaded', () => {
    // 1. Run immediate health check and startup loading
    checkSystemHealth();
    loadDocuments();
    loadRecentQuestions();
    loadSessionChatHistory();

    // Set interval for health and metrics updates
    setInterval(checkSystemHealth, 10000);
    setInterval(updateMetricsDashboard, 15000);

    // 2. Wire Events
    // Upload dropzone interactions
    dropzone.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', handleFileSelect);
    
    dropzone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropzone.classList.add('dragover');
    });
    
    dropzone.addEventListener('dragleave', () => {
        dropzone.classList.remove('dragover');
    });
    
    dropzone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
        if (e.dataTransfer.files.length > 0) {
            uploadFile(e.dataTransfer.files[0]);
        }
    });

    // Chat submit handler
    chatForm.addEventListener('submit', (e) => {
        e.preventDefault();
        submitQuery();
    });

    // Handle shift+enter in chat textarea
    chatInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            if (chatInput.value.trim() && !sendBtn.disabled) {
                chatForm.dispatchEvent(new Event('submit'));
            }
        }
    });

    // Auto grow textarea height
    chatInput.addEventListener('input', () => {
        chatInput.style.height = 'auto';
        chatInput.style.height = (chatInput.scrollHeight) + 'px';
    });

    // Clear chat handler
    clearChatBtn.addEventListener('click', clearChatLogs);

    // Suggest prompts click delegation
    document.addEventListener('click', (e) => {
        if (e.target.classList.contains('suggest-btn')) {
            const prompt = e.target.getAttribute('data-question');
            chatInput.value = prompt;
            chatInput.focus();
            chatInput.dispatchEvent(new Event('input'));
        }
    });

    // Dropdown focus subtitle updates
    docFilterSelect.addEventListener('change', () => {
        const selectedId = docFilterSelect.value;
        if (selectedId) {
            const doc = activeDocuments.find(d => d.document_id === selectedId);
            chatFocusSubtitle.textContent = `Grounded in: ${doc ? doc.filename : 'selected document'}`;
        } else {
            chatFocusSubtitle.textContent = 'Grounded in all documents';
        }
    });
});

// Notifications utility
function showNotification(message, type = 'info') {
    toastMessage.textContent = message;
    
    // Reset classes
    toastIcon.className = 'fa-solid toast-icon';
    toast.className = 'toast';
    
    if (type === 'success') {
        toastIcon.classList.add('fa-circle-check', 'success');
    } else if (type === 'error') {
        toastIcon.classList.add('fa-circle-exclamation', 'error');
    } else {
        toastIcon.classList.add('fa-circle-info', 'info');
    }
    
    toast.classList.add('show');
    setTimeout(() => {
        toast.classList.remove('show');
    }, 4000);
}

// Health & Monitoring
async function checkSystemHealth() {
    try {
        const res = await fetch(`${API_BASE}/health`);
        const data = await res.json();
        
        if (res.ok && data.status === 'healthy') {
            isHealthy = true;
            healthDot.className = 'status-dot healthy';
            healthText.textContent = 'API Live';
            
            // Toggle chat inputs based on health status
            toggleChatStatus(true);
        } else {
            throw new Error("System reports unhealthy");
        }
    } catch (err) {
        isHealthy = false;
        healthDot.className = 'status-dot';
        healthText.textContent = 'API Offline';
        toggleChatStatus(false);
        console.warn("Backend server health check failed:", err);
    }
}

function toggleChatStatus(enabled) {
    // Disable inputs only if offline or no documents exist
    const hasDocs = activeDocuments.length > 0;
    chatInput.disabled = !enabled || !hasDocs;
    sendBtn.disabled = !enabled || !hasDocs || !chatInput.value.trim();
    if (!hasDocs && enabled) {
        chatInput.placeholder = "Please upload a PDF document in the sidebar to begin...";
    } else if (enabled) {
        chatInput.placeholder = "Ask a question about your uploaded documents...";
    } else {
        chatInput.placeholder = "Server is currently offline. Please wait...";
    }
}

async function updateMetricsDashboard() {
    try {
        const res = await fetch(`${API_BASE}/metrics`);
        if (res.ok) {
            const metrics = await res.json();
            metricDocs.textContent = metrics.total_documents;
            metricChunks.textContent = metrics.total_chunks;
        }
    } catch (e) {
        console.error("Failed to pull metrics:", e);
    }
}

// Document Management
async function loadDocuments() {
    try {
        const res = await fetch(`${API_BASE}/api/documents`);
        if (!res.ok) throw new Error("Failed to load documents");
        
        activeDocuments = await res.json();
        renderDocumentsList();
        updateFilterDropdown();
        
        // Update metric values on UI
        metricDocs.textContent = activeDocuments.length;
        
        // Sum total chunks across listed documents
        const totalChunks = activeDocuments.reduce((acc, curr) => acc + curr.chunk_count, 0);
        metricChunks.textContent = totalChunks;
        
        toggleChatStatus(isHealthy);
    } catch (err) {
        console.error("Failed loading documents list:", err);
        showNotification("Could not retrieve uploaded PDFs list.", "error");
    }
}

function renderDocumentsList() {
    if (activeDocuments.length === 0) {
        documentList.style.display = 'none';
        emptyDocsState.style.display = 'block';
        documentCount.textContent = '0';
        return;
    }

    documentList.style.display = 'flex';
    emptyDocsState.style.display = 'none';
    documentCount.textContent = activeDocuments.length;
    
    documentList.innerHTML = '';
    
    activeDocuments.forEach(doc => {
        const item = document.createElement('div');
        item.className = 'doc-item';
        item.innerHTML = `
            <div class="doc-info">
                <i class="fa-solid fa-file-pdf doc-icon"></i>
                <div class="doc-meta">
                    <div class="doc-title" title="${doc.filename}">${doc.filename}</div>
                    <div class="doc-sub">
                        <span>Chunks: ${doc.chunk_count}</span>
                        <span>Uploaded: ${formatTimestamp(doc.upload_timestamp)}</span>
                    </div>
                </div>
            </div>
            <button class="btn-delete-doc" data-id="${doc.document_id}" title="Delete document and clean index">
                <i class="fa-solid fa-trash-can"></i>
            </button>
        `;
        
        // Attach delete action
        item.querySelector('.btn-delete-doc').addEventListener('click', (e) => {
            const docId = e.currentTarget.getAttribute('data-id');
            deleteDocument(docId, doc.filename);
        });
        
        documentList.appendChild(item);
    });
}

function updateFilterDropdown() {
    // Save current selection
    const prevSelectValue = docFilterSelect.value;
    
    // Clear select
    docFilterSelect.innerHTML = '<option value="">All Uploaded Documents</option>';
    
    activeDocuments.forEach(doc => {
        const option = document.createElement('option');
        option.value = doc.document_id;
        option.textContent = doc.filename.length > 25 ? doc.filename.slice(0, 22) + '...' : doc.filename;
        docFilterSelect.appendChild(option);
    });
    
    // Restore selection if it still exists
    if (activeDocuments.some(d => d.document_id === prevSelectValue)) {
        docFilterSelect.value = prevSelectValue;
    } else {
        docFilterSelect.value = '';
        chatFocusSubtitle.textContent = 'Grounded in all documents';
    }
}

function handleFileSelect(e) {
    if (e.target.files.length > 0) {
        uploadFile(e.target.files[0]);
    }
}

function uploadFile(file) {
    if (!file.name.toLowerCase().endsWith('.pdf')) {
        showNotification("Only PDF files are supported.", "error");
        return;
    }

    // Prepare UI progress bar
    uploadProgressContainer.style.display = 'block';
    uploadingFilename.textContent = file.name;
    uploadPercentage.textContent = '0%';
    uploadProgressBar.style.width = '0%';
    uploadStatus.textContent = 'Uploading file...';
    
    const formData = new FormData();
    formData.append('file', file);
    
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${API_BASE}/api/documents/upload`, true);
    
    // Progress tracker
    xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) {
            const percentComplete = Math.round((event.loaded / event.total) * 100);
            uploadProgressBar.style.width = percentComplete + '%';
            uploadPercentage.textContent = percentComplete + '%';
            
            if (percentComplete === 100) {
                uploadStatus.textContent = 'Extracting text and generating embeddings...';
            }
        }
    };
    
    xhr.onload = function() {
        uploadProgressContainer.style.display = 'none';
        
        if (xhr.status === 201) {
            const response = JSON.parse(xhr.responseText);
            showNotification(`Successfully indexed: ${file.name}`, "success");
            loadDocuments();
            updateMetricsDashboard();
        } else {
            let errorMsg = "Upload failed.";
            try {
                const resJSON = JSON.parse(xhr.responseText);
                errorMsg = resJSON.detail || errorMsg;
            } catch (e) {}
            
            showNotification(errorMsg, "error");
            console.error("File upload error:", xhr.responseText);
        }
        fileInput.value = ''; // Reset input
    };
    
    xhr.onerror = function() {
        uploadProgressContainer.style.display = 'none';
        showNotification("Network error occurred during upload.", "error");
        fileInput.value = '';
    };
    
    xhr.send(formData);
}

async function deleteDocument(documentId, filename) {
    if (!confirm(`Are you sure you want to delete "${filename}"? This will remove all its vectors from the database.`)) {
        return;
    }
    
    try {
        const res = await fetch(`${API_BASE}/api/documents/${documentId}`, {
            method: 'DELETE'
        });
        
        if (res.ok) {
            showNotification(`Deleted: ${filename}`, "success");
            loadDocuments();
            updateMetricsDashboard();
        } else {
            throw new Error("Deletion failed");
        }
    } catch (err) {
        console.error("Error deleting document:", err);
        showNotification("Failed to delete document from the system.", "error");
    }
}

// Conversation Q&A Pipeline (Streaming)
async function submitQuery() {
    const question = chatInput.value.trim();
    if (!question) return;
    
    const selectedDocId = docFilterSelect.value;
    
    // Clear input & reset heights
    chatInput.value = '';
    chatInput.style.height = 'auto';
    
    // 1. Add User message bubble
    appendMessage(question, 'user');
    
    // 2. Add Recent Question to list and cache
    saveRecentQuestion(question);
    
    // 3. Add Assistant Placeholder card with typing skeleton
    const assistantMsgId = `assistant-msg-${Date.now()}`;
    appendMessagePlaceholder(assistantMsgId);
    
    // 4. Initiate API streaming request
    toggleChatInputs(false);
    
    try {
        // Cancel any active stream
        if (activeStreamController) {
            activeStreamController.abort();
        }
        
        activeStreamController = new AbortController();
        const response = await fetch(`${API_BASE}/api/chat/ask`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                question: question,
                document_id: selectedDocId || null,
                stream: true
            }),
            signal: activeStreamController.signal
        });
        
        if (!response.ok) {
            const errJSON = await response.json().catch(() => ({}));
            throw new Error(errJSON.detail || "API returned connection error.");
        }
        
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        let fullAnswerText = "";
        let sourceList = [];
        
        // Get elements for insertion
        const msgBubble = document.getElementById(assistantMsgId);
        const msgContent = msgBubble.querySelector('.msg-content');
        
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            
            buffer += decoder.decode(value, { stream: true });
            
            // Read lines matching Server-Sent Events protocol
            let boundary = buffer.indexOf('\n\n');
            while (boundary !== -1) {
                const eventBlock = buffer.slice(0, boundary);
                buffer = buffer.slice(boundary + 2);
                
                let eventType = 'message';
                let dataJSON = '';
                
                const lines = eventBlock.split('\n');
                for (let line of lines) {
                    if (line.startsWith('event: ')) {
                        eventType = line.slice(7);
                    } else if (line.startsWith('data: ')) {
                        dataJSON = line.slice(6);
                    }
                }
                
                if (dataJSON) {
                    try {
                        const payload = JSON.parse(dataJSON);
                        
                        if (eventType === 'metadata') {
                            // Update diagnostics metrics on UI
                            metricSearchTime.textContent = `${payload.retrieval_time_ms}ms`;
                            sourceList = payload.sources || [];
                        } 
                        else if (eventType === 'token') {
                            // Remove skeleton if still present
                            const skeleton = msgContent.querySelector('.skeleton-msg');
                            if (skeleton) {
                                msgContent.innerHTML = '';
                            }
                            
                            // Append token
                            fullAnswerText += payload.token;
                            msgContent.innerHTML = formatMarkdown(fullAnswerText);
                            messagesContainer.scrollTop = messagesContainer.scrollHeight;
                        } 
                        else if (eventType === 'done') {
                            metricGenTime.textContent = `${payload.generation_time_ms}ms`;
                            
                            // Append source references
                            if (sourceList.length > 0) {
                                renderCitations(msgContent, sourceList);
                            }
                            
                            // Save this full transaction to SessionStorage for page refreshes
                            saveMessageToSession(question, fullAnswerText, sourceList);
                        } 
                        else if (eventType === 'error') {
                            throw new Error(payload.detail || "Server error during streaming.");
                        }
                    } catch (e) {
                        console.error("Stream parse error:", e);
                    }
                }
                boundary = buffer.indexOf('\n\n');
            }
        }
        
    } catch (err) {
        if (err.name === 'AbortError') {
            console.log("Chat fetch request aborted.");
            return;
        }
        console.error("Error submitting chat question:", err);
        const msgBubble = document.getElementById(assistantMsgId);
        if (msgBubble) {
            const msgContent = msgBubble.querySelector('.msg-content');
            msgContent.innerHTML = `<span style="color: var(--danger);"><i class="fa-solid fa-triangle-exclamation"></i> Error: ${err.message || 'Connection lost to server.'}</span>`;
        }
    } finally {
        toggleChatInputs(true);
        activeStreamController = null;
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }
}

function toggleChatInputs(enabled) {
    chatInput.disabled = !enabled;
    sendBtn.disabled = !enabled || !chatInput.value.trim();
    if (enabled) {
        chatInput.focus();
    }
}

// UI Rendering Helpers
function appendMessage(text, sender, citations = []) {
    const msg = document.createElement('div');
    msg.className = `message ${sender}-message`;
    
    const avatarIcon = sender === 'user' ? 'fa-user' : 'fa-robot';
    
    msg.innerHTML = `
        <div class="msg-avatar"><i class="fa-solid ${avatarIcon}"></i></div>
        <div class="msg-content">
            ${sender === 'user' ? `<p>${escapeHTML(text)}</p>` : formatMarkdown(text)}
        </div>
    `;
    
    if (sender === 'assistant' && citations.length > 0) {
        const msgContent = msg.querySelector('.msg-content');
        renderCitations(msgContent, citations);
    }
    
    messagesContainer.appendChild(msg);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

function appendMessagePlaceholder(id) {
    const msg = document.createElement('div');
    msg.className = 'message assistant-message';
    msg.id = id;
    msg.innerHTML = `
        <div class="msg-avatar"><i class="fa-solid fa-robot"></i></div>
        <div class="msg-content">
            <div class="skeleton-msg">
                <div class="skeleton-line l1"></div>
                <div class="skeleton-line l2"></div>
                <div class="skeleton-line l3"></div>
            </div>
        </div>
    `;
    messagesContainer.appendChild(msg);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

function renderCitations(container, citations) {
    const title = document.createElement('div');
    title.className = 'sources-title';
    title.innerHTML = '<i class="fa-solid fa-circle-nodes"></i> Grounded Sources:';
    container.appendChild(title);
    
    const grid = document.createElement('div');
    grid.className = 'sources-grid';
    
    citations.forEach(cit => {
        const card = document.createElement('span');
        card.className = 'source-card';
        card.innerHTML = `
            <i class="fa-solid fa-file-pdf"></i>
            <span>${escapeHTML(cit.filename)} (Page ${cit.page_number})</span>
        `;
        grid.appendChild(card);
    });
    
    container.appendChild(grid);
}

// Markdown formatting utility
function formatMarkdown(text) {
    if (!text) return "";
    let html = text;
    
    // Clean up escaping first to prevent HTML injection
    html = escapeHTML(html);
    
    // Bold: **text** -> <strong>text</strong>
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    
    // Code blocks/inline code: `code` -> <code>code</code>
    html = html.replace(/`(.*?)`/g, '<code>$1</code>');
    
    // Blockquotes: &gt; quote -> blockquote
    // First, split lines and check for blockquote indicators
    const lines = html.split('\n');
    let inBlockquote = false;
    let formattedLines = [];
    
    for (let line of lines) {
        if (line.startsWith('&gt; ') || line.startsWith('&gt;')) {
            const content = line.replace(/^&gt;\s?/, '');
            if (!inBlockquote) {
                formattedLines.push('<blockquote>' + content);
                inBlockquote = true;
            } else {
                formattedLines.push(content);
            }
        } else {
            if (inBlockquote) {
                // close blockquote
                formattedLines[formattedLines.length - 1] += '</blockquote>';
                inBlockquote = false;
            }
            formattedLines.push(line);
        }
    }
    if (inBlockquote) {
        formattedLines[formattedLines.length - 1] += '</blockquote>';
    }
    
    html = formattedLines.join('<br>');
    return html;
}

function escapeHTML(text) {
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

function formatTimestamp(timestampStr) {
    if (!timestampStr) return "Just now";
    try {
        const d = new Date(timestampStr);
        return d.toLocaleDateString(undefined, {month: 'short', day: 'numeric'}) + ' ' + d.toLocaleTimeString(undefined, {hour: '2-digit', minute:'2-digit', hour12: false});
    } catch(e) {
        return "Unknown";
    }
}

// Recent Questions cache
function loadRecentQuestions() {
    if (recentQuestions.length === 0) {
        recentList.innerHTML = '<div class="empty-recent-state"><p>No recent questions. Ask a question to build your history.</p></div>';
        return;
    }
    
    recentList.innerHTML = '';
    
    // We reverse to show newest first, up to 10
    const displayList = [...recentQuestions].reverse().slice(0, 10);
    displayList.forEach(q => {
        const bubble = document.createElement('div');
        bubble.className = 'recent-q-bubble';
        bubble.textContent = q;
        bubble.title = q;
        
        bubble.addEventListener('click', () => {
            chatInput.value = q;
            chatInput.focus();
            chatInput.dispatchEvent(new Event('input'));
            // Trigger send directly if healthy
            if (isHealthy && activeDocuments.length > 0) {
                chatForm.dispatchEvent(new Event('submit'));
            }
        });
        recentList.appendChild(bubble);
    });
}

function saveRecentQuestion(q) {
    // Remove if duplicate exists
    recentQuestions = recentQuestions.filter(item => item !== q);
    recentQuestions.push(q);
    
    // Limit to 20
    if (recentQuestions.length > 20) {
        recentQuestions.shift();
    }
    
    localStorage.setItem('recent_questions', JSON.stringify(recentQuestions));
    loadRecentQuestions();
}

// Session Storage Chat Persistence
function loadSessionChatHistory() {
    const history = JSON.parse(sessionStorage.getItem('chat_history')) || [];
    if (history.length > 0) {
        // Clear default welcome message if there is history
        messagesContainer.innerHTML = '';
        history.forEach(msg => {
            appendMessage(msg.text, msg.sender, msg.citations);
        });
    }
}

function saveMessageToSession(question, answer, citations) {
    const history = JSON.parse(sessionStorage.getItem('chat_history')) || [];
    history.push({ sender: 'user', text: question, citations: [] });
    history.push({ sender: 'assistant', text: answer, citations: citations });
    sessionStorage.setItem('chat_history', JSON.stringify(history));
}

function clearChatLogs() {
    if (confirm("Are you sure you want to clear your conversation history?")) {
        sessionStorage.removeItem('chat_history');
        messagesContainer.innerHTML = `
            <div class="message system-message">
                <div class="msg-avatar"><i class="fa-solid fa-robot"></i></div>
                <div class="msg-content">
                    <p>Chat history cleared. Ingested PDFs remain active in the system. Ask another question below to start a new thread.</p>
                </div>
            </div>
        `;
        
        // Reset latency stats
        metricSearchTime.textContent = '-';
        metricGenTime.textContent = '-';
    }
}

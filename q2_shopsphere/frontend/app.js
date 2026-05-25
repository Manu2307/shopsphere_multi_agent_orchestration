/**
 * ShopSphere — Chat Application Logic
 * ====================================
 * Handles message rendering, API communication, typing indicators,
 * example query shortcuts, and guardrail feedback.
 *
 * Authentication: JWT-based login/register with localStorage persistence.
 */

const API_BASE = 'http://localhost:8000';

// --- Auth State ---
let authToken = localStorage.getItem('shopsphere_token');
let currentUser = localStorage.getItem('shopsphere_user');

// --- DOM Elements ---
const authOverlay = document.getElementById('authOverlay');
const appContainer = document.getElementById('appContainer');
const loginForm = document.getElementById('loginForm');
const registerForm = document.getElementById('registerForm');
const loginTab = document.getElementById('loginTab');
const registerTab = document.getElementById('registerTab');
const loginError = document.getElementById('loginError');
const registerError = document.getElementById('registerError');

const messagesContainer = document.getElementById('messagesContainer');
const messagesWrapper = document.getElementById('messagesWrapper');
const messageInput = document.getElementById('messageInput');
const sendButton = document.getElementById('sendButton');
const welcomeCard = document.getElementById('welcomeCard');
const agentIndicator = document.getElementById('agentIndicator');
const agentBadge = document.getElementById('agentBadge');
const menuToggle = document.getElementById('menuToggle');
const sidebar = document.getElementById('sidebar');
const logoutButton = document.getElementById('logoutButton');
const userAvatar = document.getElementById('userAvatar');
const userName = document.getElementById('userName');

let isProcessing = false;

// --- Initialize ---
document.addEventListener('DOMContentLoaded', async () => {
    setupAuthListeners();

    if (authToken) {
        // Verify stored token is still valid
        const valid = await verifyToken();
        if (valid) {
            showApp();
        } else {
            clearAuth();
            showAuth();
        }
    } else {
        showAuth();
    }
});

// ===========================================================================
// Authentication
// ===========================================================================

function setupAuthListeners() {
    // Tab switching
    loginTab.addEventListener('click', () => switchTab('login'));
    registerTab.addEventListener('click', () => switchTab('register'));

    // Form submissions
    loginForm.addEventListener('submit', handleLogin);
    registerForm.addEventListener('submit', handleRegister);
}

function switchTab(tab) {
    if (tab === 'login') {
        loginTab.classList.add('active');
        registerTab.classList.remove('active');
        loginForm.style.display = 'block';
        registerForm.style.display = 'none';
        loginError.textContent = '';
    } else {
        registerTab.classList.add('active');
        loginTab.classList.remove('active');
        registerForm.style.display = 'block';
        loginForm.style.display = 'none';
        registerError.textContent = '';
    }
}

async function handleLogin(e) {
    e.preventDefault();
    const email = document.getElementById('loginEmail').value.trim();
    const password = document.getElementById('loginPassword').value;
    const submitBtn = document.getElementById('loginSubmit');

    if (!email || !password) {
        loginError.textContent = 'Please fill in all fields.';
        return;
    }

    setSubmitLoading(submitBtn, true);
    loginError.textContent = '';

    try {
        const res = await fetch(`${API_BASE}/api/auth/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password }),
        });

        if (!res.ok) {
            const data = await res.json();
            loginError.textContent = data.detail || 'Login failed.';
            setSubmitLoading(submitBtn, false);
            return;
        }

        const data = await res.json();
        saveAuth(data.token, data.email);
        showApp();
    } catch (err) {
        loginError.textContent = 'Cannot connect to the server. Is the backend running?';
    }

    setSubmitLoading(submitBtn, false);
}

async function handleRegister(e) {
    e.preventDefault();
    const email = document.getElementById('registerEmail').value.trim();
    const password = document.getElementById('registerPassword').value;
    const confirm = document.getElementById('registerConfirm').value;
    const submitBtn = document.getElementById('registerSubmit');

    if (!email || !password || !confirm) {
        registerError.textContent = 'Please fill in all fields.';
        return;
    }

    if (password !== confirm) {
        registerError.textContent = 'Passwords do not match.';
        return;
    }

    if (password.length < 4) {
        registerError.textContent = 'Password must be at least 4 characters.';
        return;
    }

    setSubmitLoading(submitBtn, true);
    registerError.textContent = '';

    try {
        const res = await fetch(`${API_BASE}/api/auth/register`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password }),
        });

        if (!res.ok) {
            const data = await res.json();
            registerError.textContent = data.detail || 'Registration failed.';
            setSubmitLoading(submitBtn, false);
            return;
        }

        const data = await res.json();
        saveAuth(data.token, data.email);
        showApp();
    } catch (err) {
        registerError.textContent = 'Cannot connect to the server. Is the backend running?';
    }

    setSubmitLoading(submitBtn, false);
}

async function verifyToken() {
    try {
        const res = await fetch(`${API_BASE}/api/auth/verify`, {
            headers: { 'Authorization': `Bearer ${authToken}` },
        });
        if (res.ok) {
            const data = await res.json();
            currentUser = data.email;
            return true;
        }
        return false;
    } catch {
        // If backend is down, keep the token and show the app
        // (the chat will fail gracefully with a connection error)
        return true;
    }
}

function saveAuth(token, email) {
    authToken = token;
    currentUser = email;
    localStorage.setItem('shopsphere_token', token);
    localStorage.setItem('shopsphere_user', email);
}

function clearAuth() {
    authToken = null;
    currentUser = null;
    localStorage.removeItem('shopsphere_token');
    localStorage.removeItem('shopsphere_user');
}

function _restoreInputAutocomplete(e) {
    const target = e.target;
    if (target.id === 'loginEmail' || target.id === 'registerEmail') {
        target.setAttribute('autocomplete', 'email');
    } else if (target.id === 'loginPassword') {
        target.setAttribute('autocomplete', 'current-password');
    } else if (
        target.id === 'registerPassword' ||
        target.id === 'registerConfirm'
    ) {
        target.setAttribute('autocomplete', 'new-password');
    }
}

function resetAuthForms() {
    loginForm.reset();
    registerForm.reset();

    const authInputs = [
        'loginEmail',
        'loginPassword',
        'registerEmail',
        'registerPassword',
        'registerConfirm',
    ];
    authInputs.forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.value = '';
    });

    loginError.textContent = '';
    registerError.textContent = '';
    switchTab('login');

    // Briefly disable autocomplete so the browser does not re-fill after logout
    loginForm.setAttribute('autocomplete', 'off');
    registerForm.setAttribute('autocomplete', 'off');
    [...loginForm.querySelectorAll('input'), ...registerForm.querySelectorAll('input')].forEach(
        (input) => {
            input.addEventListener('focus', _restoreInputAutocomplete, { once: true });
        }
    );

    ['loginSubmit', 'registerSubmit'].forEach((id) => {
        const btn = document.getElementById(id);
        if (btn) setSubmitLoading(btn, false);
    });
}

function showAuth() {
    resetAuthForms();
    authOverlay.classList.remove('hidden');
    authOverlay.style.display = 'flex';
    appContainer.style.display = 'none';
}

function showApp() {
    authOverlay.classList.add('hidden');
    authOverlay.style.display = 'none';
    appContainer.style.display = 'flex';

    // Set user info in header
    if (currentUser) {
        userAvatar.textContent = currentUser.charAt(0).toUpperCase();
        userName.textContent = currentUser;
    }

    setupEventListeners();
    messageInput.focus();
}

function handleLogout() {
    clearAuth();
    // Reset chat state
    if (welcomeCard) welcomeCard.style.display = '';
    // Clear messages except welcome
    const messages = messagesWrapper.querySelectorAll('.message, .typing-indicator');
    messages.forEach(m => m.remove());
    // Hide agent indicator
    agentIndicator.style.display = 'none';

    showAuth();
}

function setSubmitLoading(btn, loading) {
    const textEl = btn.querySelector('.auth-submit-text');
    const spinnerEl = btn.querySelector('.auth-submit-spinner');
    if (loading) {
        textEl.style.display = 'none';
        spinnerEl.style.display = 'inline-flex';
        btn.disabled = true;
    } else {
        textEl.style.display = 'inline';
        spinnerEl.style.display = 'none';
        btn.disabled = false;
    }
}

// ===========================================================================
// Chat Application (original logic, updated with auth headers)
// ===========================================================================

let _listenersAttached = false;

function setupEventListeners() {
    if (_listenersAttached) return;
    _listenersAttached = true;

    // Send button
    sendButton.addEventListener('click', handleSend);

    // Textarea: Enter to send, Shift+Enter for newline, auto-resize
    messageInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    });

    messageInput.addEventListener('input', autoResizeTextarea);

    // Example queries (sidebar)
    document.querySelectorAll('.example-query').forEach(btn => {
        btn.addEventListener('click', () => {
            const query = btn.dataset.query;
            messageInput.value = query;
            autoResizeTextarea();
            messageInput.focus();
            closeSidebar();
        });
    });

    // Welcome chips
    document.querySelectorAll('.welcome-chip').forEach(btn => {
        btn.addEventListener('click', () => {
            const query = btn.dataset.query;
            messageInput.value = query;
            autoResizeTextarea();
            handleSend();
        });
    });

    // Mobile sidebar toggle
    menuToggle.addEventListener('click', toggleSidebar);

    // Logout
    logoutButton.addEventListener('click', handleLogout);
}

// --- Auto-resize textarea ---
function autoResizeTextarea() {
    messageInput.style.height = 'auto';
    messageInput.style.height = Math.min(messageInput.scrollHeight, 120) + 'px';
}

// --- Sidebar (mobile) ---
function toggleSidebar() {
    sidebar.classList.toggle('open');
    let overlay = document.querySelector('.sidebar-overlay');
    if (!overlay) {
        overlay = document.createElement('div');
        overlay.className = 'sidebar-overlay';
        overlay.addEventListener('click', closeSidebar);
        document.body.appendChild(overlay);
    }
    overlay.classList.toggle('visible', sidebar.classList.contains('open'));
}

function closeSidebar() {
    sidebar.classList.remove('open');
    const overlay = document.querySelector('.sidebar-overlay');
    if (overlay) overlay.classList.remove('visible');
}

// --- Send message ---
async function handleSend() {
    const message = messageInput.value.trim();
    if (!message || isProcessing) return;

    // Hide welcome card
    if (welcomeCard) {
        welcomeCard.style.display = 'none';
    }

    // Add user message
    addMessage('user', message);

    // Clear input
    messageInput.value = '';
    messageInput.style.height = 'auto';

    // Show typing indicator
    const typingEl = showTypingIndicator();

    // Disable input
    isProcessing = true;
    sendButton.disabled = true;
    messageInput.disabled = true;

    try {
        const response = await fetch(`${API_BASE}/api/chat`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${authToken}`,
            },
            body: JSON.stringify({ message }),
        });

        if (response.status === 401) {
            // Token expired or invalid — force re-login
            removeTypingIndicator(typingEl);
            clearAuth();
            showAuth();
            return;
        }

        if (!response.ok) {
            throw new Error(`Server error: ${response.status}`);
        }

        const data = await response.json();

        // Remove typing indicator
        removeTypingIndicator(typingEl);

        // Add bot response
        addMessage('bot', data.response, {
            agent: data.agent,
            blocked: data.blocked,
            tools_used: data.tools_used,
            processing_time_ms: data.processing_time_ms,
            guardrail_reason: data.guardrail_reason,
            products: data.products || [],
        });

        // Update header agent indicator
        updateAgentIndicator(data.agent, data.blocked);

    } catch (error) {
        console.error('Chat error:', error);
        removeTypingIndicator(typingEl);
        addMessage('bot', 'Unable to connect to the ShopSphere backend. Make sure the server is running on port 8000.', {
            agent: 'error',
            blocked: false,
        });
    }

    // Re-enable input
    isProcessing = false;
    sendButton.disabled = false;
    messageInput.disabled = false;
    messageInput.focus();
}

// --- Add message to DOM ---
function addMessage(role, text, meta = {}) {
    const messageEl = document.createElement('div');
    messageEl.className = `message ${role}`;
    if (meta.blocked) messageEl.classList.add('blocked');
    if (role === 'bot' && meta.products && meta.products.length > 0) {
        messageEl.classList.add('has-product-grid');
    }

    const now = new Date();
    const timeStr = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    let avatarContent = role === 'user' ? '👤' : '🛍️';
    if (meta.blocked) avatarContent = '🛡️';

    let metaHtml = `<span class="message-time">${timeStr}</span>`;

    if (role === 'bot' && meta.agent) {
        let agentClass = '';
        let agentLabel = '';
        if (meta.blocked || meta.agent === 'guardrail') {
            agentClass = 'guardrail';
            agentLabel = '🛡️ Guardrail';
        } else if (meta.agent === 'product_agent') {
            agentClass = 'product';
            agentLabel = '🔍 Product Agent';
        } else if (meta.agent === 'order_agent') {
            agentClass = 'order';
            agentLabel = '📦 Order Agent';
        } else {
            agentClass = '';
            agentLabel = meta.agent;
        }

        if (agentLabel) {
            metaHtml += `<span class="message-agent-tag ${agentClass}">${agentLabel}</span>`;
        }

        if (meta.processing_time_ms) {
            const secs = (meta.processing_time_ms / 1000).toFixed(1);
            metaHtml += `<span class="message-processing-time">${secs}s</span>`;
        }
    }

    // Blocked indicator
    let blockedHtml = '';
    if (meta.blocked) {
        blockedHtml = `
            <div class="blocked-indicator">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
                </svg>
                PII Guardrail Activated
            </div>
        `;
    }

    // Tools used section
    let toolsHtml = '';
    if (meta.tools_used && meta.tools_used.length > 0) {
        const toolId = 'tools-' + Date.now();
        let toolItems = meta.tools_used.map(t => {
            return `<div class="tool-call-item"><span class="tool-call-name">${t.tool}</span>(${escapeHtml(truncate(t.input, 80))})</div>`;
        }).join('');

        toolsHtml = `
            <button class="tools-toggle" onclick="toggleTools('${toolId}', this)">
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 12 15 18 9"/></svg>
                ${meta.tools_used.length} tool call${meta.tools_used.length > 1 ? 's' : ''}
            </button>
            <div class="tools-detail" id="${toolId}">${toolItems}</div>
        `;
    }

    // When product cards render below, keep only a short intro (no duplicate text list)
    let displayText = text;
    if (meta.products && meta.products.length > 0) {
        displayText = stripTextProductList(displayText);
        if (!displayText || /^Is there anything else/i.test(displayText)) {
            displayText = 'Below are the products available:';
        }
    }
    const formattedText = formatResponseText(displayText);
    const productsHtml = renderProductCatalog(meta.products);
    const hasCatalog = role === 'bot' && meta.products && meta.products.length > 0;

    if (hasCatalog) {
        const blockEl = document.createElement('div');
        blockEl.className = 'message-block message-block--catalog';

        messageEl.innerHTML = `
            <div class="message-avatar">${avatarContent}</div>
            <div class="message-content">
                ${blockedHtml}
                ${formattedText ? `<div class="message-bubble">${formattedText}</div>` : ''}
                ${toolsHtml}
                <div class="message-meta">${metaHtml}</div>
            </div>
        `;

        blockEl.appendChild(messageEl);
        blockEl.insertAdjacentHTML('beforeend', productsHtml);
        messagesWrapper.appendChild(blockEl);
    } else {
        messageEl.innerHTML = `
            <div class="message-avatar">${avatarContent}</div>
            <div class="message-content">
                ${blockedHtml}
                <div class="message-bubble">${formattedText}</div>
                ${toolsHtml}
                <div class="message-meta">${metaHtml}</div>
            </div>
        `;
        messagesWrapper.appendChild(messageEl);
    }

    scrollToBottom();
}

function resolveProductImageUrl(imageUrl, sku) {
    if (!imageUrl) return `/images/products/${sku}.jpg`;
    if (imageUrl.startsWith('/')) return imageUrl;
    if (imageUrl.startsWith('http://') || imageUrl.startsWith('https://')) return imageUrl;
    return `/images/products/${sku}.jpg`;
}

// --- Product catalog grid (from API products array) ---
function renderProductCatalog(products) {
    if (!products || products.length === 0) return '';

    const tiles = products.map((p) => {
        const imgSrc = resolveProductImageUrl(p.image_url, p.sku);
        const fallbackSrc = `/images/products/${encodeURIComponent(p.sku)}.jpg`;
        return `
        <article class="product-tile">
            <div class="product-tile__image">
                <img
                    src="${escapeHtml(imgSrc)}"
                    alt="${escapeHtml(p.name)}"
                    loading="lazy"
                    onerror="this.onerror=null;this.src='${fallbackSrc}';"
                />
            </div>
            <div class="product-tile__body">
                <h4 class="product-tile__name" title="${escapeHtml(p.name)}">${escapeHtml(p.name)}</h4>
                <p class="product-tile__price">$${Number(p.price).toFixed(2)}</p>
            </div>
        </article>
    `;
    }).join('');

    return `
        <div class="product-catalog" role="list" aria-label="Product catalog">
            <div class="product-grid">${tiles}</div>
        </div>
    `;
}

/** Remove duplicate product listings from bot text when the UI shows product cards. */
function stripTextProductList(text) {
    if (!text) return '';
    return text
        .replace(/^\s*SKUS:\s*.*$/gim, '')
        .replace(/^\s*Catalog\s*\(.*$/gim, '')
        .replace(/^\s*Found\s+\d+\s+product\(s\).*$/gim, '')
        .replace(/^\s*[\*•●\-]\s*Image:\s*\S+\s*$/gim, '')
        .replace(/^\s*Image:\s*\S+\s*$/gim, '')
        .replace(/^\s*[\*•●\-]\s*\[SKU-\d+\].*$/gim, '')
        .replace(/^\s*[\*•●\-]\s*\[?[A-Z][A-Z0-9-]+\]?\s+.*\|.*\$/gim, '')
        .replace(/^\s*[\*•●\-]\s*(Category|Price|Brand|Stock):\s*.*$/gim, '')
        .replace(/\n{3,}/g, '\n\n')
        .trim();
}

// --- Format response text ---
function formatResponseText(text) {
    const imagePlaceholders = [];
    let processed = text.replace(
        /^(\s*)Image:\s*(https?:\/\/\S+)/gm,
        (_, indent, url) => {
            const id = imagePlaceholders.length;
            imagePlaceholders.push(
                `${indent}<img class="product-image" src="${url}" alt="Product" loading="lazy" />`
            );
            return `[[PRODUCT_IMAGE_${id}]]`;
        }
    );

    let formatted = escapeHtml(processed);
    imagePlaceholders.forEach((imgHtml, id) => {
        formatted = formatted.replace(`[[PRODUCT_IMAGE_${id}]]`, imgHtml);
    });
    formatted = formatted.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    formatted = formatted.replace(/^[•●]\s*/gm, '• ');
    return formatted;
}

// --- Typing indicator ---
function showTypingIndicator() {
    const el = document.createElement('div');
    el.className = 'typing-indicator';
    el.innerHTML = `
        <div class="message-avatar">🛍️</div>
        <div class="typing-dots">
            <span></span><span></span><span></span>
        </div>
    `;
    messagesWrapper.appendChild(el);
    scrollToBottom();
    return el;
}

function removeTypingIndicator(el) {
    if (el && el.parentNode) {
        el.parentNode.removeChild(el);
    }
}

// --- Update header agent badge ---
function updateAgentIndicator(agent, blocked) {
    agentIndicator.style.display = 'block';
    let cls = '';
    let label = '';

    if (blocked || agent === 'guardrail') {
        cls = 'guardrail';
        label = '🛡️ Guardrail';
    } else if (agent === 'product_agent') {
        cls = 'product';
        label = '🔍 Product';
    } else if (agent === 'order_agent') {
        cls = 'order';
        label = '📦 Order';
    } else {
        agentIndicator.style.display = 'none';
        return;
    }

    agentBadge.className = `agent-badge ${cls}`;
    agentBadge.textContent = label;
}

// --- Toggle tools detail ---
function toggleTools(id, btn) {
    const el = document.getElementById(id);
    if (!el) return;
    const isVisible = el.classList.contains('visible');
    el.classList.toggle('visible', !isVisible);
    btn.classList.toggle('expanded', !isVisible);
}

// --- Scroll to bottom ---
function scrollToBottom() {
    requestAnimationFrame(() => {
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    });
}

// --- Utilities ---
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function truncate(str, max) {
    return str.length > max ? str.substring(0, max) + '...' : str;
}

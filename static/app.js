/**
 * Gemini & ChatGPT Styled Frontend Logic
 * Connects to FastAPI /ask endpoint with conversation memory.
 */

// Configure marked options
marked.setOptions({
  breaks: true,
  gfm: true,
  highlight: function (code, lang) {
    if (lang && hljs.getLanguage(lang)) {
      try {
        return hljs.highlight(code, { language: lang }).value;
      } catch (e) {}
    }
    return hljs.highlightAuto(code).value;
  }
});

// State Management
let currentSessionId = generateSessionId();
let sessions = JSON.parse(localStorage.getItem('docu_sessions') || '[]');
let isGenerating = false;

// DOM Elements
const sidebar = document.getElementById('sidebar');
const toggleSidebarBtn = document.getElementById('toggle-sidebar-btn');
const newChatBtn = document.getElementById('new-chat-btn');
const clearChatBtn = document.getElementById('clear-chat-btn');
const sessionList = document.getElementById('session-list');
const messagesContainer = document.getElementById('messages-container');
const messagesList = document.getElementById('messages-list');
const heroWelcome = document.getElementById('hero-welcome');
const typingIndicator = document.getElementById('typing-indicator');
const chatForm = document.getElementById('chat-form');
const userInput = document.getElementById('user-input');
const sendBtn = document.getElementById('send-btn');
const suggestionChips = document.querySelectorAll('.suggestion-chip');

function generateSessionId() {
  return 'sess_' + Date.now().toString(36) + '_' + Math.random().toString(36).substr(2, 5);
}

// Initialize
document.addEventListener('DOMContentLoaded', () => {
  renderSessionList();
  setupEventListeners();
  autoResizeTextarea();
});

function setupEventListeners() {
  // Sidebar toggle
  toggleSidebarBtn.addEventListener('click', () => {
    sidebar.classList.toggle('collapsed');
  });

  // New Chat
  newChatBtn.addEventListener('click', startNewChat);

  // Clear Chat
  clearChatBtn.addEventListener('click', () => {
    messagesList.innerHTML = '';
    heroWelcome.style.display = 'flex';
  });

  // Textarea input event
  userInput.addEventListener('input', () => {
    autoResizeTextarea();
    sendBtn.disabled = !userInput.value.trim() || isGenerating;
  });

  // Enter key submission (Shift+Enter for newline)
  userInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (!sendBtn.disabled) {
        chatForm.dispatchEvent(new Event('submit'));
      }
    }
  });

  // Form submit
  chatForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const question = userInput.value.trim();
    if (!question || isGenerating) return;

    await sendQuestion(question);
  });

  // Suggestion chips
  suggestionChips.forEach((chip) => {
    chip.addEventListener('click', () => {
      const question = chip.getAttribute('data-question');
      if (question) {
        userInput.value = question;
        autoResizeTextarea();
        sendBtn.disabled = false;
        chatForm.dispatchEvent(new Event('submit'));
      }
    });
  });
}

function autoResizeTextarea() {
  userInput.style.height = 'auto';
  userInput.style.height = Math.min(userInput.scrollHeight, 180) + 'px';
}

function startNewChat() {
  currentSessionId = generateSessionId();
  messagesList.innerHTML = '';
  heroWelcome.style.display = 'flex';
  userInput.value = '';
  autoResizeTextarea();
  sendBtn.disabled = true;
  userInput.focus();
  renderSessionList();
}

async function sendQuestion(question) {
  isGenerating = true;
  sendBtn.disabled = true;
  userInput.value = '';
  autoResizeTextarea();

  // Hide hero if visible
  if (heroWelcome.style.display !== 'none') {
    heroWelcome.style.display = 'none';
  }

  // Record session in sidebar if new
  saveSession(question);

  // Append user message
  appendUserMessage(question);
  scrollToBottom();

  // Show typing indicator
  typingIndicator.style.display = 'flex';
  scrollToBottom();

  try {
    const response = await fetch('/ask', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        question: question,
        session_id: currentSessionId
      })
    });

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || `Server error (${response.status})`);
    }

    const data = await response.json();
    typingIndicator.style.display = 'none';

    // Append assistant answer
    appendAssistantMessage(data.answer);
  } catch (err) {
    typingIndicator.style.display = 'none';
    appendErrorMessage(err.message || 'Failed to connect to the backend server.');
  } finally {
    isGenerating = false;
    sendBtn.disabled = !userInput.value.trim();
    scrollToBottom();
    userInput.focus();
  }
}

function appendUserMessage(text) {
  const row = document.createElement('div');
  row.className = 'message-row user';

  const bubble = document.createElement('div');
  bubble.className = 'message-bubble';
  bubble.textContent = text;

  row.appendChild(bubble);
  messagesList.appendChild(row);
}

function appendAssistantMessage(markdownText) {
  const row = document.createElement('div');
  row.className = 'message-row assistant';

  const avatar = document.createElement('div');
  avatar.className = 'avatar-gemini';
  avatar.textContent = '✦';

  const bubble = document.createElement('div');
  bubble.className = 'message-bubble';
  bubble.innerHTML = marked.parse(markdownText);

  // Message actions (copy button)
  const actions = document.createElement('div');
  actions.className = 'message-actions';

  const copyBtn = document.createElement('button');
  copyBtn.className = 'action-btn';
  copyBtn.innerHTML = `
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
    </svg>
    <span>Copy</span>
  `;

  copyBtn.addEventListener('click', () => {
    navigator.clipboard.writeText(markdownText).then(() => {
      copyBtn.querySelector('span').textContent = 'Copied!';
      setTimeout(() => {
        copyBtn.querySelector('span').textContent = 'Copy';
      }, 2000);
    });
  });

  actions.appendChild(copyBtn);
  bubble.appendChild(actions);

  row.appendChild(avatar);
  row.appendChild(bubble);
  messagesList.appendChild(row);
}

function appendErrorMessage(errorMsg) {
  const row = document.createElement('div');
  row.className = 'message-row assistant';

  const avatar = document.createElement('div');
  avatar.className = 'avatar-gemini';
  avatar.textContent = '⚠️';

  const bubble = document.createElement('div');
  bubble.className = 'message-bubble';
  bubble.style.color = '#ff6b6b';
  bubble.innerHTML = `<p><strong>Error:</strong> ${errorMsg}</p><p style="font-size: 0.85rem; color: var(--text-muted);">Please make sure <code>python server.py</code> is running and your Chroma database in <code>db/</code> is accessible.</p>`;

  row.appendChild(avatar);
  row.appendChild(bubble);
  messagesList.appendChild(row);
}

function saveSession(firstQuestion) {
  const existing = sessions.find((s) => s.id === currentSessionId);
  if (!existing) {
    const title = firstQuestion.length > 28 ? firstQuestion.substring(0, 25) + '...' : firstQuestion;
    sessions.unshift({ id: currentSessionId, title: title, timestamp: Date.now() });
    if (sessions.length > 15) sessions.pop();
    localStorage.setItem('docu_sessions', JSON.stringify(sessions));
    renderSessionList();
  }
}

function renderSessionList() {
  sessionList.innerHTML = '';
  if (sessions.length === 0) {
    const emptyItem = document.createElement('div');
    emptyItem.className = 'session-item';
    emptyItem.style.opacity = '0.5';
    emptyItem.textContent = 'No past chats yet';
    sessionList.appendChild(emptyItem);
    return;
  }

  sessions.forEach((s) => {
    const item = document.createElement('div');
    item.className = 'session-item' + (s.id === currentSessionId ? ' active' : '');
    item.textContent = s.title;
    item.title = s.title;

    item.addEventListener('click', () => {
      currentSessionId = s.id;
      renderSessionList();
    });

    sessionList.appendChild(item);
  });
}

function scrollToBottom() {
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

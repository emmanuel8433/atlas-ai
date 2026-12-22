
const API_BASE = "";

const elements = {
    sidebar: document.getElementById("sidebar"),
    sidebarClose: document.getElementById("sidebarClose"),
    newChat: document.getElementById("newChat"),
    conversationCount: document.getElementById("conversationCount"),
    conversationList: document.getElementById("conversationList"),

    menuButton: document.getElementById("menuButton"),
    connectionStatus: document.getElementById("connectionStatus"),
    connectionText: document.getElementById("connectionText"),

    welcomeScreen: document.getElementById("welcomeScreen"),
    chatArea: document.getElementById("chatArea"),
    messages: document.getElementById("messages"),

    selectedDocument: document.getElementById("selectedDocument"),
    documentName: document.getElementById("documentName"),
    removeDocument: document.getElementById("removeDocument"),

    chatForm: document.getElementById("chatForm"),
    questionInput: document.getElementById("questionInput"),
    documentInput: document.getElementById("documentInput"),
    uploadButton: document.getElementById("uploadButton"),
    sendButton: document.getElementById("sendButton"),
    sendButtonText: document.getElementById("sendButtonText"),

    toastContainer: document.getElementById("toastContainer")
};

let activeConversationId = null;
let selectedFile = null;
let isSending = false;
let conversations = [];

/* API REQUEST */

async function apiRequest(endpoint, options = {}) {
    const response = await fetch(`${API_BASE}${endpoint}`, {
        ...options
    });

    const contentType = response.headers.get("content-type") || "";

    let data = {};

    if (contentType.includes("application/json")) {
        data = await response.json();
    } else {
        data = { detail: await response.text() };
    }

    if (!response.ok) {
        throw new Error(
            data.detail || data.message || "Something went wrong."
        );
    }

    return data;
}

/* CONNECTION STATUS */

async function checkConnection() {
    try {
        await apiRequest("/health");

        elements.connectionStatus.classList.remove("disconnected");
        elements.connectionStatus.classList.add("connected");
        elements.connectionText.textContent = "Connected";
    } catch (error) {
        elements.connectionStatus.classList.remove("connected");
        elements.connectionStatus.classList.add("disconnected");
        elements.connectionText.textContent = "Disconnected";
    }
}

/* NOTIFICATIONS */

function showToast(message, type = "success") {
    const toast = document.createElement("div");

    toast.className = `toast ${type}`;
    toast.textContent = message;

    elements.toastContainer.appendChild(toast);

    setTimeout(() => {
        toast.remove();
    }, 3500);
}

/* SCREEN MANAGEMENT */

function showWelcomeScreen() {
    elements.welcomeScreen.hidden = false;
    elements.chatArea.hidden = true;
}

function showChatScreen() {
    elements.welcomeScreen.hidden = true;
    elements.chatArea.hidden = false;
}

/* MARKDOWN */

function renderMessageContent(content) {
    const text = String(content ?? "");

    if (!window.marked || !window.DOMPurify) {
        const paragraph = document.createElement("p");
        paragraph.textContent = text;
        return paragraph.outerHTML;
    }

    // Take the math out first so Markdown doesn't damage it
    const math = [];
    const pattern = /(```[\s\S]*?```|`[^`\n]*`)|\\\[([\s\S]+?)\\\]|\$\$([\s\S]+?)\$\$|\\\(([\s\S]+?)\\\)|\$(?!\s)([^$\n]+?)(?<!\s)\$(?!\d)/g;

    const protectedText = text.replace(pattern, (match, code, block1, block2, inline1, inline2) => {
        if (code) return code; // leave code blocks alone

        const block = block1 ?? block2;
        math.push({ tex: block ?? inline1 ?? inline2, display: block !== undefined });
        return `@@MATH${math.length - 1}@@`;
    });

    const html = DOMPurify.sanitize(marked.parse(protectedText));

    // Put the math back as formatted equations
    return html.replace(/@@MATH(\d+)@@/g, (match, i) => {
        const item = math[i];
        if (!item) return match;

        if (!window.katex) {
            return item.tex.replace(/&/g, "&amp;").replace(/</g, "&lt;");
        }

        return katex.renderToString(item.tex, {
            displayMode: item.display,
            throwOnError: false
        });
    });
}



/* ADD MESSAGE */

function addMessage(role, content) {
    showChatScreen();

    const message = document.createElement("div");
    message.className = `message ${role}`;

    const avatar = document.createElement("div");
    avatar.className = "message-avatar";
    avatar.textContent = role === "user" ? "Y" : "A";

    const body = document.createElement("div");
    body.className = "message-body";

    const heading = document.createElement("div");
    heading.className = "message-heading";
    heading.textContent = role === "user" ? "You" : "Atlas AI";

    const messageContent = document.createElement("div");
    messageContent.className = "message-content";

    messageContent.innerHTML = renderMessageContent(content);

    body.appendChild(heading);
    body.appendChild(messageContent);

    message.appendChild(avatar);
    message.appendChild(body);

    elements.messages.appendChild(message);

    scrollToBottom();

    return message;
}

/* TYPING INDICATOR */

function showTypingIndicator() {
    showChatScreen();

    const message = document.createElement("div");
    message.className = "message assistant";
    message.id = "typingIndicator";

    message.innerHTML = `
        <div class="message-avatar">A</div>

        <div class="message-body">
            <div class="message-heading">Atlas AI</div>

            <div class="typing-indicator">
                <span></span>
                <span></span>
                <span></span>
            </div>
        </div>
    `;

    elements.messages.appendChild(message);

    scrollToBottom();

    return message;
}

function scrollToBottom() {
    elements.chatArea.scrollTop = elements.chatArea.scrollHeight;
}

/* INPUT MANAGEMENT */

function updateSendButton() {
    const hasText = elements.questionInput.value.trim().length > 0;

    elements.sendButton.disabled = !hasText || isSending;
}

function resizeTextarea() {
    elements.questionInput.style.height = "auto";

    elements.questionInput.style.height =
        `${Math.min(elements.questionInput.scrollHeight, 150)}px`;
}

/* DOCUMENT MANAGEMENT */

function showSelectedDocument(file) {
    selectedFile = file;

    elements.documentName.textContent = file.name;
    elements.selectedDocument.hidden = false;
}

function removeSelectedDocument() {
    selectedFile = null;

    elements.documentInput.value = "";
    elements.selectedDocument.hidden = true;
}

/* FILE UPLOAD */

async function uploadDocument(file) {
    const formData = new FormData();

    formData.append("file", file);

    try {
        const result = await apiRequest("/upload/", {
            method: "POST",
            body: formData
        });

        showSelectedDocument(file);

        showToast(result.message || "Document uploaded successfully.");

        return result;
    } catch (error) {
        showToast(error.message || "Document upload failed.", "error");
        return null;
    }
}

/* LOAD CONVERSATIONS */

async function loadConversations() {
    try {
        const data = await apiRequest("/conversations");

        conversations = Array.isArray(data)
            ? data
            : data.conversations || [];

        renderConversations();
    } catch (error) {
        elements.conversationCount.textContent = "0";
        elements.conversationList.innerHTML = `
            <p class="conversation-empty">No conversations yet.</p>
        `;
    }
}

/* RENDER CONVERSATIONS */

function renderConversations() {
    elements.conversationCount.textContent = conversations.length;

    elements.conversationList.innerHTML = "";

    if (!conversations.length) {
        elements.conversationList.innerHTML = `
            <p class="conversation-empty">No conversations yet.</p>
        `;

        return;
    }

    conversations.forEach((conversation) => {
        const id = conversation.id || conversation.conversation_id;

        if (!id) return;

        const button = document.createElement("button");

        button.type = "button";
        button.className = "conversation-item";

        if (String(id) === String(activeConversationId)) {
            button.classList.add("active");
        }

        const title = document.createElement("span");

        title.textContent = conversation.title || "New conversation";

        button.appendChild(title);

        button.addEventListener("click", () => {
            openConversation(id);
        });

        elements.conversationList.appendChild(button);
    });
}

/* CREATE NEW CONVERSATION */

async function createConversation() {
    try {
        const data = await apiRequest("/conversations", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                title: "New conversation"
            })
        });

        const conversation = data.conversation || data;

        activeConversationId =
            conversation.id || conversation.conversation_id || null;

        await loadConversations();

        return activeConversationId;
    } catch (error) {
        console.error("Conversation creation:", error);

        activeConversationId = null;

        return null;
    }
}

/* OPEN CONVERSATION */

async function openConversation(id) {
    try {
        const data = await apiRequest(`/conversations/${encodeURIComponent(id)}`);

        activeConversationId = id;

        elements.messages.innerHTML = "";

        const conversation = data.conversation || data;
        const messages = conversation.messages || data.messages || [];

        if (messages.length) {
            messages.forEach((message) => {
                addMessage(message.role, message.content);
            });
        }

        showChatScreen();
        renderConversations();

        elements.sidebar.classList.remove("sidebar-open");
    } catch (error) {
        showToast("Could not load this conversation.", "error");
    }
}

/* NEW CHAT */

async function startNewChat() {
    activeConversationId = null;

    elements.messages.innerHTML = "";

    removeSelectedDocument();

    elements.questionInput.value = "";
    resizeTextarea();
    updateSendButton();

    showWelcomeScreen();

    elements.sidebar.classList.remove("sidebar-open");

    renderConversations();
}

/* SEND MESSAGE */

async function sendMessage(event) {
    event.preventDefault();

    const question = elements.questionInput.value.trim();

    if (!question || isSending) return;

    isSending = true;
    updateSendButton();

    addMessage("user", question);

    elements.questionInput.value = "";
    resizeTextarea();

    const typingIndicator = showTypingIndicator();

    try {
        const payload = {
            question: question
        };

        if (activeConversationId) {
            payload.conversation_id = activeConversationId;
        }

        const data = await apiRequest("/ai/ask", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        });

        typingIndicator.remove();

        const answer =
            data.answer ||
            data.response ||
            data.message ||
            "I couldn't generate a response.";

        addMessage("assistant", answer);

        if (data.conversation_id) {
            activeConversationId = data.conversation_id;
        }

        await loadConversations();

    } catch (error) {
        typingIndicator.remove();

        addMessage(
            "assistant",
            `I couldn't process your request. ${error.message}`
        );

    } finally {
        isSending = false;
        updateSendButton();
        elements.questionInput.focus();
    }
}

/* EVENT LISTENERS */

elements.chatForm.addEventListener("submit", sendMessage);

elements.questionInput.addEventListener("input", () => {
    resizeTextarea();
    updateSendButton();
});

elements.questionInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        elements.chatForm.requestSubmit();
    }
});

elements.newChat.addEventListener("click", startNewChat);

elements.menuButton.addEventListener("click", () => {
    elements.sidebar.classList.add("sidebar-open");
});

elements.sidebarClose.addEventListener("click", () => {
    elements.sidebar.classList.remove("sidebar-open");
});

elements.uploadButton.addEventListener("click", () => {
    elements.documentInput.click();
});

elements.documentInput.addEventListener("change", async () => {
    const file = elements.documentInput.files[0];

    if (!file) return;

    await uploadDocument(file);
});

elements.removeDocument.addEventListener("click", removeSelectedDocument);

/* SUGGESTION BUTTONS */

document.querySelectorAll(".suggestion").forEach((button) => {
    button.addEventListener("click", () => {
        const prompt = button.dataset.prompt;

        elements.questionInput.value = prompt;

        resizeTextarea();
        updateSendButton();

        elements.questionInput.focus();
    });
});

/* INITIALIZE APPLICATION */

async function initializeApp() {
    showWelcomeScreen();

    await checkConnection();

    await loadConversations();

    updateSendButton();
}

initializeApp();
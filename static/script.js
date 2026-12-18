

"use strict";

// ==================================================
// ATLAS AI - FRONTEND APPLICATION
// ==================================================

// --------------------------------------------------
// APPLICATION STATE
// --------------------------------------------------

let activeConversationId = null;
let activeDocument = null;
let isSending = false;
let isUploading = false;

// --------------------------------------------------
// DOM ELEMENTS
// --------------------------------------------------

const elements = {
    conversationList: document.getElementById("conversationList"),
    conversationCount: document.getElementById("conversationCount"),

    newChat: document.getElementById("newChat"),

    welcomeScreen: document.getElementById("welcomeScreen"),
    chatArea: document.getElementById("chatArea"),
    messages: document.getElementById("messages"),

    chatForm: document.getElementById("chatForm"),
    questionInput: document.getElementById("questionInput"),
    sendButton: document.getElementById("sendButton"),
    sendButtonText: document.getElementById("sendButtonText"),

    documentInput: document.getElementById("documentInput"),
    uploadButton: document.getElementById("uploadButton"),
    selectedDocument: document.getElementById("selectedDocument"),
    documentName: document.getElementById("documentName"),
    removeDocument: document.getElementById("removeDocument"),

    connectionStatus: document.getElementById("connectionStatus"),
    connectionText: document.getElementById("connectionText"),

    toastContainer: document.getElementById("toastContainer"),

    menuButton: document.getElementById("menuButton"),
    sidebarClose: document.getElementById("sidebarClose"),
    sidebar: document.getElementById("sidebar")
};

// --------------------------------------------------
// API HELPER
// --------------------------------------------------

async function apiRequest(url, options = {}) {

    const response = await fetch(url, options);

    let data;

    try {
        data = await response.json();
    } catch {
        data = {};
    }

    if (!response.ok) {
        throw new Error(
            data.detail || data.message || "Something went wrong."
        );
    }

    return data;
}

// --------------------------------------------------
// NOTIFICATIONS
// --------------------------------------------------

function showToast(message, type = "info") {

    const toast = document.createElement("div");

    toast.className = `toast toast-${type}`;
    toast.textContent = message;

    elements.toastContainer.appendChild(toast);

    requestAnimationFrame(() => {
        toast.classList.add("show");
    });

    setTimeout(() => {
        toast.classList.remove("show");

        setTimeout(() => {
            toast.remove();
        }, 300);

    }, 3500);
}

// --------------------------------------------------
// CONNECTION STATUS
// --------------------------------------------------

async function checkConnection() {

    try {
        await apiRequest("/health");

        elements.connectionText.textContent = "Connected";

        elements.connectionStatus.classList.remove("disconnected");
        elements.connectionStatus.classList.add("connected");

    } catch (error) {

        elements.connectionText.textContent = "Disconnected";

        elements.connectionStatus.classList.remove("connected");
        elements.connectionStatus.classList.add("disconnected");

        console.error("Atlas AI connection error:", error);
    }
}

// --------------------------------------------------
// CHAT DISPLAY
// --------------------------------------------------

function showWelcomeScreen() {

    elements.welcomeScreen.hidden = false;
    elements.chatArea.hidden = true;
}

function showChatScreen() {

    elements.welcomeScreen.hidden = true;
    elements.chatArea.hidden = false;
}

function scrollToBottom() {

    requestAnimationFrame(() => {
        elements.messages.scrollTop = elements.messages.scrollHeight;
    });
}

// --------------------------------------------------
// MESSAGE RENDERING
// --------------------------------------------------

function renderMessageContent(role, content) {

    if (role === "user") {

        const paragraph = document.createElement("p");
        paragraph.textContent = content;

        return paragraph;
    }

    const messageContent = document.createElement("div");

    messageContent.className = "markdown-content";

    let html = content;

    if (typeof marked !== "undefined") {
        html = marked.parse(content);
    } else {
        html = `<p>${escapeHTML(content)}</p>`;
    }

    if (typeof DOMPurify !== "undefined") {
        messageContent.innerHTML = DOMPurify.sanitize(html);
    } else {
        messageContent.textContent = content;
    }

    return messageContent;
}

function escapeHTML(value) {

    return String(value).replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[character]);
}

function addMessage(role, content) {

    showChatScreen();

    const message = document.createElement("div");

    message.className = `message message-${role}`;

    const avatar = document.createElement("div");

    avatar.className = "message-avatar";

    avatar.textContent = role === "assistant" ? "A" : "Y";

    const body = document.createElement("div");

    body.className = "message-body";

    const heading = document.createElement("div");

    heading.className = "message-heading";

    heading.textContent = role === "assistant" ? "Atlas AI" : "You";

    const contentContainer = document.createElement("div");

    contentContainer.className = "message-content";

    contentContainer.appendChild(
        renderMessageContent(role, content)
    );

    body.append(heading, contentContainer);

    message.append(avatar, body);

    elements.messages.appendChild(message);

    scrollToBottom();

    return message;
}

// --------------------------------------------------
// TYPING INDICATOR
// --------------------------------------------------

function showTypingIndicator() {

    const indicator = document.createElement("div");

    indicator.className = "message message-assistant typing-message";
    indicator.id = "typingIndicator";

    indicator.innerHTML = `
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

    elements.messages.appendChild(indicator);

    scrollToBottom();
}

function removeTypingIndicator() {

    const indicator = document.getElementById("typingIndicator");

    if (indicator) {
        indicator.remove();
    }
}

// --------------------------------------------------
// CONVERSATION MANAGEMENT
// --------------------------------------------------

async function createConversation() {

    const data = await apiRequest("/conversations", {
        method: "POST"
    });

    activeConversationId = data.conversation.id;

    await loadConversations();

    return activeConversationId;
}

async function ensureConversation() {

    if (activeConversationId) {
        return activeConversationId;
    }

    return await createConversation();
}

// --------------------------------------------------
// LOAD CONVERSATION LIST
// --------------------------------------------------

async function loadConversations() {

    try {

        const data = await apiRequest("/conversations");

        const conversations = data.conversations || [];

        elements.conversationList.innerHTML = "";

        elements.conversationCount.textContent = conversations.length;

        if (conversations.length === 0) {

            const empty = document.createElement("div");

            empty.className = "conversation-empty";
            empty.textContent = "Your conversations will appear here.";

            elements.conversationList.appendChild(empty);

            return;
        }

        conversations.forEach(conversation => {

            const item = document.createElement("div");

            item.className = "conversation-item";

            if (conversation.id === activeConversationId) {
                item.classList.add("active");
            }

            const openButton = document.createElement("button");

            openButton.type = "button";
            openButton.className = "conversation-open";
            openButton.textContent = conversation.title || "New conversation";
            openButton.title = conversation.title || "New conversation";

            openButton.addEventListener("click", () => {
                openConversation(conversation.id);
            });

            const deleteButton = document.createElement("button");

            deleteButton.type = "button";
            deleteButton.className = "conversation-delete";
            deleteButton.textContent = "×";
            deleteButton.title = "Delete conversation";
            deleteButton.setAttribute("aria-label", "Delete conversation");

            deleteButton.addEventListener("click", event => {
                event.stopPropagation();
                deleteConversation(conversation.id);
            });

            item.append(openButton, deleteButton);

            elements.conversationList.appendChild(item);
        });

    } catch (error) {

        console.error("Conversation loading error:", error);

        showToast("Could not load your conversations.", "error");
    }
}

// --------------------------------------------------
// OPEN AN EXISTING CONVERSATION
// --------------------------------------------------

async function openConversation(conversationId) {

    if (isSending) {
        showToast("Please wait for the current response to finish.");
        return;
    }

    try {

        const data = await apiRequest(
            `/conversations/${conversationId}`
        );

        activeConversationId = conversationId;

        elements.messages.innerHTML = "";

        const messages = data.messages || [];

        if (messages.length > 0) {

            messages.forEach(message => {
                addMessage(message.role, message.content);
            });

        } else {
            showChatScreen();
        }

        // Restore the document attached to this conversation.
        const conversation = data.conversation;

        if (
            conversation.document_filename &&
            conversation.document_context
        ) {

            activeDocument = {
                filename: conversation.document_filename,
                text: conversation.document_context
            };

            updateDocumentDisplay();

        } else {

            activeDocument = null;

            updateDocumentDisplay();
        }

        await loadConversations();

        closeSidebar();

        scrollToBottom();

    } catch (error) {

        console.error("Open conversation error:", error);

        showToast(error.message || "Could not open conversation.", "error");
    }
}

// --------------------------------------------------
// DELETE CONVERSATION
// --------------------------------------------------

async function deleteConversation(conversationId) {

    const confirmed = confirm(
        "Are you sure you want to permanently delete this conversation?"
    );

    if (!confirmed) return;

    try {

        await apiRequest(`/conversations/${conversationId}`, {
            method: "DELETE"
        });

        if (activeConversationId === conversationId) {
            startNewConversation();
        }

        await loadConversations();

        showToast("Conversation deleted successfully.", "success");

    } catch (error) {

        console.error("Delete conversation error:", error);

        showToast(error.message || "Could not delete conversation.", "error");
    }
}

// --------------------------------------------------
// NEW CONVERSATION
// --------------------------------------------------

function startNewConversation() {

    if (isSending) {
        showToast("Please wait for the current response to finish.");
        return;
    }

    activeConversationId = null;

    activeDocument = null;

    elements.messages.innerHTML = "";

    elements.questionInput.value = "";

    elements.questionInput.style.height = "auto";

    updateDocumentDisplay();

    showWelcomeScreen();

    loadConversations();

    closeSidebar();
}

// --------------------------------------------------
// DOCUMENT DISPLAY
// --------------------------------------------------

function updateDocumentDisplay() {

    if (activeDocument) {

        elements.selectedDocument.hidden = false;

        elements.documentName.textContent = activeDocument.filename;

    } else {

        elements.selectedDocument.hidden = true;

        elements.documentName.textContent = "";
    }
}

// --------------------------------------------------
// DOCUMENT UPLOAD
// --------------------------------------------------

async function uploadDocument(file) {

    if (!file) return;

    if (isUploading) return;

    const extension = file.name.split(".").pop().toLowerCase();

    if (!["pdf", "txt"].includes(extension)) {

        showToast("Only PDF and TXT documents are supported.", "error");

        return;
    }

    if (file.size > 10 * 1024 * 1024) {

        showToast("File exceeds the 10 MB upload limit.", "error");

        return;
    }

    if (file.size === 0) {

        showToast("The selected file is empty.", "error");

        return;
    }

    isUploading = true;

    elements.uploadButton.disabled = true;

    elements.uploadButton.classList.add("uploading");

    const originalText = elements.uploadButton.innerHTML;

    elements.uploadButton.innerHTML = "Uploading...";

    try {

        const formData = new FormData();

        formData.append("file", file);

        const data = await apiRequest("/upload/", {
            method: "POST",
            body: formData
        });

        activeDocument = {
            filename: data.filename,
            text: data.extracted_text,
            pages: data.total_pages,
            type: data.file_type
        };

        updateDocumentDisplay();

        // If this conversation already exists, save the document
        // against that conversation immediately.
        if (activeConversationId) {

            await saveDocumentToConversation();
        }

        showToast(
            `${data.filename} uploaded successfully.`,
            "success"
        );

    } catch (error) {

        console.error("Upload error:", error);

        showToast(error.message || "Document upload failed.", "error");

    } finally {

        isUploading = false;

        elements.uploadButton.disabled = false;

        elements.uploadButton.classList.remove("uploading");

        elements.uploadButton.innerHTML = originalText;

        elements.documentInput.value = "";
    }
}

// --------------------------------------------------
// SAVE DOCUMENT TO CURRENT CONVERSATION
// --------------------------------------------------

async function saveDocumentToConversation() {

    if (!activeConversationId || !activeDocument) return;

    await apiRequest(
        `/conversations/${activeConversationId}/document`,
        {
            method: "PUT",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                filename: activeDocument.filename,
                context: activeDocument.text
            })
        }
    );
}

// --------------------------------------------------
// REMOVE ATTACHED DOCUMENT
// --------------------------------------------------

async function removeAttachedDocument() {

    try {

        if (activeConversationId && activeDocument) {

            await apiRequest(
                `/conversations/${activeConversationId}/document`,
                {
                    method: "DELETE"
                }
            );
        }

        activeDocument = null;

        updateDocumentDisplay();

        showToast("Document removed.", "success");

    } catch (error) {

        console.error("Document removal error:", error);

        showToast("Could not remove document.", "error");
    }
}

// --------------------------------------------------
// SEND MESSAGE TO ATLAS AI
// --------------------------------------------------

async function sendMessage(question) {

    question = question.trim();

    if (!question) return;

    if (isSending) return;

    if (isUploading) {
        showToast("Wait for your document to finish uploading.");
        return;
    }

    isSending = true;

    elements.sendButton.disabled = true;

    elements.sendButton.classList.add("sending");

    const inputValue = question;

    elements.questionInput.value = "";

    elements.questionInput.style.height = "auto";

    // Display the user's message immediately.
    addMessage("user", inputValue);

    showTypingIndicator();

    try {

        // Reuse the current conversation or create one.
        const conversationId = await ensureConversation();

        // Save document attachment before sending the question.
        if (activeDocument) {
            await saveDocumentToConversation();
        }

        const payload = {
            question: inputValue,
            conversation_id: conversationId
        };

        if (activeDocument) {

            payload.document_context = activeDocument.text;

            payload.document_filename = activeDocument.filename;
        }

        const data = await apiRequest("/ai/ask", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(payload)
        });

        removeTypingIndicator();

        if (!data.success) {
            throw new Error("The AI could not process your message.");
        }

        // The backend may return a new ID if one was created.
        activeConversationId = data.conversation_id;

        addMessage("assistant", data.answer);

        await loadConversations();

    } catch (error) {

        removeTypingIndicator();

        console.error("AI request error:", error);

        addMessage(
            "assistant",
            `I couldn't complete that request. ${error.message || "Please try again."}`
        );

        showToast("Message could not be processed.", "error");

    } finally {

        isSending = false;

        elements.sendButton.disabled = false;

        elements.sendButton.classList.remove("sending");

        elements.questionInput.focus();

        await loadConversations();
    }
}

// --------------------------------------------------
// SUMMARIZE DOCUMENT
// --------------------------------------------------

async function summarizeCurrentDocument() {

    if (!activeDocument) {

        showToast("Upload a document first.", "error");

        return;
    }

    const question = `Please provide a comprehensive summary of the document "${activeDocument.filename}". Include its main ideas, important findings, and key points.`;

    await sendMessage(question);
}

// --------------------------------------------------
// TEXTAREA AUTO RESIZE
// --------------------------------------------------

function resizeTextarea() {

    elements.questionInput.style.height = "auto";

    elements.questionInput.style.height =
        Math.min(elements.questionInput.scrollHeight, 180) + "px";
}

// --------------------------------------------------
// SIDEBAR CONTROLS
// --------------------------------------------------

function openSidebar() {

    elements.sidebar.classList.add("sidebar-open");
}

function closeSidebar() {

    elements.sidebar.classList.remove("sidebar-open");
}

// --------------------------------------------------
// EVENT LISTENERS
// --------------------------------------------------

// New conversation.
elements.newChat.addEventListener("click", startNewConversation);

// Submit chat form.
elements.chatForm.addEventListener("submit", async event => {

    event.preventDefault();

    const question = elements.questionInput.value;

    await sendMessage(question);
});

// Enter sends a message.
// Shift + Enter creates a new line.
elements.questionInput.addEventListener("keydown", event => {

    if (
        event.key === "Enter" &&
        !event.shiftKey &&
        !event.isComposing
    ) {

        event.preventDefault();

        elements.chatForm.requestSubmit();
    }
});

// Resize textarea.
elements.questionInput.addEventListener("input", resizeTextarea);

// Upload button.
elements.uploadButton.addEventListener("click", () => {

    if (!isUploading) {
        elements.documentInput.click();
    }
});

// Document selection.
elements.documentInput.addEventListener("change", event => {

    const file = event.target.files[0];

    if (file) {
        uploadDocument(file);
    }
});

// Remove document.
elements.removeDocument.addEventListener(
    "click",
    removeAttachedDocument
);

// Suggestion cards.
document.querySelectorAll(".suggestion-card").forEach(button => {

    button.addEventListener("click", () => {

        const prompt = button.dataset.prompt;

        if (prompt) {
            elements.questionInput.value = prompt;

            resizeTextarea();

            elements.questionInput.focus();
        }
    });
});

// Sidebar mobile controls.
elements.menuButton.addEventListener("click", openSidebar);

elements.sidebarClose.addEventListener("click", closeSidebar);

// --------------------------------------------------
// APPLICATION INITIALIZATION
// --------------------------------------------------

async function initializeAtlasAI() {

    showWelcomeScreen();

    updateDocumentDisplay();

    await checkConnection();

    await loadConversations();

    elements.questionInput.focus();

}

// Start the application.
initializeAtlasAI();
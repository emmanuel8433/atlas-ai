

const chatForm = document.getElementById("chatForm");
const questionInput = document.getElementById("questionInput");
const messages = document.getElementById("messages");
const sendButton = document.getElementById("sendButton");
const welcome = document.getElementById("welcome");
const newChatButton = document.getElementById("newChat");
const chatArea = document.getElementById("chatArea");

// Document upload elements
const documentInput = document.getElementById("documentInput");
const uploadButton = document.getElementById("uploadButton");
const selectedDocument = document.getElementById("selectedDocument");
const documentName = document.getElementById("documentName");
const removeDocumentButton = document.getElementById("removeDocument");

let activeDocument = null;
let uploading = false;

// ==========================================
// RENDER CHAT MESSAGES
// ==========================================

function addMessage(role, content) {
    const message = document.createElement("div");
    message.className = `message ${role}`;

    const avatar = document.createElement("div");
    avatar.className = "message-avatar";
    avatar.textContent = role === "user" ? "YOU" : "AI";

    const wrapper = document.createElement("div");

    const name = document.createElement("div");
    name.className = "message-name";
    name.textContent = role === "user" ? "You" : "Atlas AI";

    const messageContent = document.createElement("div");
    messageContent.className = "message-content";

    if (role === "assistant") {
        renderMarkdown(messageContent, content);
    } else {
        messageContent.textContent = content;
    }

    wrapper.appendChild(name);
    wrapper.appendChild(messageContent);

    message.appendChild(avatar);
    message.appendChild(wrapper);

    messages.appendChild(message);

    scrollToBottom();

    return message;
}

// ==========================================
// MARKDOWN RENDERING
// ==========================================

function renderMarkdown(element, content) {
    if (
        typeof marked !== "undefined" &&
        typeof DOMPurify !== "undefined"
    ) {
        element.innerHTML = DOMPurify.sanitize(
            marked.parse(content || "")
        );
    } else {
        element.textContent = content || "";
    }
}

// ==========================================
// SCROLL TO LATEST MESSAGE
// ==========================================

function scrollToBottom() {
    chatArea.scrollTop = chatArea.scrollHeight;
}

// ==========================================
// DOCUMENT DISPLAY
// ==========================================

function showDocumentStatus(message) {
    documentName.textContent = message;
    selectedDocument.hidden = false;
}

function clearDocumentDisplay() {
    selectedDocument.hidden = true;
    documentName.textContent = "";
}

// ==========================================
// REMOVE DOCUMENT
// ==========================================

function removeActiveDocument(showMessage = true) {
    activeDocument = null;

    documentInput.value = "";

    clearDocumentDisplay();

    if (showMessage) {
        addMessage(
            "assistant",
            "The attached document has been removed. You can continue our conversation."
        );
    }
}

removeDocumentButton.addEventListener("click", function() {
    removeActiveDocument(true);
});

// ==========================================
// OPEN FILE SELECTOR
// ==========================================

uploadButton.addEventListener("click", function() {
    if (uploading) return;

    documentInput.click();
});

// ==========================================
// UPLOAD DOCUMENT TO FASTAPI
// ==========================================

documentInput.addEventListener("change", async function() {

    const file = documentInput.files[0];

    if (!file) return;

    const extension = file.name
        .substring(file.name.lastIndexOf("."))
        .toLowerCase();

    // Validate file extension
    if (![".pdf", ".txt"].includes(extension)) {
        alert("Please select a PDF or TXT document.");
        documentInput.value = "";
        return;
    }

    // Maximum file size: 10 MB
    if (file.size > 10 * 1024 * 1024) {
        alert("The maximum file size is 10 MB.");
        documentInput.value = "";
        return;
    }

    uploading = true;

    uploadButton.disabled = true;
    sendButton.disabled = true;

    showDocumentStatus(`Processing ${file.name}...`);

    try {

        const formData = new FormData();

        formData.append("file", file);

        const response = await fetch("/upload/", {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.detail || "Document upload failed."
            );
        }

        if (!data.extracted_text) {
            throw new Error(
                "No readable text was extracted from this document."
            );
        }

        // Save document context for Atlas AI
        activeDocument = {
            filename: data.filename,
            text: data.extracted_text,
            pages: data.total_pages,
            type: data.file_type
        };

        const pageInfo = data.file_type === "PDF"
            ? ` (${data.total_pages} pages)`
            : "";

        const truncatedInfo = data.truncated
            ? " Content was shortened to fit the AI context limit."
            : "";

        // Display uploaded document
        showDocumentStatus(
            `📎 ${data.filename}${pageInfo}`
        );

        welcome.style.display = "none";

        addMessage(
            "assistant",
            `**Document uploaded successfully!**\n\n` +
            `I've extracted the readable content from **${data.filename}**.\n\n` +
            `You can now ask me to:\n\n` +
            `- Summarize the document.\n` +
            `- Explain specific sections.\n` +
            `- Answer questions about its contents.\n` +
            `- Identify important information.\n\n` +
            `${truncatedInfo}`
        );

    } catch (error) {

        activeDocument = null;

        clearDocumentDisplay();

        console.error("Document upload error:", error);

        alert(error.message);

    } finally {

        uploading = false;

        uploadButton.disabled = false;
        sendButton.disabled = false;

        documentInput.value = "";

    }

});

// ==========================================
// SEND QUESTION TO ATLAS AI
// ==========================================

async function sendQuestion(question) {

    question = question.trim();

    if (!question || sendButton.disabled || uploading) {
        return;
    }

    welcome.style.display = "none";

    addMessage("user", question);

    questionInput.value = "";
    questionInput.style.height = "auto";

    sendButton.disabled = true;

    const loadingMessage = addMessage(
        "assistant",
        "Thinking..."
    );

    const answerElement =
        loadingMessage.querySelector(".message-content");

    answerElement.classList.add("typing");

    try {

        const response = await fetch("/ai/ask", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                question: question,

                document_context: activeDocument
                    ? activeDocument.text
                    : null,

                document_filename: activeDocument
                    ? activeDocument.filename
                    : null

            })

        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.detail || "The AI request failed."
            );
        }

        if (!data.answer) {
            throw new Error(
                "Atlas AI returned an empty response."
            );
        }

        renderMarkdown(answerElement, data.answer);

    } catch (error) {

        answerElement.textContent =
            "Error: " + error.message;

        console.error("AI request error:", error);

    } finally {

        answerElement.classList.remove("typing");

        sendButton.disabled = false;

        questionInput.focus();

        scrollToBottom();

    }

}

// ==========================================
// SUBMIT MESSAGE
// ==========================================

chatForm.addEventListener("submit", function(event) {

    event.preventDefault();

    sendQuestion(questionInput.value);

});

// ==========================================
// AUTO-RESIZE TEXTAREA
// ==========================================

questionInput.addEventListener("input", function() {

    this.style.height = "auto";

    this.style.height =
        Math.min(this.scrollHeight, 150) + "px";

});

// ==========================================
// ENTER TO SEND
// SHIFT + ENTER FOR NEW LINE
// ==========================================

questionInput.addEventListener("keydown", function(event) {

    if (
        event.key === "Enter" &&
        !event.shiftKey &&
        !event.isComposing
    ) {

        event.preventDefault();

        chatForm.requestSubmit();

    }

});

// ==========================================
// SUGGESTED PROMPTS
// ==========================================

document.querySelectorAll(".suggestion").forEach(button => {

    button.addEventListener("click", function() {

        sendQuestion(this.dataset.prompt);

    });

});

// ==========================================
// NEW CONVERSATION
// ==========================================

newChatButton.addEventListener("click", function() {

    messages.innerHTML = "";

    welcome.style.display = "block";

    questionInput.value = "";
    questionInput.style.height = "auto";

    sendButton.disabled = false;

    removeActiveDocument(false);

    questionInput.focus();

});

// ==========================================
// INITIAL STATE
// ==========================================

clearDocumentDisplay();
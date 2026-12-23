
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useState, useRef, useEffect } from "react";

import {
  Menu,
  Plus,
  Paperclip,
  ArrowUp,
  FileText,
  MessageSquare,
  X,
  Sparkles,
  Trash2,
  LoaderCircle,
  Bot,
  Download
} from "lucide-react";

import {
  saveChat,
  saveMessage,
  getChats,
  getChat,
  getMessages,
  deleteChat
} from "./database/db";

import "./App.css";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const SUPPORTED_EXTENSIONS = [
  "pdf",
  "docx",
  "jpg",
  "jpeg",
  "png",
  "webp"
];

const MAX_FILE_SIZE = 15 * 1024 * 1024;
const MAX_UPLOAD_FILES = 10;

// Detect requests that involve modifying or processing files.
function isFileOperationIntent(message) {
  const text = message.toLowerCase();

  const operationKeywords = [
    /\b(rotate|turn)\b/,
    /\b(split|separate)\b/,
    /\b(merge|combine|join)\b/,
    /\b(compress|reduce file size)\b/,
    /\b(resize|change dimensions)\b/,
    /\b(convert|change format)\b/,
    /\b(extract pages|select pages|remove pages|delete pages)\b/,
    /\b(reorder pages|rearrange pages)\b/,
    /\b(find and replace|replace text|search and replace)\b/,
    /\b(crop|flip|watermark)\b/,
    /\b(add page numbers|number pages)\b/,
    /\b(brightness|contrast|colors)\b/,
    /\b(remove background)\b/,
    /\b(add text to image|write text on image)\b/,
    /\b(translate image text|ocr image)\b/,
    /\b(compare pdfs?|compare documents?)\b/
  ];

  return operationKeywords.some((pattern) => pattern.test(text));
}

// Get the generated filename from the backend response.
function getDownloadFilename(response, fallback) {
  const disposition =
    response.headers.get("content-disposition") || "";

  const encodedMatch = disposition.match(
    /filename\*=UTF-8''([^;]+)/i
  );

  if (encodedMatch) {
    try {
      return decodeURIComponent(encodedMatch[1]);
    } catch {
      return fallback;
    }
  }

  const normalMatch = disposition.match(
    /filename="?([^";]+)"?/i
  );

  return normalMatch?.[1] || fallback;
}

// Download a file saved in the chat message.
function downloadAttachment(attachment) {
  if (!attachment?.blob) {
    alert("This file is not available in the saved conversation.");
    return;
  }

  const downloadUrl = URL.createObjectURL(attachment.blob);
  const link = document.createElement("a");

  link.href = downloadUrl;
  link.download = attachment.name || "processed_file";

  document.body.appendChild(link);
  link.click();
  link.remove();

  window.setTimeout(() => {
    URL.revokeObjectURL(downloadUrl);
  }, 60000);
}

function App() {
  const [message, setMessage] = useState("");
  const [files, setFiles] = useState([]);

  const [documentText, setDocumentText] = useState("");
  const [documentName, setDocumentName] = useState("");

  const [chats, setChats] = useState([]);
  const [messages, setMessages] = useState([]);
  const [currentChatId, setCurrentChatId] = useState(null);

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [isProcessing, setIsProcessing] = useState(false);
  const [processingStatus, setProcessingStatus] = useState("");

  const fileInput = useRef(null);

  // Load chat history and restore the last active conversation.
  useEffect(() => {
    let cancelled = false;

    async function loadHistory() {
      try {
        const savedChats = await getChats();

        if (cancelled) return;

        setChats(savedChats);

        const lastChatId = localStorage.getItem(
          "chatpdf_last_chat"
        );

        if (lastChatId) {
          const savedChat = await getChat(Number(lastChatId));

          if (cancelled) return;

          if (savedChat) {
            const savedMessages = await getMessages(savedChat.id);

            if (cancelled) return;

            setCurrentChatId(savedChat.id);
            setMessages(savedMessages);
            setDocumentText(savedChat.documentText || "");
            setDocumentName(savedChat.documentName || "");
          } else {
            localStorage.removeItem("chatpdf_last_chat");
          }
        }
      } catch (error) {
        console.error("Could not restore chat:", error);
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadHistory();

    return () => {
      cancelled = true;
    };
  }, []);

  // Remember the active conversation.
  useEffect(() => {
    if (loading) return;

    if (currentChatId) {
      localStorage.setItem(
        "chatpdf_last_chat",
        String(currentChatId)
      );
    } else {
      localStorage.removeItem("chatpdf_last_chat");
    }
  }, [currentChatId, loading]);

  const refreshChats = async () => {
    try {
      const savedChats = await getChats();
      setChats(savedChats);
    } catch (error) {
      console.error("Could not refresh chats:", error);
    }
  };

  // Start a new conversation.
  const newChat = () => {
    setCurrentChatId(null);
    setMessages([]);
    setMessage("");
    setFiles([]);
    setDocumentText("");
    setDocumentName("");
    setProcessingStatus("");
    setSidebarOpen(false);

    localStorage.removeItem("chatpdf_last_chat");

    if (fileInput.current) {
      fileInput.current.value = "";
    }
  };

  // Open an existing conversation.
  const openChat = async (chat) => {
    try {
      const savedChat = await getChat(chat.id);

      if (!savedChat) {
        throw new Error("Conversation not found.");
      }

      const savedMessages = await getMessages(chat.id);

      setCurrentChatId(chat.id);
      setMessages(savedMessages);
      setDocumentText(savedChat.documentText || "");
      setDocumentName(savedChat.documentName || "");

      setFiles([]);
      setMessage("");
      setProcessingStatus("");
      setSidebarOpen(false);

      localStorage.setItem(
        "chatpdf_last_chat",
        String(chat.id)
      );

      if (fileInput.current) {
        fileInput.current.value = "";
      }
    } catch (error) {
      console.error("Could not open chat:", error);
      alert("Could not open this conversation.");
    }
  };

  // Delete a conversation.
  const removeChat = async (id) => {
    try {
      await deleteChat(id);

      if (currentChatId === id) {
        newChat();
      }

      await refreshChats();
    } catch (error) {
      console.error("Could not delete chat:", error);
      alert("Could not delete this conversation.");
    }
  };

  // Validate and add selected files.
  const handleFiles = (e) => {
    const selectedFiles = Array.from(e.target.files || []);

    if (!selectedFiles.length) return;

    const combinedFiles = [...files, ...selectedFiles];

    if (combinedFiles.length > MAX_UPLOAD_FILES) {
      alert(`You can upload a maximum of ${MAX_UPLOAD_FILES} files.`);
      e.target.value = "";
      return;
    }

    for (const selected of selectedFiles) {
      const extension = selected.name
        .split(".")
        .pop()
        .toLowerCase();

      if (!SUPPORTED_EXTENSIONS.includes(extension)) {
        alert(
          "Supported formats: PDF, DOCX, JPG, JPEG, PNG, and WEBP."
        );
        e.target.value = "";
        return;
      }

      if (selected.size > MAX_FILE_SIZE) {
        alert(`${selected.name} exceeds the 15 MB file limit.`);
        e.target.value = "";
        return;
      }

      if (selected.size === 0) {
        alert(`${selected.name} is empty.`);
        e.target.value = "";
        return;
      }
    }

    const uniqueFiles = [
      ...files,
      ...selectedFiles.filter(
        (selected) =>
          !files.some(
            (existing) =>
              existing.name === selected.name &&
              existing.size === selected.size &&
              existing.lastModified === selected.lastModified
          )
      )
    ];

    setFiles(uniqueFiles);

    setDocumentName(
      uniqueFiles.length === 1
        ? uniqueFiles[0].name
        : `${uniqueFiles.length} files selected`
    );

    e.target.value = "";
  };

  // Remove selected uploads.
  const removeSelectedFiles = () => {
    setFiles([]);

    if (!documentText) {
      setDocumentName("");
    }

    if (fileInput.current) {
      fileInput.current.value = "";
    }
  };

  // Save and display an assistant response.
  // Optional attachment data is saved in IndexedDB too.
  const addAssistantMessage = async (
    chatId,
    content,
    attachment = null
  ) => {
    const assistantMessage = {
      chatId,
      role: "assistant",
      content,
      attachment,
      createdAt: Date.now()
    };

    await saveMessage(assistantMessage);

    setMessages((previous) => [
      ...previous,
      assistantMessage
    ]);

    return assistantMessage;
  };

  // Process single-file or multi-file operations.
  const processFileOperation = async (
    selectedFiles,
    instruction,
    chatId,
    existingChat
  ) => {
    const primaryFile = selectedFiles[0];

    setProcessingStatus(
      "ChatPDF AI is understanding your document request..."
    );

    const formData = new FormData();

    formData.append("instruction", instruction);
    formData.append("file", primaryFile);

    selectedFiles.slice(1).forEach((additionalFile) => {
      formData.append("files", additionalFile);
    });

    const response = await fetch(
      `${API_URL}/api/operations`,
      {
        method: "POST",
        body: formData
      }
    );

    const contentType =
      response.headers.get("content-type") || "";

    // Handle JSON responses, such as clarification or errors.
    if (contentType.includes("application/json")) {
      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail ||
          "The file operation could not be completed."
        );
      }

      if (data.status === "clarification_required") {
        await addAssistantMessage(
          chatId,
          data.message || "Please provide more details."
        );

        await refreshChats();
        return;
      }

      if (data.status === "success" && data.result) {
        await addAssistantMessage(chatId, data.result);
        await refreshChats();
        return;
      }

      throw new Error(
        data.message ||
        "Unexpected response from the operation service."
      );
    }

    if (!response.ok) {
      throw new Error("The file operation failed.");
    }

    setProcessingStatus(
      "Your document has been processed. Preparing your download..."
    );

    const blob = await response.blob();

    if (!blob.size) {
      throw new Error(
        "The processing service returned an empty file."
      );
    }

    const fallbackExtension =
      primaryFile.name.split(".").pop()?.toLowerCase() || "bin";

    const fallbackName = `processed_document.${fallbackExtension}`;

    const outputFilename = getDownloadFilename(
      response,
      fallbackName
    );

    // Store the generated file inside the assistant message.
    const attachment = {
      name: outputFilename,
      type: blob.type || "application/octet-stream",
      size: blob.size,
      blob
    };

    // IMPORTANT:
    // Do not add the processed file to the composer.
    // Clear the selected upload preview after successful processing.
    setFiles([]);

    if (fileInput.current) {
      fileInput.current.value = "";
    }

    // Keep the original document name in the conversation.
    const originalDocumentName =
      existingChat?.documentName || primaryFile.name;

    const originalDocumentText =
      existingChat?.documentText || documentText || "";

    setDocumentName(originalDocumentName);
    setDocumentText(originalDocumentText);

    await saveChat({
      ...existingChat,
      id: chatId,
      title: existingChat?.title || primaryFile.name,
      documentText: originalDocumentText,
      documentName: originalDocumentName
    });

    // Save the processed file as an assistant-message attachment.
    await addAssistantMessage(
      chatId,
      "Your requested operation has been completed successfully.",
      attachment
    );

    await refreshChats();
  };

  // Send chat messages and file requests.
  const sendMessage = async () => {
    if (
      (!message.trim() && files.length === 0) ||
      loading ||
      isProcessing
    ) {
      return;
    }

    const text = message.trim();
    const selectedFiles = [...files];

    setIsProcessing(true);

    let activeChatId = currentChatId;
    let existingChat = null;

    try {
      // Create a conversation if needed.
      if (!activeChatId) {
        activeChatId = await saveChat({
          title:
            selectedFiles[0]?.name ||
            text.slice(0, 40) ||
            "New chat",
          documentText: "",
          documentName:
            selectedFiles.length > 1
              ? `${selectedFiles.length} files selected`
              : selectedFiles[0]?.name || ""
        });

        setCurrentChatId(activeChatId);
      }

      existingChat = await getChat(activeChatId);

      let activeText = documentText || "";

      let activeDocumentName =
        documentName || selectedFiles[0]?.name || "";

      const userRequest =
        text || "Please summarize this document.";

      // Save the user message.
      const userMessage = {
        chatId: activeChatId,
        role: "user",
        content: userRequest,
        fileName:
          selectedFiles.length > 0
            ? selectedFiles.map((item) => item.name).join(", ")
            : null,
        createdAt: Date.now()
      };

      await saveMessage(userMessage);

      setMessages((previous) => [
        ...previous,
        userMessage
      ]);

      setMessage("");

      // Multi-file operations currently support PDF only.
      if (selectedFiles.length > 1) {
        const allPdfs = selectedFiles.every((selected) =>
          selected.name.toLowerCase().endsWith(".pdf")
        );

        if (!allPdfs) {
          throw new Error(
            "Multiple-file processing currently supports PDF files only."
          );
        }

        if (!text || !isFileOperationIntent(text)) {
          throw new Error(
            "Please specify what to do with the PDFs, such as 'Merge these PDFs' or 'Compare these two PDFs'."
          );
        }

        await processFileOperation(
          selectedFiles,
          text,
          activeChatId,
          existingChat
        );

        return;
      }

      // Single-file operation.
      if (
        selectedFiles.length === 1 &&
        text &&
        isFileOperationIntent(text)
      ) {
        await processFileOperation(
          selectedFiles,
          text,
          activeChatId,
          existingChat
        );

        return;
      }

      // Extract a newly uploaded document.
      if (selectedFiles.length === 1) {
        const selectedFile = selectedFiles[0];

        setProcessingStatus("Reading your document...");

        const formData = new FormData();
        formData.append("file", selectedFile);

        const extractResponse = await fetch(
          `${API_URL}/api/extract`,
          {
            method: "POST",
            body: formData
          }
        );

        let extractedData;

        try {
          extractedData = await extractResponse.json();
        } catch {
          throw new Error(
            "The document service returned an invalid response."
          );
        }

        if (!extractResponse.ok) {
          throw new Error(
            extractedData.detail ||
            "Document extraction failed."
          );
        }

        activeText = extractedData.text || "";
        activeDocumentName = selectedFile.name;

        if (!activeText.trim()) {
          throw new Error(
            "No readable content was found in this file."
          );
        }

        setDocumentText(activeText);
        setDocumentName(activeDocumentName);

        await saveChat({
          ...existingChat,
          id: activeChatId,
          title: selectedFile.name,
          documentText: activeText,
          documentName: selectedFile.name
        });
      }

      // Normal document chat.
      setProcessingStatus(
        "ChatPDF AI is processing your request..."
      );

      const chatResponse = await fetch(
        `${API_URL}/api/chat`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            document_text: activeText || "",
            message: userRequest
          })
        }
      );

      let chatData;

      try {
        chatData = await chatResponse.json();
      } catch {
        throw new Error(
          "The AI service returned an invalid response."
        );
      }

      if (!chatResponse.ok) {
        throw new Error(
          chatData.detail || "AI processing failed."
        );
      }

      if (!chatData.answer) {
        throw new Error(
          "The AI did not return an answer."
        );
      }

      await addAssistantMessage(
        activeChatId,
        chatData.answer
      );

      const chatTitle =
        existingChat?.title &&
        existingChat.title !== "New chat"
          ? existingChat.title
          : (
              selectedFiles[0]?.name ||
              userRequest.slice(0, 40)
            );

      await saveChat({
        ...existingChat,
        id: activeChatId,
        title: chatTitle,
        documentText: activeText || "",
        documentName: activeDocumentName
      });

      await refreshChats();

    } catch (error) {
      console.error("Chat processing error:", error);

      if (activeChatId) {
        await addAssistantMessage(
          activeChatId,
          `Sorry, something went wrong: ${error.message}`
        ).catch((saveError) => {
          console.error(
            "Could not save error message:",
            saveError
          );
        });
      }

      if (selectedFiles.length > 0) {
        setFiles(selectedFiles);

        setDocumentName(
          selectedFiles.length === 1
            ? selectedFiles[0].name
            : `${selectedFiles.length} files selected`
        );
      }

      if (activeChatId) {
        await refreshChats();
      }

    } finally {
      setIsProcessing(false);
      setProcessingStatus("");
    }
  };

  return (
    <div className="app">

      {sidebarOpen && (
        <div
          className="mobile-overlay"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`sidebar ${
          sidebarOpen ? "sidebar-open" : ""
        }`}
      >

        <div className="sidebar-header">

          <div className="brand">
            <div className="brand-icon">
              <FileText size={21} />
            </div>

            <span>
              ChatPDF <b>AI</b>
            </span>
          </div>

          <button
            className="icon-button"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
          >
            <X size={20} />
          </button>

        </div>

        <button className="new-chat" onClick={newChat}>
          <Plus size={19} />
          New chat
        </button>

        <div className="history-heading">
          RECENT CHATS
        </div>

        <div className="chat-history">

          {loading ? (
            <p className="empty-history">
              Loading conversations...
            </p>
          ) : chats.length === 0 ? (
            <p className="empty-history">
              Your conversations will appear here.
            </p>
          ) : (
            chats.map((chat) => (
              <div
                className={`history-row ${
                  currentChatId === chat.id
                    ? "active-chat"
                    : ""
                }`}
                key={chat.id}
              >

                <button
                  className="history-item"
                  onClick={() => openChat(chat)}
                >
                  <MessageSquare size={17} />
                  <span>{chat.title}</span>
                </button>

                <button
                  className="delete-chat"
                  onClick={() => removeChat(chat.id)}
                  aria-label="Delete conversation"
                >
                  <Trash2 size={15} />
                </button>

              </div>
            ))
          )}

        </div>

        <div className="sidebar-footer">
          <Sparkles size={16} />
          <span>Your AI document workspace</span>
        </div>

      </aside>

      {/* Main workspace */}
      <main className="main">

        <header className="topbar">

          <button
            className="icon-button menu-button"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open sidebar"
          >
            <Menu size={22} />
          </button>

          <div className="mobile-brand">

            <div className="brand-icon">
              <FileText size={19} />
            </div>

            <span>
              ChatPDF <b>AI</b>
            </span>

          </div>

          <div className="workspace-info">

            <span className="workspace-label">
              AI DOCUMENT WORKSPACE
            </span>

            {documentName && (
              <div className="active-document">
                <FileText size={15} />

                <span>{documentName}</span>

                <span className="document-status">
                  Attached
                </span>
              </div>
            )}

          </div>

          <button
            className="top-new-chat"
            onClick={newChat}
          >
            <Plus size={17} />
            New chat
          </button>

        </header>

        {/* Conversation area */}
        <section className="conversation">

          {messages.length === 0 ? (

            <section className="welcome-section">

              <div className="welcome-icon">
                <Sparkles size={25} />
              </div>

              <h1>What can I help with?</h1>

              <p>
                Upload a document or ask me anything.
              </p>

              <div className="suggestions">

                <button
                  onClick={() =>
                    setMessage("Summarize my document")
                  }
                >
                  <FileText size={17} />
                  Summarize a document
                </button>

                <button
                  onClick={() =>
                    setMessage(
                      "Explain this document in simple words"
                    )
                  }
                >
                  <Sparkles size={17} />
                  Explain my document
                </button>

                <button
                  onClick={() =>
                    setMessage(
                      "Extract important information"
                    )
                  }
                >
                  <MessageSquare size={17} />
                  Extract important information
                </button>

              </div>

            </section>

          ) : (

            <div className="message-list">

              {messages.map((item, index) => (

                <div
                  className={
                    item.role === "assistant"
                      ? "assistant-message"
                      : "user-message"
                  }
                  key={item.id || `${item.createdAt}-${index}`}
                >

                  {item.role === "assistant" && (
                    <div className="assistant-heading">
                      <Bot size={18} />
                      <span>ChatPDF AI</span>
                    </div>
                  )}

                  {item.fileName && (
                    <div className="message-file">
                      <FileText size={17} />
                      {item.fileName}
                    </div>
                  )}

                  {item.content && (
                    item.role === "assistant" ? (

                      <div className="markdown-content">

                        <ReactMarkdown
                          remarkPlugins={[remarkGfm]}
                          components={{
                            a: ({ node, ...props }) => (
                              <a
                                {...props}
                                target="_blank"
                                rel="noopener noreferrer"
                              />
                            )
                          }}
                        >
                          {item.content.replace(
                            /\\([\\`*_{}\[\]()#+\-.!>])/g,
                            "$1"
                          )}
                        </ReactMarkdown>

                      </div>

                    ) : (
                      <p>{item.content}</p>
                    )
                  )}

                  {/* Download card inside assistant message */}
                  {item.role === "assistant" &&
                    item.attachment?.blob && (

                    <div className="download-card">

                      <div className="download-file-info">

                        <div className="download-file-icon">
                          <FileText size={25} />
                        </div>

                        <div className="download-file-details">
                          <strong>
                            {item.attachment.name}
                          </strong>

                          <span>
                            Processed file
                            {item.attachment.size
                              ? ` · ${(item.attachment.size / 1024).toFixed(1)} KB`
                              : ""}
                          </span>
                        </div>

                      </div>

                      <button
                        className="download-file-button"
                        onClick={() =>
                          downloadAttachment(item.attachment)
                        }
                        type="button"
                      >
                        <Download size={18} />
                        Download file
                      </button>

                    </div>

                  )}

                </div>

              ))}

              {isProcessing && (
                <div className="assistant-message processing-message">

                  <LoaderCircle
                    size={18}
                    className="processing-icon"
                  />

                  <span>
                    {processingStatus || "Processing..."}
                  </span>

                </div>
              )}

            </div>

          )}

        </section>

        {/* Message composer */}
        <div className="composer-area">

          {files.length > 0 && (
            <div className="file-preview">

              <div className="file-preview-list">
                {files.map((selectedFile, index) => (
                  <div
                    className="message-file"
                    key={`${selectedFile.name}-${index}`}
                  >
                    <FileText size={17} />
                    <span>{selectedFile.name}</span>
                  </div>
                ))}
              </div>

              <button
                onClick={removeSelectedFiles}
                aria-label="Remove all files"
                title="Remove all files"
              >
                <X size={16} />
              </button>

            </div>
          )}

          <div className="composer">

            <input
              ref={fileInput}
              type="file"
              accept=".pdf,.docx,.jpg,.jpeg,.png,.webp"
              multiple
              hidden
              onChange={handleFiles}
            />

            <button
              className="attach-button"
              onClick={() => fileInput.current?.click()}
              aria-label="Upload files"
              disabled={isProcessing}
            >
              <Paperclip size={21} />
            </button>

            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Ask anything or tell me what to change..."
              rows={1}
              disabled={isProcessing}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  sendMessage();
                }
              }}
            />

            <button
              className="send-button"
              onClick={sendMessage}
              disabled={
                (!message.trim() && files.length === 0) ||
                isProcessing ||
                loading
              }
              aria-label="Send message"
            >
              {isProcessing ? (
                <LoaderCircle
                  size={20}
                  className="processing-icon"
                />
              ) : (
                <ArrowUp size={20} />
              )}
            </button>

          </div>

          <p className="privacy-note">
            Your conversations are saved in this browser.
          </p>

        </div>

      </main>

    </div>
  );
}

export default App;

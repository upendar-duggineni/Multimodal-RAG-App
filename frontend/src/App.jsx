
import { useCallback, useEffect, useRef, useState } from "react";
import {
  FileText,
  Image as ImageIcon,
  Music2,
  Video,
  UploadCloud,
  Paperclip,
  Send,
  RefreshCw,
  Sparkles,
  LoaderCircle,
  X,
  Database,
  MessageSquare,
  CircleCheck,
  CircleAlert,
  ImageOff,
  Trash2,
} from "lucide-react";
import * as pdfjsLib from "pdfjs-dist/legacy/build/pdf.mjs";

pdfjsLib.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/legacy/build/pdf.worker.mjs",
  import.meta.url
).toString();

const API = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/$/, "");

const ACCEPTED_FILES =
  ".txt,.pdf,.png,.jpg,.jpeg,.webp,.mp3,.wav,.mp4";

const FILE_RULES = {
  txt: { mediaType: "text", maxBytes: 1 * 1024 * 1024 },
  pdf: { mediaType: "pdf", maxBytes: 10 * 1024 * 1024 },
  png: { mediaType: "image", maxBytes: 5 * 1024 * 1024 },
  jpg: { mediaType: "image", maxBytes: 5 * 1024 * 1024 },
  jpeg: { mediaType: "image", maxBytes: 5 * 1024 * 1024 },
  webp: { mediaType: "image", maxBytes: 5 * 1024 * 1024 },
  mp3: { mediaType: "audio", maxBytes: 10 * 1024 * 1024 },
  wav: { mediaType: "audio", maxBytes: 10 * 1024 * 1024 },
  mp4: { mediaType: "video", maxBytes: 20 * 1024 * 1024 },
};

const MAX_FILES_PER_TYPE = 20;

const UPLOAD_STATUS_TEXT = {
  queued: "Waiting…",
  checking: "Checking…",
  uploading: "Uploading and indexing…",
  done: "Indexed",
  error: "Failed",
};

function getExtension(filename = "") {
  return filename.toLowerCase().split(".").pop();
}

function isImageFile(file) {
  return FILE_RULES[getExtension(file?.name)]?.mediaType === "image";
}

async function getResponseData(response) {
  const contentType = response.headers.get("content-type") || "";

  if (contentType.includes("application/json")) {
    return response.json();
  }

  const text = await response.text();
  return { detail: text || "Unexpected server response." };
}

function formatBytes(bytes) {
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(0)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function readMediaDuration(file, elementType) {
  return new Promise((resolve, reject) => {
    const media = document.createElement(elementType);
    const objectUrl = URL.createObjectURL(file);

    const cleanup = () => {
      URL.revokeObjectURL(objectUrl);
      media.removeAttribute("src");
      media.load();
    };

    media.preload = "metadata";

    media.onloadedmetadata = () => {
      const duration = media.duration;
      cleanup();

      if (!Number.isFinite(duration)) {
        reject(new Error("Could not determine media duration."));
        return;
      }

      resolve(duration);
    };

    media.onerror = () => {
      cleanup();
      reject(new Error("The media file could not be opened."));
    };

    media.src = objectUrl;
  });
}

function FileIcon({ type, size = 16 }) {
  switch (type) {
    case "image":
      return <ImageIcon size={size} />;
    case "audio":
      return <Music2 size={size} />;
    case "video":
      return <Video size={size} />;
    default:
      return <FileText size={size} />;
  }
}

// Shows a placeholder instead of a broken icon when the S3 object
// is not publicly readable (or has expired).
function SafeImage({ className, src, alt, compact = false }) {
  const [failed, setFailed] = useState(false);

  useEffect(() => setFailed(false), [src]);

  if (failed) {
    return (
      <div
        className={`${className} image-fallback${compact ? " compact" : ""}`}
        title="Preview unavailable. Check the S3 bucket's public read policy."
      >
        <ImageOff size={compact ? 15 : 22} />
        {!compact && <span>Preview unavailable</span>}
      </div>
    );
  }

  return (
    <img
      className={className}
      src={src}
      alt={alt}
      loading="lazy"
      onError={() => setFailed(true)}
    />
  );
}

function MediaPreview({ item }) {
  if (!item.url) return null;

  if (item.media_type === "image") {
    return (
      <a
        className="result-media-link"
        href={item.url}
        target="_blank"
        rel="noreferrer"
      >
        <SafeImage
          className="clean-result-image"
          src={item.url}
          alt={item.filename || "Retrieved image"}
        />
      </a>
    );
  }

  if (item.media_type === "audio") {
    return (
      <audio
        className="result-player"
        controls
        preload="metadata"
        src={item.url}
      >
        Your browser does not support audio playback.
      </audio>
    );
  }

  if (item.media_type === "video") {
    return (
      <video
        className="result-player"
        controls
        preload="metadata"
        src={item.url}
      >
        Your browser does not support video playback.
      </video>
    );
  }

  return null;
}

function ResultCard({ item, index }) {
  const score =
    typeof item.score === "number"
      ? item.score.toFixed(3)
      : null;

  return (
    <article className="clean-result">
      <div className="clean-result-heading">
        <div className="result-file-title">
          <FileIcon type={item.media_type} />
          <strong title={item.filename}>{item.filename || "Unnamed file"}</strong>
        </div>

        <span className="result-type">
          {item.media_type || "file"}
          {score !== null ? ` · ${score}` : ""}
        </span>
      </div>

      <MediaPreview item={item} />

      {item.media_type === "image" && item.text && (
        <p className="result-caption">{item.text}</p>
      )}

      {item.media_type !== "image" && item.text && (
        <p className="result-text">
          {item.text.length > 700
            ? `${item.text.slice(0, 700)}…`
            : item.text}
        </p>
      )}

      {item.url && item.media_type !== "image" && (
        <a
          className="result-open-link"
          href={item.url}
          target="_blank"
          rel="noreferrer"
        >
          Open original file
        </a>
      )}
    </article>
  );
}

export default function App() {
  const [files, setFiles] = useState([]);
  const [health, setHealth] = useState("Connecting");

  const [query, setQuery] = useState("");
  const [attachment, setAttachment] = useState(null);

  const [messages, setMessages] = useState([]);
  const [searching, setSearching] = useState(false);
  const [uploading, setUploading] = useState(false);

  const [notice, setNotice] = useState("");
  const [noticeType, setNoticeType] = useState("info");

  // Per-file upload progress (supports multi-select and drag & drop).
  const [uploads, setUploads] = useState([]);
  const [dragActive, setDragActive] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const [attachmentPreview, setAttachmentPreview] = useState(null);

  // Object URLs created for previews; revoked when no longer shown.
  const objectUrls = useRef(new Set());

  const conversationRef = useRef(null);
  const uploadInputRef = useRef(null);
  const attachmentInputRef = useRef(null);

  // A new chat invalidates any older pending search response.
  const searchRequestId = useRef(0);
  const searchAbortController = useRef(null);

  const loadLibrary = useCallback(async () => {
    try {
      const response = await fetch(`${API}/api/files`);
      const data = await getResponseData(response);

      if (!response.ok) {
        throw new Error(data.detail || "Could not load library.");
      }

      setFiles(Array.isArray(data.files) ? data.files : []);
      setHealth("Connected");
    } catch (error) {
      setHealth("Disconnected");
      throw error;
    }
  }, []);

  useEffect(() => {
    let active = true;

    async function initialize() {
      try {
        const response = await fetch(`${API}/health`);

        if (!response.ok) {
          throw new Error("Backend is unavailable.");
        }

        if (active) {
          await loadLibrary();
        }
      } catch {
        if (active) {
          setHealth("Disconnected");
        }
      }
    }

    initialize();

    return () => {
      active = false;
      searchAbortController.current?.abort();
    };
  }, [loadLibrary]);

  // Revoke every preview URL when the app unmounts.
  useEffect(() => {
    const urls = objectUrls.current;
    return () => {
      urls.forEach(url => URL.revokeObjectURL(url));
      urls.clear();
    };
  }, []);

  // Thumbnail for an attached image.
  useEffect(() => {
    if (!attachment || !isImageFile(attachment)) {
      setAttachmentPreview(null);
      return undefined;
    }

    const url = URL.createObjectURL(attachment);
    setAttachmentPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [attachment]);

  function createPreviewUrl(file) {
    if (!isImageFile(file)) return null;
    const url = URL.createObjectURL(file);
    objectUrls.current.add(url);
    return url;
  }

  function revokePreviewUrl(url) {
    if (!url) return;
    URL.revokeObjectURL(url);
    objectUrls.current.delete(url);
  }

  useEffect(() => {
    const container = conversationRef.current;
    if (!container) return;

    container.scrollTo({
      top: container.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, searching]);

  function showNotice(message, type = "info") {
    setNotice(message);
    setNoticeType(type);
  }

  // `pending` counts files of each type already uploaded in the current
  // batch, since the library is only refreshed once the batch finishes.
  async function validateFile(file, { checkCount = true, pending = {} } = {}) {
    if (!file) {
      throw new Error("Please select a file.");
    }

    const extension = getExtension(file.name);
    const rule = FILE_RULES[extension];

    if (!rule) {
      throw new Error(
        "Unsupported file. Use TXT, PDF, PNG, JPG, WEBP, MP3, WAV or MP4."
      );
    }

    if (file.size === 0) {
      throw new Error("The selected file is empty.");
    }

    if (file.size > rule.maxBytes) {
      throw new Error(
        `${file.name} exceeds the ${formatBytes(rule.maxBytes)} limit.`
      );
    }

    if (checkCount) {
      const existingCount =
        files.filter(item => item.media_type === rule.mediaType).length +
        (pending[rule.mediaType] || 0);

      if (existingCount >= MAX_FILES_PER_TYPE) {
        throw new Error(
          `Maximum of ${MAX_FILES_PER_TYPE} ${rule.mediaType} files reached.`
        );
      }
    }

    if (extension === "pdf") {
      let pdf;

      try {
        pdf = await pdfjsLib.getDocument({
          data: await file.arrayBuffer(),
        }).promise;
      } catch {
        throw new Error("The PDF file is invalid or cannot be opened.");
      }

      if (pdf.numPages > 50) {
        throw new Error("PDF files are limited to 50 pages.");
      }
    }

    if (extension === "mp3" || extension === "wav") {
      const duration = await readMediaDuration(file, "audio");

      if (duration > 60) {
        throw new Error("Audio files are limited to 60 seconds.");
      }
    }

    if (extension === "mp4") {
      const duration = await readMediaDuration(file, "video");

      if (duration > 30) {
        throw new Error("Video files are limited to 30 seconds.");
      }
    }

    return rule;
  }

  function updateUpload(id, patch) {
    setUploads(previous =>
      previous.map(item => (item.id === id ? { ...item, ...patch } : item))
    );
  }

  function clearUploads() {
    setUploads(previous => {
      previous.forEach(item => revokePreviewUrl(item.previewUrl));
      return [];
    });
  }

  // Uploads files one at a time so each gets its own status and the
  // backend's per-type quota is respected in order.
  async function uploadFiles(fileList) {
    const selected = Array.from(fileList || []);
    if (selected.length === 0 || uploading || searching) return;

    setUploading(true);
    setNotice("");

    const stamp = Date.now();
    const batch = selected.map((file, index) => ({
      id: `${stamp}-${index}`,
      file,
      name: file.name,
      size: file.size,
      mediaType: FILE_RULES[getExtension(file.name)]?.mediaType || "file",
      previewUrl: createPreviewUrl(file),
      status: "queued",
      message: "",
    }));

    setUploads(previous => [
      ...batch.map(({ file, ...rest }) => rest),
      ...previous,
    ]);

    const pending = {};
    let succeeded = 0;
    let failed = 0;
    let lastError = "";

    for (const item of batch) {
      try {
        updateUpload(item.id, { status: "checking" });
        const rule = await validateFile(item.file, { checkCount: true, pending });

        updateUpload(item.id, { status: "uploading" });

        const formData = new FormData();
        formData.append("file", item.file);

        const response = await fetch(`${API}/api/upload`, {
          method: "POST",
          body: formData,
        });

        const data = await getResponseData(response);

        if (!response.ok) {
          throw new Error(data.detail || "Upload failed.");
        }

        pending[rule.mediaType] = (pending[rule.mediaType] || 0) + 1;
        succeeded += 1;

        updateUpload(item.id, {
          status: "done",
          message: data.caption
            ? `Indexed · “${data.caption}”`
            : rule.mediaType === "text" || rule.mediaType === "pdf"
              ? `Indexed (${data.chunks_indexed} chunk${data.chunks_indexed === 1 ? "" : "s"})`
              : "Indexed",
        });
      } catch (error) {
        failed += 1;
        lastError = error.message || "Upload failed.";
        updateUpload(item.id, {
          status: "error",
          message: error.message || "Upload failed.",
        });
      }
    }

    try {
      await loadLibrary();
    } catch (error) {
      showNotice(error.message || "Could not refresh library.", "error");
    }

    setUploading(false);

    if (failed === 0) {
      showNotice(
        succeeded === 1
          ? `${batch[0].name} uploaded and indexed successfully.`
          : `${succeeded} files uploaded and indexed successfully.`,
        "success"
      );
    } else if (succeeded === 0) {
      showNotice(
        batch.length === 1
          ? `${batch[0].name}: ${lastError}`
          : `All ${failed} uploads failed. See the upload list for details.`,
        "error"
      );
    } else {
      showNotice(
        `${succeeded} uploaded, ${failed} failed. See the upload list for details.`,
        "info"
      );
    }
  }

  async function deleteLibraryFile(item) {
    if (!item?.file_id || deletingId || uploading || searching) return;

    const confirmed = window.confirm(
      `Delete "${item.filename}" from your library?\n\n` +
        "It will no longer appear in the sidebar or in search results. " +
        "This cannot be undone."
    );
    if (!confirmed) return;

    setDeletingId(item.file_id);

    try {
      const response = await fetch(
        `${API}/api/files/${encodeURIComponent(item.file_id)}`,
        { method: "DELETE" }
      );
      const data = await getResponseData(response);

      // 404 means it is already gone, so just refresh the library.
      if (!response.ok && response.status !== 404) {
        throw new Error(data.detail || "Delete failed.");
      }

      // Remove it locally right away, then sync with the server.
      setFiles(previous => previous.filter(file => file.file_id !== item.file_id));

      showNotice(
        response.ok
          ? `${item.filename} deleted. ${data.s3_message || ""}`.trim()
          : `${item.filename} was already deleted.`,
        "success"
      );

      try {
        await loadLibrary();
      } catch {
        // The local removal above is enough; a refresh error is shown elsewhere.
      }
    } catch (error) {
      showNotice(error.message || "Delete failed.", "error");
    } finally {
      setDeletingId(null);
    }
  }

  function handleDragOver(event) {
    if (!event.dataTransfer?.types?.includes("Files")) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = uploading || searching ? "none" : "copy";
    setDragActive(true);
  }

  function handleDragLeave(event) {
    if (event.currentTarget.contains(event.relatedTarget)) return;
    setDragActive(false);
  }

  function handleDrop(event) {
    event.preventDefault();
    setDragActive(false);

    if (uploading || searching) {
      showNotice("Please wait for the current task to finish.", "info");
      return;
    }

    uploadFiles(event.dataTransfer?.files);
  }

  async function handleSubmit(event) {
    event.preventDefault();

    if (searching || uploading) return;

    if (!query.trim() && !attachment) return;

    const currentQuery = query.trim();
    const currentAttachment = attachment;
    const requestId = ++searchRequestId.current;

    const controller = new AbortController();
    searchAbortController.current = controller;

    setSearching(true);
    setNotice("");
    setQuery("");
    setAttachment(null);

    const userMessage = currentAttachment
      ? `Find items similar to ${currentAttachment.name}`
      : currentQuery;

    setMessages(previous => [
      ...previous,
      {
        id: `user-${requestId}`,
        role: "user",
        text: userMessage,
        // Show the attached image in the chat for image-similarity searches.
        imageUrl: currentAttachment ? createPreviewUrl(currentAttachment) : null,
      },
    ]);

    try {
      let response;

      if (currentAttachment) {
        await validateFile(currentAttachment, { checkCount: false });

        const formData = new FormData();
        formData.append("file", currentAttachment);

        response = await fetch(`${API}/api/search/file`, {
          method: "POST",
          body: formData,
          signal: controller.signal,
        });
      } else {
        response = await fetch(`${API}/api/chat`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            message: currentQuery,
          }),
          signal: controller.signal,
        });
      }

      const data = await getResponseData(response);

      if (!response.ok) {
        throw new Error(data.detail || "Search failed.");
      }

      // Ignore responses belonging to a previous chat.
      if (requestId !== searchRequestId.current) return;

      const matches = Array.isArray(data.matches)
        ? data.matches
        : [];

      setMessages(previous => [
        ...previous,
        {
          id: `assistant-${requestId}`,
          role: "assistant",
          answer: data.answer || "",
          matches,
          attachmentSearch: Boolean(currentAttachment),
        },
      ]);

      if (matches.length === 0) {
        showNotice(
          "No sufficiently similar files were found.",
          "info"
        );
      }
    } catch (error) {
      if (error.name === "AbortError") return;

      if (requestId === searchRequestId.current) {
        setMessages(previous => [
          ...previous,
          {
            id: `error-${requestId}`,
            role: "assistant",
            error: error.message || "Search failed.",
            matches: [],
          },
        ]);

        showNotice(error.message || "Search failed.", "error");
      }
    } finally {
      if (requestId === searchRequestId.current) {
        setSearching(false);
        searchAbortController.current = null;
      }
    }
  }

  function clearChat() {
    // Invalidate pending responses before clearing state.
    searchRequestId.current += 1;
    searchAbortController.current?.abort();
    searchAbortController.current = null;

    messages.forEach(message => revokePreviewUrl(message.imageUrl));
    setMessages([]);
    setQuery("");
    setAttachment(null);
    setNotice("");
    setSearching(false);

    if (attachmentInputRef.current) {
      attachmentInputRef.current.value = "";
    }

    if (conversationRef.current) {
      conversationRef.current.scrollTop = 0;
    }
  }

  function selectAttachment(file) {
    if (!file) return;

    if (!FILE_RULES[getExtension(file.name)]) {
      showNotice(
        "Unsupported file. Use TXT, PDF, PNG, JPG, WEBP, MP3, WAV or MP4.",
        "error"
      );
    } else {
      setAttachment(file);
      setNotice("");
    }

    if (attachmentInputRef.current) {
      attachmentInputRef.current.value = "";
    }
  }

  const uploadsDone = uploads.filter(
    item => item.status === "done" || item.status === "error"
  ).length;

  const imageFiles = files.filter(
    item => item.media_type === "image" && item.url
  );

  const otherFiles = files.filter(
    item => item.media_type !== "image"
  );

  return (
    <main className="clean-app">
      {/* Persistent library */}
      <aside className="clean-sidebar">
        <div className="clean-brand">
          <div className="clean-brand-icon">
            <Sparkles size={19} />
          </div>

          <div>
            <strong>RAG Studio</strong>
            <small>Multimodal assistant</small>
          </div>
        </div>

        <button
          className="clean-new-chat"
          type="button"
          onClick={clearChat}
        >
          <MessageSquare size={15} />
          New chat
        </button>

        <div className="clean-library-heading">
          <span>YOUR LIBRARY ({files.length})</span>

          <button
            type="button"
            onClick={() => {
              loadLibrary().catch(error =>
                showNotice(error.message, "error")
              );
            }}
            title="Refresh library"
            disabled={uploading}
          >
            <RefreshCw size={14} />
          </button>
        </div>

        <div className="clean-library">
          {files.length === 0 ? (
            <div className="clean-empty-library">
              <Database size={23} />
              <p>No indexed files yet</p>
              <small>Upload a file to get started.</small>
            </div>
          ) : (
            <>
              {imageFiles.length > 0 && (
                <div className="clean-image-grid">
                  {imageFiles.map((item, index) => (
                    <div
                      className={`clean-image-tile${deletingId === item.file_id ? " deleting" : ""}`}
                      key={item.file_id || index}
                    >
                      <a
                        href={item.url}
                        target="_blank"
                        rel="noreferrer"
                        title={
                          item.caption
                            ? `${item.filename}\n${item.caption}`
                            : item.filename
                        }
                      >
                        <SafeImage
                          src={item.url}
                          alt={item.filename || "Library image"}
                          compact
                        />
                      </a>

                      <button
                        type="button"
                        className="clean-delete-button on-image"
                        onClick={() => deleteLibraryFile(item)}
                        disabled={Boolean(deletingId) || uploading || searching}
                        title={`Delete ${item.filename}`}
                        aria-label={`Delete ${item.filename}`}
                      >
                        {deletingId === item.file_id ? (
                          <LoaderCircle className="spin" size={12} />
                        ) : (
                          <Trash2 size={12} />
                        )}
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {otherFiles.map((item, index) => (
                <div
                  className={`clean-file-row${deletingId === item.file_id ? " deleting" : ""}`}
                  key={item.file_id || index}
                  title={item.filename}
                >
                  <FileIcon type={item.media_type} />
                  <span>{item.filename}</span>

                  <button
                    type="button"
                    className="clean-delete-button"
                    onClick={() => deleteLibraryFile(item)}
                    disabled={Boolean(deletingId) || uploading || searching}
                    title={`Delete ${item.filename}`}
                    aria-label={`Delete ${item.filename}`}
                  >
                    {deletingId === item.file_id ? (
                      <LoaderCircle className="spin" size={13} />
                    ) : (
                      <Trash2 size={13} />
                    )}
                  </button>
                </div>
              ))}
            </>
          )}
        </div>

        <div className="clean-connection">
          <span
            className={
              health === "Connected"
                ? "connected-dot"
                : "disconnected-dot"
            }
          />
          {health}
        </div>
      </aside>

      {/* Chat workspace */}
      <section
        className="clean-main"
        onDragEnter={handleDragOver}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        {dragActive && (
          <div className="clean-drop-overlay">
            <UploadCloud size={34} />
            <strong>Drop files to upload</strong>
            <span>Images, documents, audio and video. Up to 20 of each type.</span>
          </div>
        )}

        <header className="clean-header">
          <div>
            <span>YOUR PERSONAL KNOWLEDGE BASE</span>
            <h1>Multimodal Chat</h1>
          </div>

          <label
            className={`clean-upload-button${uploading || searching ? " disabled" : ""}`}
            title="Select one or more files, or drag them onto the chat"
          >
            {uploading ? (
              <LoaderCircle className="spin" size={17} />
            ) : (
              <UploadCloud size={17} />
            )}

            {uploading ? "Uploading…" : "Upload files"}

            <input
              ref={uploadInputRef}
              type="file"
              multiple
              accept={ACCEPTED_FILES}
              disabled={uploading || searching}
              onChange={event => {
                // Copy before clearing: FileList is live.
                const selected = Array.from(event.target.files || []);
                event.target.value = "";
                uploadFiles(selected);
              }}
            />
          </label>
        </header>

        <div
          className="clean-conversation"
          ref={conversationRef}
        >
          {messages.length === 0 ? (
            <div className="clean-welcome">
              <div className="clean-welcome-icon">
                <Sparkles size={25} />
              </div>

              <h2>Chat with your files</h2>

              <p>
                Ask questions about your documents or find similar
                images, audio and videos from your library. Drag files
                here to upload them, or attach one to find similar items.
              </p>

              <div className="clean-capabilities">
                <span><FileText size={15} /> Documents</span>
                <span><ImageIcon size={15} /> Images</span>
                <span><Music2 size={15} /> Audio</span>
                <span><Video size={15} /> Video</span>
              </div>
            </div>
          ) : (
            messages.map(message => (
              <div
                className={`clean-message ${message.role}`}
                key={message.id}
              >
                {message.role === "user" ? (
                  <div className="clean-user-bubble">
                    {message.imageUrl && (
                      <img
                        className="clean-user-image"
                        src={message.imageUrl}
                        alt="Attached query"
                      />
                    )}
                    {message.text}
                  </div>
                ) : (
                  <div className="clean-assistant-content">
                    {message.error && (
                      <div className="clean-error">
                        {message.error}
                      </div>
                    )}

                    {message.answer && (
                      <div className="clean-answer">
                        <strong>
                          <Sparkles size={15} />
                          Answer
                        </strong>
                        <p>{message.answer}</p>
                      </div>
                    )}

                    {message.matches?.length > 0 && (
                      <div className="clean-matches">
                        <h3>
                          {message.attachmentSearch
                            ? "Similar files"
                            : "Relevant files"}
                          {" "}({message.matches.length})
                        </h3>

                        <div className="clean-results-grid">
                          {message.matches.map((item, index) => (
                            <ResultCard
                              item={item}
                              index={index}
                              key={`${item.file_id || item.filename}-${item.chunk_index ?? index}`}
                            />
                          ))}
                        </div>
                      </div>
                    )}

                    {!message.error &&
                      !message.answer &&
                      !message.matches?.length && (
                        <p>No matching files were found.</p>
                      )}
                  </div>
                )}
              </div>
            ))
          )}

          {searching && (
            <div className="clean-loading">
              <LoaderCircle className="spin" size={17} />
              Searching your library…
            </div>
          )}
        </div>

        {uploads.length > 0 && (
          <div className="clean-uploads">
            <div className="clean-uploads-heading">
              <span>
                Uploads · {uploadsDone}/{uploads.length} finished
              </span>
              <button
                type="button"
                onClick={clearUploads}
                disabled={uploading}
                title="Clear upload list"
              >
                Clear
              </button>
            </div>

            <ul>
              {uploads.map(item => (
                <li className={`clean-upload-item ${item.status}`} key={item.id}>
                  {item.previewUrl ? (
                    <img src={item.previewUrl} alt="" />
                  ) : (
                    <span className="clean-upload-thumb">
                      <FileIcon type={item.mediaType} />
                    </span>
                  )}

                  <div className="clean-upload-info">
                    <strong title={item.name}>{item.name}</strong>
                    <small title={item.message}>
                      {formatBytes(item.size)} · {item.message || UPLOAD_STATUS_TEXT[item.status]}
                    </small>
                  </div>

                  {item.status === "done" ? (
                    <CircleCheck className="clean-upload-state" size={16} />
                  ) : item.status === "error" ? (
                    <CircleAlert className="clean-upload-state" size={16} />
                  ) : item.status === "queued" ? null : (
                    <LoaderCircle className="clean-upload-state spin" size={16} />
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}

        {notice && (
          <div
            className={`clean-notice ${noticeType}`}
            role={noticeType === "error" ? "alert" : "status"}
          >
            <span>{notice}</span>
            <button
              type="button"
              onClick={() => setNotice("")}
              title="Dismiss"
            >
              <X size={13} />
            </button>
          </div>
        )}

        {/* Chat composer */}
        <form
          className="clean-composer"
          onSubmit={handleSubmit}
        >
          {attachment && (
            <div className="clean-attachment">
              {attachmentPreview ? (
                <img
                  className="clean-attachment-thumb"
                  src={attachmentPreview}
                  alt=""
                />
              ) : (
                <Paperclip size={14} />
              )}
              <span>
                {attachment.name} · {formatBytes(attachment.size)}
              </span>

              <button
                type="button"
                onClick={() => setAttachment(null)}
                title="Remove attachment"
              >
                <X size={14} />
              </button>
            </div>
          )}

          <div className="clean-composer-row">
            <label
              className="clean-attach-button"
              title="Attach a file to find similar items"
            >
              <Paperclip size={19} />

              <input
                ref={attachmentInputRef}
                type="file"
                accept={ACCEPTED_FILES}
                disabled={searching || uploading}
                onChange={event =>
                  selectAttachment(event.target.files?.[0])
                }
              />
            </label>

            <input
              value={query}
              onChange={event => setQuery(event.target.value)}
              placeholder={
                attachment
                  ? "Press send to find files similar to the attachment…"
                  : "Ask anything about your uploaded files…"
              }
              // File search uses only the attachment, so typed text
              // would be silently ignored. Disable it instead.
              disabled={searching || uploading || Boolean(attachment)}
            />

            <button
              className="clean-send-button"
              type="submit"
              disabled={
                searching ||
                uploading ||
                (!query.trim() && !attachment)
              }
              title="Send"
            >
              {searching ? (
                <LoaderCircle className="spin" size={18} />
              ) : (
                <Send size={18} />
              )}
            </button>
          </div>

          <small>
            {attachment
              ? "File search finds similar indexed items."
              : "Answers are grounded in your indexed files."}
          </small>
        </form>
      </section>
    </main>
  );
}

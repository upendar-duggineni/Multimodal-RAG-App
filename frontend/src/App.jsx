import { useEffect, useState } from "react";
import { FileText, Image, Music2, Video, UploadCloud, Search, Sparkles, Database, RefreshCw, Send, LoaderCircle } from "lucide-react";
import * as pdfjsLib from "pdfjs-dist/legacy/build/pdf.mjs";

pdfjsLib.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/legacy/build/pdf.worker.mjs", import.meta.url).toString();

function readMediaDuration(file, kind) {
  return new Promise((resolve, reject) => {
    const media = document.createElement(kind);
    const objectUrl = URL.createObjectURL(file);
    media.preload = "metadata";
    media.onloadedmetadata = () => { const duration = media.duration; URL.revokeObjectURL(objectUrl); resolve(duration); };
    media.onerror = () => { URL.revokeObjectURL(objectUrl); reject(new Error("Could not read media duration.")); };
    media.src = objectUrl;
  });
}

const API = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const groups = [
  { label: "Text", accept: ".txt", icon: FileText, hint: "TXT · up to 1 MB" },
  { label: "PDF", accept: ".pdf", icon: FileText, hint: "PDF · up to 10 MB · 50 pages" },
  { label: "Images", accept: ".png,.jpg,.jpeg,.webp", icon: Image, hint: "PNG/JPG/WEBP · up to 5 MB" },
  { label: "Audio", accept: ".mp3,.wav", icon: Music2, hint: "MP3/WAV · up to 10 MB · 60 sec" },
  { label: "Video", accept: ".mp4", icon: Video, hint: "MP4 · up to 20 MB · 30 sec" }
];

function MediaPreview({ item }) {
  if (!item.url) return null;
  if (item.media_type === "image") return <img className="result-image" src={item.url} alt={item.filename} loading="lazy"/>;
  if (item.media_type === "audio") return <audio controls src={item.url}/>;
  if (item.media_type === "video") return <video controls src={item.url}/>;
  return null;
}

export default function App() {
  const [health, setHealth] = useState("Checking API…");
  const [files, setFiles] = useState([]);
  const [query, setQuery] = useState("");
  const [attachment, setAttachment] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [results, setResults] = useState([]);
  const [answer, setAnswer] = useState("");

  async function loadLibrary() {
    try {
      const response = await fetch(`${API}/api/files`);
      if (!response.ok) throw new Error("Could not load file library");
      const data = await response.json();
      setFiles(data.files || []);
      setHealth("API connected");
    } catch {
      setHealth("API not connected");
    }
  }

  useEffect(() => {
    fetch(`${API}/health`).then(r => { if (!r.ok) throw new Error(); setHealth("API connected"); loadLibrary(); }).catch(() => setHealth("API not connected"));
  }, []);

  async function uploadFile(file) {
    if (!file) return;
    const ext = file.name.toLowerCase().split(".").pop();
    const rules = {
      txt: { type: "text", max: 1 * 1024 * 1024 },
      pdf: { type: "pdf", max: 10 * 1024 * 1024 },
      png: { type: "image", max: 5 * 1024 * 1024 },
      jpg: { type: "image", max: 5 * 1024 * 1024 },
      jpeg: { type: "image", max: 5 * 1024 * 1024 },
      webp: { type: "image", max: 5 * 1024 * 1024 },
      mp3: { type: "audio", max: 10 * 1024 * 1024 },
      wav: { type: "audio", max: 10 * 1024 * 1024 },
      mp4: { type: "video", max: 20 * 1024 * 1024 }
    };
    const rule = rules[ext];
    if (!rule) { setNotice("Unsupported file type. Choose TXT, PDF, PNG, JPG, WEBP, MP3, WAV or MP4."); return; }
    if (file.size > rule.max) { setNotice(`${file.name} exceeds the ${Math.round(rule.max / 1024 / 1024)} MB limit.`); return; }
    if (files.filter(item => item.media_type === rule.type).length >= 20) { setNotice(`Maximum of 20 ${rule.type} files reached.`); return; }
    try {
      if (ext === "pdf") {
        const pdf = await pdfjsLib.getDocument({ data: await file.arrayBuffer() }).promise;
        if (pdf.numPages > 50) { setNotice(`PDF has ${pdf.numPages} pages; maximum is 50.`); return; }
      }
      if (ext === "mp3" || ext === "wav") {
        const duration = await readMediaDuration(file, "audio");
        if (duration > 60) { setNotice("Audio must be 60 seconds or shorter."); return; }
      }
      if (ext === "mp4") {
        const duration = await readMediaDuration(file, "video");
        if (duration > 30) { setNotice("Video must be 30 seconds or shorter."); return; }
      }
    } catch (error) { setNotice(error.message || "Could not validate this file in the browser."); return; }
    setBusy(true); setNotice(`Uploading ${file.name}…`); setResults([]); setAnswer("");
    try {
      const form = new FormData();
      form.append("file", file);
      const response = await fetch(`${API}/api/upload`, { method: "POST", body: form });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Upload failed");
      setNotice(`Indexed ${data.filename} · ${data.chunks_indexed} vector item(s)`);
      await loadLibrary();
    } catch (error) {
      setNotice(error.message || "Upload failed");
    } finally {
      setBusy(false);
    }
  }

  async function runSearch(event) {
    event?.preventDefault();
    if (!query.trim() || busy) return;
    setBusy(true); setNotice(""); setResults([]); setAnswer("");
    try {
      const response = await fetch(`${API}/api/chat`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: query.trim() })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Search failed");
      setAnswer(data.answer || "");
      setResults(data.matches || []);
      if (!(data.matches || []).length) setNotice("No sufficiently similar indexed content was found.");
    } catch (error) {
      setNotice(error.message || "Search failed");
    } finally {
      setBusy(false);
    }
  }

  async function searchByAttachment() {
    if (!attachment || busy) return;
    const ext = attachment.name.toLowerCase().split(".").pop();
    const maxBytes = ({ txt: 1048576, pdf: 10485760, png: 5242880, jpg: 5242880, jpeg: 5242880, webp: 5242880, mp3: 10485760, wav: 10485760, mp4: 20971520 })[ext];
    if (!maxBytes) { setNotice("Unsupported attachment type."); return; }
    if (attachment.size > maxBytes) { setNotice("Attachment exceeds its allowed file-size limit."); return; }
    try {
      if (ext === "pdf") {
        const pdf = await pdfjsLib.getDocument({ data: await attachment.arrayBuffer() }).promise;
        if (pdf.numPages > 50) { setNotice("PDF attachments are limited to 50 pages."); return; }
      }
      if (ext === "mp3" || ext === "wav") {
        if (await readMediaDuration(attachment, "audio") > 60) { setNotice("Audio attachments are limited to 60 seconds."); return; }
      }
      if (ext === "mp4") {
        if (await readMediaDuration(attachment, "video") > 30) { setNotice("Video attachments are limited to 30 seconds."); return; }
      }
    } catch (error) { setNotice(error.message || "Could not validate attachment."); return; }
    setBusy(true); setNotice("Finding similar content…"); setResults([]); setAnswer("");
    try {
      const form = new FormData(); form.append("file", attachment);
      const response = await fetch(`${API}/api/search/file`, { method: "POST", body: form });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "File similarity search failed");
      setResults(data.matches || []);
      setNotice((data.matches || []).length ? `Found ${data.matches.length} similar item(s).` : "No sufficiently similar content was found.");
    } catch (error) {
      setNotice(error.message || "File similarity search failed");
    } finally { setBusy(false); }
  }

  return (
    <main className="shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><Sparkles size={20}/></div><div><strong>RAG Studio</strong><small>Multimodal workspace</small></div></div>
        <button className="new-chat" onClick={() => { setQuery(""); setResults([]); setAnswer(""); setNotice(""); }}>＋ New search</button>
        <div className="side-heading"><span>LIBRARY · {files.length}</span><button title="Refresh library" onClick={loadLibrary}><RefreshCw size={14}/></button></div>
        <div className="library-list">
          {files.filter(item => item.media_type === "image" && item.url).length > 0 && <div className="library-images">{files.filter(item => item.media_type === "image" && item.url).map(item => <a key={item.file_id} href={item.url} target="_blank" rel="noreferrer" title={item.filename}><img src={item.url} alt={item.filename} loading="lazy"/></a>)}</div>}
          {files.filter(item => item.media_type !== "image").map(item => <div className="library-item" key={item.file_id}>
            <span className="library-type">{item.media_type === "audio" ? <Music2 size={15}/> : item.media_type === "video" ? <Video size={15}/> : <FileText size={15}/>}</span>
            <span className="library-name" title={item.filename}>{item.filename}</span>
          </div>)}
          {!files.length && <div className="library-empty"><Database size={22}/><p>Your indexed files will appear here.</p><small>Upload a file to start building your library.</small></div>}
        </div>
        <div className="sidebar-footer"><span className={health === "API connected" ? "dot online" : "dot"}></span>{health}</div>
      </aside>

      <section className="workspace">
        <header className="topbar"><div><span className="eyebrow">YOUR KNOWLEDGE, CONNECTED</span><h1>Multimodal search</h1></div><div className="status-pill"><span className={health === "API connected" ? "dot online" : "dot"}></span>{health}</div></header>
        <section className="hero">
          <div className="hero-icon"><Sparkles size={22}/></div>
          <h2>Ask across all your files.</h2>
          <p>Search text, documents, images, audio and video from one workspace.</p>
          <form className="searchbar" onSubmit={runSearch}><Search size={19}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Try “Find images of cats” or ask a question…"/><button disabled={!query.trim() || busy}>{busy ? <LoaderCircle className="spin" size={16}/> : <Send size={15}/>} Search</button></form>
          <div className="suggestions"><span>Try:</span><button onClick={() => setQuery("Summarize my uploaded documents")}>Summarize documents</button><button onClick={() => setQuery("Find pictures of cats")}>Find pictures of cats</button><button onClick={() => setQuery("Find related audio and video")}>Related media</button></div>
        </section>

        <section className="upload-section">
          <div className="section-title"><div><span className="eyebrow">BUILD YOUR LIBRARY</span><h3>Upload your content</h3></div><span className="quota">20 files per type</span></div>
          <div className="upload-grid">
            {groups.map(group => { const Icon = group.icon; return <label className="upload-card" key={group.label}><input type="file" accept={group.accept} disabled={busy} onChange={e => { uploadFile(e.target.files?.[0]); e.target.value = ""; }}/><div className="upload-icon"><Icon size={20}/></div><strong>{group.label}</strong><small>{group.hint}</small><span className="upload-action"><UploadCloud size={14}/> Choose file</span></label>; })}
          </div>
          <div className="attach-row"><label className="attach-button"><UploadCloud size={15}/> Attach a file to find similar items<input type="file" accept=".txt,.pdf,.png,.jpg,.jpeg,.webp,.mp3,.wav,.mp4" onChange={e => setAttachment(e.target.files?.[0] || null)}/></label><button className="similar-button" disabled={!attachment || busy} onClick={searchByAttachment}>Find similar</button>{attachment && <span className="attached-name">{attachment.name}</span>}</div>
          {notice && <div className="notice">{notice}</div>}
        </section>

        {(answer || results.length > 0) && <section className="results-section"><div className="section-title"><div><span className="eyebrow">RETRIEVED KNOWLEDGE</span><h3>Search results</h3></div></div>{answer && <div className="answer-card"><strong><Sparkles size={15}/> Answer</strong><p>{answer}</p></div>}<div className="results-grid">{results.map((item, index) => <article className="result-card" key={item.file_id + "-" + (item.chunk_index ?? index)}><div className="result-meta"><strong>{item.filename}</strong><span>{item.media_type} · {typeof item.score === "number" ? item.score.toFixed(3) : ""}</span></div><MediaPreview item={item}/>{item.text && <p>{item.text.slice(0,500)}{item.text.length > 500 ? "…" : ""}</p>}<a href={item.url} target="_blank" rel="noreferrer">Open original file ↗</a></article>)}</div></section>}

        <section className="recent-section"><div className="section-title"><div><span className="eyebrow">WORKSPACE</span><h3>How it works</h3></div></div><div className="activity-empty"><div className="activity-symbol"><Database size={20}/></div><div><strong>One index for all your media</strong><p>Gemini creates multimodal embeddings, MongoDB retrieves similar content, and Claude answers using retrieved context.</p></div></div></section>
        <footer>Gemini embeddings <i/> MongoDB Atlas <i/> Claude-powered answers</footer>
      </section>
    </main>
  );
}

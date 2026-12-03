import { useEffect, useState } from "react";
import { FileText, Image, Music2, Video, UploadCloud, Search, Sparkles, Database, RefreshCw } from "lucide-react";

const API = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const groups = [
  { label: "Text", accept: ".txt", icon: FileText, hint: "TXT · up to 1 MB" },
  { label: "PDF", accept: ".pdf", icon: FileText, hint: "PDF · up to 10 MB · 50 pages" },
  { label: "Images", accept: ".png,.jpg,.jpeg,.webp", icon: Image, hint: "PNG/JPG/WEBP · up to 5 MB" },
  { label: "Audio", accept: ".mp3,.wav", icon: Music2, hint: "MP3/WAV · up to 10 MB · 60 sec" },
  { label: "Video", accept: ".mp4", icon: Video, hint: "MP4 · up to 20 MB · 30 sec" }
];

export default function App() {
  const [health, setHealth] = useState("Checking API…");
  const [files, setFiles] = useState([]);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState(null);

  async function checkApi() {
    try {
      const response = await fetch(`${API}/health`);
      if (!response.ok) throw new Error("API unavailable");
      setHealth("API connected");
    } catch {
      setHealth("API not connected");
    }
  }

  useEffect(() => { checkApi(); }, []);

  function chooseFile(file) {
    if (!file) return;
    setSelected(file);
    setFiles(current => [...current, { name: file.name, size: file.size, type: file.type || "unknown", local: true }]);
  }

  return (
    <main className="shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><Sparkles size={20}/></div><div><strong>RAG Studio</strong><small>Multimodal workspace</small></div></div>
        <button className="new-chat" onClick={() => { setQuery(""); setSelected(null); }}>＋ New search</button>
        <div className="side-heading"><span>LIBRARY</span><button title="Refresh library" onClick={checkApi}><RefreshCw size={14}/></button></div>
        <div className="library-empty"><Database size={22}/><p>Your indexed files will appear here.</p><small>Connect the backend to load your library.</small></div>
        <div className="sidebar-footer"><span className={health === "API connected" ? "dot online" : "dot"}></span>{health}</div>
      </aside>

      <section className="workspace">
        <header className="topbar"><div><span className="eyebrow">YOUR KNOWLEDGE, CONNECTED</span><h1>Multimodal search</h1></div><div className="status-pill"><span className={health === "API connected" ? "dot online" : "dot"}></span>{health}</div></header>
        <section className="hero">
          <div className="hero-icon"><Sparkles size={22}/></div>
          <h2>Ask across all your files.</h2>
          <p>Search text, documents, images, audio and video from one workspace.</p>
          <div className="searchbar"><Search size={19}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Try “Find images of cats” or ask a question…" /><button disabled={!query.trim()} onClick={() => alert("Search API will be connected in the next build stage.")}>Search</button></div>
          <div className="suggestions"><span>Try:</span><button onClick={() => setQuery("Summarize my uploaded documents")}>Summarize documents</button><button onClick={() => setQuery("Find pictures of cats")}>Find pictures of cats</button><button onClick={() => setQuery("Find related audio and video")}>Related media</button></div>
        </section>

        <section className="upload-section">
          <div className="section-title"><div><span className="eyebrow">BUILD YOUR LIBRARY</span><h3>Upload your content</h3></div><span className="quota">20 files per type</span></div>
          <div className="upload-grid">
            {groups.map(group => { const Icon = group.icon; return <label className="upload-card" key={group.label}><input type="file" accept={group.accept} onChange={e => chooseFile(e.target.files?.[0])}/><div className="upload-icon"><Icon size={20}/></div><strong>{group.label}</strong><small>{group.hint}</small><span className="upload-action"><UploadCloud size={14}/> Choose file</span></label>; })}
          </div>
          {selected && <div className="selected-file">Selected: <strong>{selected.name}</strong> · {(selected.size / 1024 / 1024).toFixed(2)} MB <span>Upload processing will be enabled in the next stage.</span></div>}
        </section>

        <section className="recent-section"><div className="section-title"><div><span className="eyebrow">WORKSPACE</span><h3>Recent activity</h3></div></div><div className="activity-empty"><div className="activity-symbol"><Database size={20}/></div><div><strong>Your workspace is ready</strong><p>Once the indexing pipeline is connected, uploaded files and search results will show here.</p></div></div></section>
        <footer>Gemini embeddings <i/> MongoDB Atlas <i/> Claude-powered answers</footer>
      </section>
    </main>
  );
}

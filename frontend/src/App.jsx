import { useEffect, useRef, useState } from 'react'
import { BookOpenText, Bot, Check, ChevronDown, FileText, MessageSquareText, Paperclip, Plus, Send, Sparkles, Trash2, Upload, X } from 'lucide-react'

const API = 'http://localhost:8000/api'
const starterPrompts = ['Give me a concise overview', 'What are the key findings?', 'List important dates or figures']

function App() {
  const [documents, setDocuments] = useState([])
  const [selected, setSelected] = useState(null)
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [dragging, setDragging] = useState(false)
  const fileRef = useRef(null)
  const bottomRef = useRef(null)

  async function loadDocuments() {
    try { const r = await fetch(`${API}/documents`); if (!r.ok) throw Error(); setDocuments(await r.json()) }
    catch { setError('Cannot reach the API. Start the FastAPI server on port 8000.') }
  }
  useEffect(() => { loadDocuments() }, [])
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, busy])

  async function chooseDocument(doc) {
    setSelected(doc); setError('')
    try { const r = await fetch(`${API}/documents/${doc.id}/messages`); if (!r.ok) throw Error(); setMessages(await r.json()) }
    catch { setError('Could not load this document chat.') }
  }

  async function upload(file) {
    if (!file) return
    setUploading(true); setError('')
    const form = new FormData(); form.append('file', file)
    try {
      const r = await fetch(`${API}/documents`, { method: 'POST', body: form })
      const data = await r.json()
      if (!r.ok) throw Error(data.detail || 'Upload failed.')
      await loadDocuments(); await chooseDocument(data)
    } catch (e) { setError(e.message || 'Upload failed. Check that the API is running.') }
    finally { setUploading(false); if (fileRef.current) fileRef.current.value = '' }
  }

  async function ask(text = question) {
    const prompt = text.trim()
    if (!prompt || !selected || busy) return
    setError(''); setQuestion(''); setMessages(prev => [...prev, { role: 'user', content: prompt }]); setBusy(true)
    try {
      const r = await fetch(`${API}/documents/${selected.id}/chat`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question: prompt }) })
      const data = await r.json()
      if (!r.ok) throw Error(data.detail || 'Could not get an answer.')
      setMessages(prev => [...prev, { role: 'assistant', content: data.answer, sources: data.sources }])
    } catch (e) { setError(e.message || 'Could not get an answer.') }
    finally { setBusy(false) }
  }

  async function removeDocument(event, doc) {
    event.stopPropagation()
    try { await fetch(`${API}/documents/${doc.id}`, { method: 'DELETE' }); if (selected?.id === doc.id) { setSelected(null); setMessages([]) }; await loadDocuments() }
    catch { setError('Could not remove this document.') }
  }

  return <main className="shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><BookOpenText size={19}/></div><span>papertrail</span><span className="brand-dot">·</span></div>
      <button className="new-chat" onClick={() => { setSelected(null); setMessages([]); setError('') }}><Plus size={17}/> New conversation <span>⌘ K</span></button>
      <div className="side-label">YOUR LIBRARY <span>{documents.length}</span></div>
      <div className="doc-list">
        {documents.map(doc => <button className={`doc-row ${selected?.id === doc.id ? 'active' : ''}`} key={doc.id} onClick={() => chooseDocument(doc)}>
          <div className="pdf-icon"><FileText size={16}/></div><div className="doc-meta"><span className="doc-name">{doc.name}</span><span className="doc-sub">{doc.page_count} pages · {doc.chunk_count} passages</span></div>
          <span className="delete-doc" title="Remove PDF" onClick={e => removeDocument(e, doc)}><Trash2 size={14}/></span>
        </button>)}
        {!documents.length && <p className="empty-library">Your PDFs will appear here.</p>}
      </div>
      <div className="sidebar-bottom"><div className="avatar">A</div><div><b>Personal workspace</b><small>Local and private</small></div><ChevronDown size={15}/></div>
    </aside>

    <section className="main-panel">
      <header className="topbar"><div className="crumb"><span>Library</span><span className="slash">/</span><b>{selected?.name || 'New conversation'}</b></div><div className="top-actions"><span className="secure"><span/> Private workspace</span><button className="help-btn" aria-label="About Papertrail"><Sparkles size={16}/></button></div></header>
      <div className="content">
        {!selected ? <div className="welcome-wrap"><div className="welcome-icon"><BookOpenText size={25}/></div><div className="eyebrow">YOUR DOCUMENTS, IN CONVERSATION</div><h1>A little more clarity<br/>in every <em>page.</em></h1><p className="welcome-copy">Bring a PDF. Ask the questions you’ve been meaning to ask.<br/>Get thoughtful answers grounded in the source.</p>
          <div className={`upload-card ${dragging ? 'dragging' : ''}`} onDragOver={e => {e.preventDefault();setDragging(true)}} onDragLeave={() => setDragging(false)} onDrop={e => {e.preventDefault();setDragging(false);upload(e.dataTransfer.files[0])}} onClick={() => fileRef.current?.click()}>
            <div className="upload-circle">{uploading ? <span className="spinner"/> : <Upload size={19}/>}</div><div className="upload-main">{uploading ? 'Reading your PDF…' : 'Drop a PDF here, or <u>browse files</u>'}</div><div className="upload-hint">Text PDFs up to 25 MB · Your file stays on this device</div>
          </div><input ref={fileRef} type="file" accept="application/pdf,.pdf" hidden onChange={e => upload(e.target.files?.[0])}/>
          <div className="steps"><span><i>01</i> Add your PDF</span><b>·</b><span><i>02</i> Ask naturally</span><b>·</b><span><i>03</i> Follow the sources</span></div>
          <div className="feature-strip"><div><span className="feature-icon lavender"><Sparkles size={15}/></span><span><b>Answers with context</b><small>Grounded in your document</small></span></div><div><span className="feature-icon peach"><MessageSquareText size={15}/></span><span><b>Sources you can trust</b><small>Jump straight to the page</small></span></div><div><span className="feature-icon mint"><Bot size={15}/></span><span><b>A private workspace</b><small>Your data stays local</small></span></div></div>
        </div> : <div className="chat-layout">
          <div className="chat-heading"><div className="chat-file"><FileText size={17}/></div><div><div className="eyebrow">DOCUMENT CHAT</div><h2>{selected.name}</h2></div><span className="page-badge">{selected.page_count} pages</span></div>
          <div className="messages">
            {!messages.length && <div className="chat-empty"><div className="assistant-orb"><Sparkles size={18}/></div><h3>What would you like to know?</h3><p>I’ve read through your document. Ask about a concept, a detail, or the big picture.</p><div className="suggestions">{starterPrompts.map(s => <button onClick={() => ask(s)} key={s}>{s}<span>↗</span></button>)}</div></div>}
            {messages.map((m, i) => <div className={`message ${m.role}`} key={i}><div className="message-avatar">{m.role === 'assistant' ? <Sparkles size={14}/> : 'A'}</div><div className="message-body"><div className="message-role">{m.role === 'assistant' ? 'Papertrail' : 'You'}</div><div className="message-text">{m.content}</div>{m.role === 'assistant' && m.sources?.length > 0 && <details className="sources"><summary><BookOpenText size={14}/> {m.sources.length} source passages</summary><div className="source-list">{m.sources.map((src, j) => <div className="source-card" key={j}><b>{src.name} <span>p. {src.page}</span></b><p>{src.text}</p></div>)}</div></details>}</div></div>)}
            {busy && <div className="message assistant"><div className="message-avatar"><Sparkles size={14}/></div><div className="message-body"><div className="message-role">Papertrail</div><div className="typing"><i/><i/><i/></div></div></div>}
            <div ref={bottomRef}/>
          </div>
          <form className="composer" onSubmit={e => {e.preventDefault();ask()}}><button type="button" className="attach-btn" title="Add another PDF" onClick={() => fileRef.current?.click()}><Paperclip size={17}/></button><input value={question} onChange={e => setQuestion(e.target.value)} placeholder="Ask anything about this document…"/><button className="send-btn" disabled={!question.trim() || busy} aria-label="Send question"><Send size={16}/></button></form>
          <input ref={fileRef} type="file" accept="application/pdf,.pdf" hidden onChange={e => upload(e.target.files?.[0])}/><div className="disclaimer">Answers are AI-generated. Check the cited page for important details.</div>
        </div>}
        {error && <div className="toast"><span>{error}</span><button onClick={() => setError('')}><X size={15}/></button></div>}
      </div>
      <footer className="footer"><span>Made for the details that matter.</span><span><i/> All systems operational</span></footer>
    </section>
  </main>
}

export default App

// components/ChatArea.jsx — with role selector + compare panel trigger
import { useState, useRef, useEffect, useCallback } from 'react';
import ReactMarkdown from 'react-markdown';
import { Send, RotateCcw, BookMarked, Scale, GitCompare } from 'lucide-react';
import { streamChat, clearSession } from '../utils/api';
import ComparePanel from './ComparePanel';

const HINTS = [
  'What are the termination clauses in this contract?',
  'Summarize the key obligations of each party.',
];

const ROLES = [
  { value: 'client',  label: 'Client',  desc: 'Plain language' },
  { value: 'lawyer',  label: 'Lawyer',  desc: 'Technical analysis' },
  { value: 'analyst',  label: 'Analyst',  desc: 'Business risk' },
];

const ROLE_PREFIX = {
  lawyer:  '[Respond as a senior legal counsel using precise legal terminology.] ',
  analyst: '[Respond as a business analyst focusing on commercial risk and financial exposure.] ',
  client:  '[Respond in plain language suitable for a non-lawyer client.] ',
};

function CitationsPanel({ citations }) {
  if (!citations?.length) return null;
  return (
    <div className="citations">
      <div className="citations-label"><BookMarked size={11} /> Sources</div>
      {citations.map((c, i) => (
        <div key={i} className="citation-item">
          <div className="citation-num">{i + 1}</div>
          <div className="citation-meta">
            <div className="citation-source">{c.source}</div>
            <div className="citation-detail">Page {c.page}{c.section ? ` · ${c.section}` : ''}</div>
            {c.excerpt && <div className="citation-excerpt">"{c.excerpt}…"</div>}
          </div>
        </div>
      ))}
    </div>
  );
}

function Message({ msg }) {
  const isUser = msg.role === 'user';
  return (
    <div className={`message ${isUser ? 'user' : 'ai'}`}>
      <div className={`msg-avatar ${isUser ? 'user' : 'ai'}`}>{isUser ? 'U' : 'L'}</div>
      <div className="msg-body">
        <div className="msg-bubble">
          {isUser ? <span>{msg.content}</span> : (
            <><ReactMarkdown>{msg.content || ' '}</ReactMarkdown>{msg.streaming && <span className="streaming-cursor" />}</>
          )}
        </div>
        {!isUser && <CitationsPanel citations={msg.citations} />}
      </div>
    </div>
  );
}

export default function ChatArea({ documents, onDocsChange, activeDoc, onDocSelect, onToast }) {
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [showCompare, setShowCompare] = useState(false);
  const textareaRef = useRef(null);
  const messagesEndRef = useRef(null);

  useEffect(() => { messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages]);

  const handleInputChange = (e) => {
    setInput(e.target.value);
    const ta = textareaRef.current;
    if (ta) { ta.style.height = 'auto'; ta.style.height = Math.min(ta.scrollHeight, 120) + 'px'; }
  };

  const handleClear = async () => {
    if (sessionId) { try { await clearSession(sessionId); } catch {} }
    setMessages([]); setSessionId(null); setInput('');
  };

  const handleSend = async () => {
    if (!input.trim() || loading) return;
    const userMsg = { role: 'user', content: input.trim(), id: Date.now() };
    const aiMsgId = Date.now() + 1;

    setMessages(prev => [...prev, userMsg, { role: 'ai', content: '', citations: [], streaming: true, id: aiMsgId }]);
    setLoading(true);

    let fullContent = '';
    await streamChat({
      query: input.trim(),
      sessionId,
      sourceFilter: null, // Always search all documents, not just active one
      onToken:     (t)   => { fullContent += t; setMessages(prev => prev.map(m => m.id === aiMsgId ? { ...m, content: fullContent } : m)); },
      onCitations: (cit) => setMessages(prev => prev.map(m => m.id === aiMsgId ? { ...m, citations: cit } : m)),
      onSessionId: (sid) => setSessionId(sid),
      onDone:      ()    => { setMessages(prev => prev.map(m => m.id === aiMsgId ? { ...m, streaming: false } : m)); setLoading(false); },
      onError:     (err) => { setMessages(prev => prev.map(m => m.id === aiMsgId ? { ...m, content: `Error: ${err}`, streaming: false } : m)); setLoading(false); onToast(err, 'error'); },
    });
    setInput('');
  };

  const handleKeyDown = (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend(); } };

  return (
    <div className="chat-area">
      <div className="chat-toolbar">
        <div className="chat-toolbar-left">
        </div>
        {documents.length >= 2 && (
          <button className="toolbar-btn" onClick={() => setShowCompare(true)}>
            <GitCompare size={12} /> Compare Docs
          </button>
        )}
        {messages.length > 0 && (
          <button className="toolbar-btn" onClick={handleClear}><RotateCcw size={12} /> New Chat</button>
        )}
      </div>

      {messages.length === 0 ? (
        <div className="welcome">
          <h2>ZeeshanGPT</h2>
          <p>{documents.length === 0
            ? "Upload legal PDFs from the sidebar. I'll analyze contracts and agreements with full citations."
            : 'Ask anything about your documents. I automatically search across all uploaded documents for relevant context.'}</p>
        </div>
      ) : (
        <div className="messages-wrap">
          {messages.map(msg => <Message key={msg.id} msg={msg} />)}
          <div ref={messagesEndRef} />
        </div>
      )}

      <div className="input-area">
        <div className="input-wrap">
          <textarea ref={textareaRef} className="chat-input"
            placeholder="Ask anything about your documents..."
            value={input} onChange={handleInputChange} onKeyDown={handleKeyDown} rows={1} disabled={loading} />
          <button className="send-btn" onClick={handleSend} disabled={!input.trim() || loading}>
            {loading ? <div className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> : <Send size={15} />}
          </button>
        </div>
      </div>

      {showCompare && <ComparePanel documents={documents} onClose={() => setShowCompare(false)} />}
    </div>
  );
}

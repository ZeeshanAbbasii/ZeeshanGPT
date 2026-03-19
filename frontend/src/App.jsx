// App.jsx — Root component, wires sidebar + chat + header
import { useState, useEffect, useCallback } from 'react';
import Sidebar from './components/Sidebar';
import ChatArea from './components/ChatArea';
import { listDocuments, getHealth } from './utils/api';
import './index.css';

function Toast({ toast }) {
  if (!toast) return null;
  return <div className={`toast ${toast.type}`}>{toast.message}</div>;
}

export default function App() {
  const [documents, setDocuments] = useState([]);
  const [activeDoc, setActiveDoc] = useState(null);
  const [toast, setToast] = useState(null);
  const [online, setOnline] = useState(true);

  const showToast = useCallback((message, type = 'success') => {
    setToast({ message, type });
    setTimeout(() => setToast(null), 3500);
  }, []);

  const refreshDocs = useCallback(async () => {
    try {
      const data = await listDocuments();
      setDocuments(data.documents || []);
    } catch {
      // backend might not be up yet
    }
  }, []);

  // Health check + initial doc load
  useEffect(() => {
    const check = async () => {
      try {
        const h = await getHealth();
        setOnline(h.status === 'ok' || h.status === 'degraded');
        setDocuments(h.documents || []);
      } catch {
        setOnline(false);
      }
    };
    check();
    const id = setInterval(check, 30_000);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="app-shell">
      {/* Header */}
      <header className="header">
        <div className="header-brand">
          <div className="header-logo">⚖</div>
          <span className="header-title">ZeeshanGPT</span>
        </div>
        <div className="header-status">
          <div className={`status-dot ${online ? '' : 'offline'}`} />
          {online ? 'Backend connected' : 'Backend offline'}
        </div>
      </header>

      {/* Sidebar */}
      <Sidebar
        documents={documents}
        onDocsChange={refreshDocs}
        activeDoc={activeDoc}
        onDocSelect={setActiveDoc}
        onToast={showToast}
      />

      {/* Chat */}
      <ChatArea
        activeDoc={activeDoc}
        documents={documents}
        onToast={showToast}
      />

      <Toast toast={toast} />
    </div>
  );
}

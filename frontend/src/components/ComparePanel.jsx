// components/ComparePanel.jsx
// Cross-document comparison UI — accessible from the chat toolbar
import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { GitCompare, X, Loader, ChevronDown, ChevronUp, FileText } from 'lucide-react';

const SUGGESTED_TOPICS = [
  'termination clause',
  'liability cap',
  'payment terms',
  'governing law',
  'intellectual property',
  'confidentiality obligations',
  'dispute resolution',
  'force majeure',
];

async function runComparison(topic) {
  const res = await fetch('/api/compare', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ topic }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Comparison failed');
  }
  return res.json();
}

function ExcerptCard({ excerpt, index }) {
  const [open, setOpen] = useState(false);
  return (
    <div style={{
      background: 'var(--bg-tertiary)',
      border: '1px solid var(--border)',
      borderRadius: 'var(--radius-sm)',
      marginBottom: 6,
      overflow: 'hidden',
    }}>
      <button
        onClick={() => setOpen(o => !o)}
        style={{
          width: '100%', display: 'flex', alignItems: 'center', gap: 8,
          padding: '8px 10px', background: 'none', border: 'none',
          cursor: 'pointer', color: 'var(--text-primary)', textAlign: 'left',
        }}
      >
        <span style={{
          flexShrink: 0, width: 20, height: 20, background: 'var(--gold-dim)',
          border: '1px solid rgba(201,168,76,0.3)', borderRadius: 4,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 10, fontWeight: 700, color: 'var(--gold)',
        }}>{index}</span>
        <FileText size={12} style={{ color: 'var(--gold)', flexShrink: 0 }} />
        <span style={{ flex: 1, fontSize: 12, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {excerpt.source}
        </span>
        <span style={{ fontSize: 11, color: 'var(--text-muted)', flexShrink: 0 }}>
          p.{excerpt.page}
        </span>
        {open ? <ChevronUp size={12} style={{ color: 'var(--text-muted)' }} />
               : <ChevronDown size={12} style={{ color: 'var(--text-muted)' }} />}
      </button>
      {open && (
        <div style={{
          padding: '0 10px 10px 38px',
          fontSize: 12, color: 'var(--text-secondary)',
          lineHeight: 1.5, borderTop: '1px solid var(--border-subtle)',
          paddingTop: 8,
        }}>
          {excerpt.section && (
            <div style={{ color: 'var(--gold)', fontSize: 11, marginBottom: 4 }}>
              § {excerpt.section}
            </div>
          )}
          {excerpt.text}
        </div>
      )}
    </div>
  );
}

export default function ComparePanel({ documents, onClose }) {
  const [topic, setTopic] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const handleCompare = async (t) => {
    const q = (t || topic).trim();
    if (!q) return;
    setLoading(true);
    setError('');
    setResult(null);
    try {
      const data = await runComparison(q);
      setResult(data);
      setTopic(q);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{
      position: 'fixed', inset: 0, zIndex: 50,
      background: 'rgba(0,0,0,0.6)', backdropFilter: 'blur(4px)',
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      padding: 24,
    }}>
      <div style={{
        background: 'var(--bg-secondary)',
        border: '1px solid var(--border)',
        borderRadius: 'var(--radius-xl)',
        width: '100%', maxWidth: 780,
        maxHeight: '85vh',
        display: 'flex', flexDirection: 'column',
        boxShadow: 'var(--shadow-lg)',
        animation: 'msg-in 0.2s ease',
      }}>
        {/* Header */}
        <div style={{
          display: 'flex', alignItems: 'center', gap: 10,
          padding: '16px 20px', borderBottom: '1px solid var(--border)',
        }}>
          <GitCompare size={18} style={{ color: 'var(--gold)' }} />
          <span style={{ fontFamily: 'var(--font-serif)', fontSize: 17, fontWeight: 600 }}>
            Document Comparison
          </span>
          <span style={{
            marginLeft: 'auto', fontSize: 12, color: 'var(--text-muted)',
          }}>
            {documents.length} documents indexed
          </span>
          <button onClick={onClose} style={{
            background: 'none', border: 'none', cursor: 'pointer',
            color: 'var(--text-muted)', display: 'flex', padding: 4, borderRadius: 6,
          }}>
            <X size={16} />
          </button>
        </div>

        <div style={{ flex: 1, overflowY: 'auto', padding: 20, display: 'flex', flexDirection: 'column', gap: 16 }}>
          {/* Topic input */}
          <div>
            <label style={{ fontSize: 12, color: 'var(--text-muted)', display: 'block', marginBottom: 6 }}>
              COMPARE TOPIC ACROSS ALL DOCUMENTS
            </label>
            <div style={{ display: 'flex', gap: 8 }}>
              <input
                value={topic}
                onChange={e => setTopic(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && handleCompare()}
                placeholder="e.g. termination clause, liability cap, payment terms…"
                style={{
                  flex: 1, background: 'var(--bg-tertiary)',
                  border: '1.5px solid var(--border)', borderRadius: 'var(--radius-sm)',
                  color: 'var(--text-primary)', fontFamily: 'var(--font-sans)',
                  fontSize: 13, padding: '8px 12px', outline: 'none',
                }}
                onFocus={e => e.target.style.borderColor = 'var(--gold)'}
                onBlur={e => e.target.style.borderColor = 'var(--border)'}
              />
              <button
                onClick={() => handleCompare()}
                disabled={!topic.trim() || loading || documents.length < 2}
                style={{
                  background: 'linear-gradient(135deg, var(--gold), var(--gold-light))',
                  border: 'none', borderRadius: 'var(--radius-sm)',
                  color: 'var(--bg-primary)', fontFamily: 'var(--font-sans)',
                  fontSize: 13, fontWeight: 600, padding: '8px 18px',
                  cursor: 'pointer', opacity: (!topic.trim() || loading || documents.length < 2) ? 0.4 : 1,
                  display: 'flex', alignItems: 'center', gap: 6,
                }}
              >
                {loading ? <><div className="spinner" style={{ width: 13, height: 13, borderWidth: 2, borderTopColor: 'var(--bg-primary)' }} /> Comparing…</> : 'Compare'}
              </button>
            </div>
            {documents.length < 2 && (
              <p style={{ fontSize: 12, color: 'var(--accent-amber)', marginTop: 6 }}>
                ⚠ Upload at least 2 documents to compare.
              </p>
            )}
          </div>

          {/* Suggestions */}
          {!result && !loading && (
            <div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 8, textTransform: 'uppercase', letterSpacing: '0.7px' }}>
                Common legal topics
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {SUGGESTED_TOPICS.map(s => (
                  <button
                    key={s}
                    onClick={() => { setTopic(s); handleCompare(s); }}
                    disabled={documents.length < 2}
                    style={{
                      background: 'var(--bg-tertiary)', border: '1px solid var(--border)',
                      borderRadius: 20, color: 'var(--text-secondary)',
                      fontSize: 12, padding: '4px 12px', cursor: 'pointer',
                      fontFamily: 'var(--font-sans)',
                      transition: 'all 0.15s',
                    }}
                    onMouseEnter={e => { e.target.style.borderColor = 'var(--gold)'; e.target.style.color = 'var(--gold)'; }}
                    onMouseLeave={e => { e.target.style.borderColor = 'var(--border)'; e.target.style.color = 'var(--text-secondary)'; }}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Error */}
          {error && (
            <div style={{
              padding: '10px 14px', background: '#3a1a1a',
              border: '1px solid var(--accent-red)', borderRadius: 'var(--radius-sm)',
              color: 'var(--accent-red)', fontSize: 13,
            }}>
              {error}
            </div>
          )}

          {/* Results */}
          {result && (
            <>
              <div style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: 16 }}>
                <div style={{ fontSize: 11, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.7px', marginBottom: 8 }}>
                  Source Excerpts ({result.document_count} documents)
                </div>
                {result.excerpts.map((ex, i) => (
                  <ExcerptCard key={i} excerpt={ex} index={i + 1} />
                ))}
              </div>

              <div>
                <div style={{
                  fontSize: 11, color: 'var(--gold)', textTransform: 'uppercase',
                  letterSpacing: '0.7px', marginBottom: 10, display: 'flex', alignItems: 'center', gap: 5,
                }}>
                  <GitCompare size={11} /> Comparative Analysis — "{result.topic}"
                </div>
                <div style={{
                  background: 'var(--bg-tertiary)', border: '1px solid var(--border)',
                  borderRadius: 'var(--radius-md)', padding: '14px 16px',
                  fontSize: 13, lineHeight: 1.7, color: 'var(--text-primary)',
                }}>
                  <ReactMarkdown>{result.analysis}</ReactMarkdown>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

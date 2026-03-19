// utils/api.js — All backend API calls in one place

const BASE = '';  // proxied to http://localhost:8000 via package.json

// ── Documents ──────────────────────────────────────────────────────────────

export async function uploadDocuments(files) {
  const form = new FormData();
  files.forEach(f => form.append('files', f));
  const res = await fetch(`${BASE}/api/upload`, { method: 'POST', body: form });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Upload failed');
  }
  return res.json();
}

export async function listDocuments() {
  const res = await fetch(`${BASE}/api/documents`);
  if (!res.ok) throw new Error('Failed to list documents');
  return res.json();
}

export async function deleteDocument(filename) {
  const res = await fetch(`${BASE}/api/documents/${encodeURIComponent(filename)}`, {
    method: 'DELETE',
  });
  if (!res.ok) throw new Error('Delete failed');
  return res.json();
}

export async function getHealth() {
  const res = await fetch(`${BASE}/health`);
  if (!res.ok) throw new Error('Health check failed');
  return res.json();
}

// ── Chat (one-shot) ────────────────────────────────────────────────────────

export async function sendChat({ query, sessionId, sourceFilter, topN = 5 }) {
  const res = await fetch(`${BASE}/api/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query,
      session_id: sessionId || null,
      source_filter: sourceFilter || null,
      use_hybrid: true,
      top_n: topN,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Chat request failed');
  }
  return res.json();
}

// ── Chat (streaming) ────────────────────────────────────────────────────────

/**
 * Stream a chat response.
 * @param {object} params
 * @param {function} params.onToken   - called with each text token string
 * @param {function} params.onCitations - called once with citations array
 * @param {function} params.onSessionId - called once with session_id
 * @param {function} params.onDone   - called when stream ends
 * @param {function} params.onError  - called on error
 */
export async function streamChat({
  query,
  sessionId,
  sourceFilter,
  topN = 5,
  role,
  onToken,
  onCitations,
  onSessionId,
  onDone,
  onError,
}) {
  try {
    const res = await fetch(`${BASE}/api/chat/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query,
        session_id: sessionId || null,
        source_filter: sourceFilter || null,
        use_hybrid: true,
        top_n: topN,
        role,
      }),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Stream failed');
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop(); // keep incomplete line

      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed || !trimmed.startsWith('data: ')) continue;

        const raw = trimmed.slice(6);
        if (raw === '[DONE]') { onDone?.(); continue; }

        try {
          const payload = JSON.parse(raw);
          if (payload.type === 'token')     onToken?.(payload.content);
          if (payload.type === 'citations') onCitations?.(payload.citations);
          if (payload.type === 'session')   onSessionId?.(payload.session_id);
        } catch {
          // skip malformed line
        }
      }
    }
  } catch (err) {
    onError?.(err.message || 'Stream error');
  }
}

// ── Session ────────────────────────────────────────────────────────────────

export async function clearSession(sessionId) {
  const res = await fetch(`${BASE}/api/chat/sessions/${sessionId}`, {
    method: 'DELETE',
  });
  if (!res.ok) throw new Error('Failed to clear session');
  return res.json();
}

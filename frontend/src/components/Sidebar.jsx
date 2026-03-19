import { useState, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { FileText, Upload, Trash2, BookOpen, RefreshCw } from 'lucide-react';
import { uploadDocuments, deleteDocument } from '../utils/api';

export default function Sidebar({ documents, onDocsChange, activeDoc, onDocSelect, onToast }) {
  const [uploading, setUploading] = useState([]);

  const onDrop = useCallback(async (acceptedFiles) => {
    if (!acceptedFiles.length) return;

    const pdfFiles = acceptedFiles.filter(f => f.type === 'application/pdf');
    if (pdfFiles.length !== acceptedFiles.length) {
      onToast('Only PDF files are supported.', 'error');
    }
    if (!pdfFiles.length) return;

    setUploading(pdfFiles.map(f => f.name));

    try {
      const results = await uploadDocuments(pdfFiles);
      results.forEach(r => {
        onToast(`"${r.filename}" indexed — ${r.chunks_indexed} sections`, 'success');
      });
      onDocsChange();
    } catch (err) {
      onToast(err.message, 'error');
    } finally {
      setUploading([]);
    }
  }, [onDocsChange, onToast]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'application/pdf': ['.pdf'] },
    multiple: true,
  });

  const handleDelete = async (e, filename) => {
    e.stopPropagation();
    try {
      await deleteDocument(filename);
      onToast(`"${filename}" removed`, 'success');
      if (activeDoc === filename) onDocSelect(null);
      onDocsChange();
    } catch (err) {
      onToast(err.message, 'error');
    }
  };

  return (
    <aside className="sidebar">
      {/* Upload */}
      <div className="sidebar-section">
        <div
          {...getRootProps()}
          className={`upload-zone ${isDragActive ? 'drag-active' : ''}`}
        >
          <input {...getInputProps()} />
          <div className="upload-zone-icon">
            <Upload size={22} />
          </div>
          {isDragActive
            ? <p><strong>Drop PDFs here</strong></p>
            : <p><strong>Click or drag</strong> to upload PDFs</p>
          }
        </div>
      </div>

      {/* Upload progress */}
      {uploading.length > 0 && (
        <div className="upload-progress">
          {uploading.map(name => (
            <div key={name} className="progress-item">
              <RefreshCw size={12} style={{ animation: 'spin 0.6s linear infinite' }} />
              <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {name}
              </span>
            </div>
          ))}
          <div className="progress-bar-wrap"><div className="progress-bar" /></div>
        </div>
      )}

      {/* Document list */}
      <div className="sidebar-section" style={{ paddingBottom: 8 }}>
        <div className="sidebar-label" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span>Documents</span>
          {activeDoc && (
            <button
              className="toolbar-btn"
              style={{ padding: '2px 8px', fontSize: 10 }}
              onClick={() => onDocSelect(null)}
            >
              All
            </button>
          )}
        </div>
      </div>

      <div className="doc-list">
        {documents.length === 0 && !uploading.length ? (
          <div className="doc-empty">
            <BookOpen size={28} style={{ color: 'var(--text-muted)', marginBottom: 8 }} />
            <p>No documents indexed yet.<br />Upload PDFs to get started.</p>
          </div>
        ) : (
          documents.map(name => (
            <div
              key={name}
              className={`doc-item ${activeDoc === name ? 'active' : ''}`}
              onClick={() => onDocSelect(activeDoc === name ? null : name)}
              title={name}
            >
              <FileText size={14} className="doc-icon" />
              <span className="doc-name">{name}</span>
              <button
                className="doc-delete"
                onClick={(e) => handleDelete(e, name)}
                title="Remove document"
              >
                <Trash2 size={12} />
              </button>
            </div>
          ))
        )}
      </div>
    </aside>
  );
}

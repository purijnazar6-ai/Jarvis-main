import React, { useEffect, useState } from 'react';
import { Database, Search, Trash2, Plus } from 'lucide-react';
import { apiJson } from '../api';
import { KnowledgeChunk } from '../types';

interface KnowledgePanelProps {
  token: string;
}

export const KnowledgePanel: React.FC<KnowledgePanelProps> = ({ token }) => {
  const [title, setTitle] = useState('');
  const [text, setText] = useState('');
  const [query, setQuery] = useState('');
  const [titles, setTitles] = useState<string[]>([]);
  const [chunks, setChunks] = useState<KnowledgeChunk[]>([]);
  const [matches, setMatches] = useState<KnowledgeChunk[] | null>(null);
  const [status, setStatus] = useState('');

  const refresh = async () => {
    try {
      const d = await apiJson<{ titles?: string[]; chunks?: KnowledgeChunk[] }>('/api/knowledge', token);
      setTitles(d.titles || []);
      setChunks(d.chunks || []);
    } catch {
      // ignore transient error
    }
  };

  useEffect(() => {
    refresh();
  }, [token]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatus('');
    const d = await apiJson<{ chunksAdded: number; titles?: string[]; chunks?: KnowledgeChunk[] }>(
      '/api/knowledge',
      token,
      { method: 'POST', body: { title, text } },
    );
    setTitles(d.titles || []);
    setChunks(d.chunks || []);
    setTitle('');
    setText('');
    setStatus(`Saved in ${d.chunksAdded} chunk(s).`);
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    const d = await apiJson<{ matches?: KnowledgeChunk[] }>('/api/knowledge/search', token, {
      method: 'POST',
      body: { query },
    });
    setMatches(d.matches || []);
  };

  const handleClear = async () => {
    await apiJson('/api/knowledge', token, { method: 'DELETE' });
    setTitles([]);
    setChunks([]);
    setMatches(null);
    setStatus('Local knowledge cleared.');
  };

  return (
    <div className="subview-scroll">
      <div className="panel-grid-2">
        <div className="card">
          <div className="card-header-row">
            <h3 className="card-title">
              <Database size={17} /> Local Knowledge Store (RAG)
            </h3>
            <span className="inline-meta">
              {titles.length} docs · {chunks.length} chunks
            </span>
          </div>
          <div className="muted-copy">
            Private per-account reference store indexed locally with IDF-weighted search. Shared with Gemini AI only when permitted in Settings.
          </div>

          <form onSubmit={handleAdd} className="stack-sm">
            <input
              className="input"
              placeholder="Document title (e.g. Incident Response Runbook)"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
            />
            <textarea
              className="textarea"
              rows={5}
              placeholder="Paste reference notes, firewall baselines, or runbook steps (up to 12,000 characters)..."
              value={text}
              onChange={(e) => setText(e.target.value)}
              required
            />
            <div className="row-between">
              <button type="submit" className="btn btn-accent">
                <Plus size={15} /> Add Document
              </button>
              {status && <span className="accent-copy">{status}</span>}
            </div>
          </form>
        </div>

        <div className="card">
          <h3 className="card-title">
            <Search size={17} /> Search Local Knowledge
          </h3>
          <form onSubmit={handleSearch} className="row-gap">
            <input
              className="input"
              placeholder="Search local runbooks, policies, CVEs..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <button type="submit" className="btn btn-accent">
              Search
            </button>
          </form>
          {matches !== null && (
            <div className="hairline-list">
              {matches.length === 0 ? (
                <div className="muted-copy">No matching local knowledge found.</div>
              ) : (
                matches.map((m, i) => (
                  <div key={i} className="hairline-item">
                    <div className="mono-label">[{m.title}]</div>
                    <div className="body-copy">{m.text}</div>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      </div>

      <div className="card">
        <div className="card-header-row">
          <h3 className="card-title">
            Stored Documents · {titles.length} titles · {chunks.length} chunks
          </h3>
          {chunks.length > 0 && (
            <button type="button" className="btn btn-danger btn-sm" onClick={handleClear}>
              <Trash2 size={14} /> Clear All
            </button>
          )}
        </div>
        {chunks.length === 0 ? (
          <div className="muted-copy">Your local knowledge base is empty.</div>
        ) : (
          <div className="hairline-list">
            {chunks.map((c, idx) => (
              <div key={idx} className="hairline-item">
                <div className="mono-label">[{c.title}]</div>
                <div className="body-copy">{c.text}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

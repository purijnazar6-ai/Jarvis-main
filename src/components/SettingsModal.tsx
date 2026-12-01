import React, { useState } from 'react';
import { X, Volume2, Trash2, CheckCircle2, FileText, ShieldCheck } from 'lucide-react';
import { apiJson } from '../api';
import { toBcp47Locale, uiText } from '../i18n';
import { THEMES } from '../themes';
import {
  LANGUAGE_OPTIONS,
  PERSONALITIES,
  UserInfo,
  UserPreferences,
  WORK_MODES,
} from '../types';

interface SettingsModalProps {
  token: string;
  user: UserInfo;
  preferences: UserPreferences;
  aiConfigured: boolean;
  geminiConfigured: boolean;
  termsAcceptedAt: string | null;
  onOpenTerms: () => void;
  onClose: () => void;
  onSavePreferences: (prefs: UserPreferences) => void;
  onAccountDeleted: () => void;
}

export const SettingsModal: React.FC<SettingsModalProps> = ({
  token,
  user,
  preferences,
  aiConfigured,
  geminiConfigured,
  termsAcceptedAt,
  onOpenTerms,
  onClose,
  onSavePreferences,
  onAccountDeleted,
}) => {
  const [tab, setTab] = useState<'general' | 'voice' | 'privacy' | 'feedback' | 'license'>('general');
  const [draft, setDraft] = useState<UserPreferences>({ ...preferences });
  const [saving, setSaving] = useState(false);
  const [feedbackCat, setFeedbackCat] = useState('General');
  const [feedbackMsg, setFeedbackMsg] = useState('');
  const [feedbackStatus, setFeedbackStatus] = useState('');
  const [confirmDelete, setConfirmDelete] = useState('');
  const [deleteError, setDeleteError] = useState('');

  const handleSave = async () => {
    setSaving(true);
    try {
      const updated = await apiJson<UserPreferences>('/api/preferences', token, {
        method: 'PUT',
        body: draft,
      });
      onSavePreferences(updated);
      onClose();
    } finally {
      setSaving(false);
    }
  };

  const previewSpeech = () => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(
      'At your service. B.U.T.L.E.R. speech output is configured.',
    );
    utter.lang = toBcp47Locale(draft.language);
    utter.rate = Math.min(2, Math.max(0.5, draft.speech_rate / 175));
    utter.volume = draft.speech_volume;
    window.speechSynthesis.speak(utter);
  };

  const submitFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedbackStatus('');
    await apiJson('/api/feedback', token, {
      method: 'POST',
      body: { category: feedbackCat, message: feedbackMsg },
    });
    setFeedbackMsg('');
    setFeedbackStatus('Feedback saved locally. It is never sent automatically.');
  };

  const deleteAccount = async () => {
    setDeleteError('');
    if (confirmDelete.trim().toLowerCase() !== user.name.toLowerCase()) {
      setDeleteError(`Type "${user.name}" to confirm deletion.`);
      return;
    }
    try {
      await apiJson('/api/auth/account', token, { method: 'DELETE' });
      onAccountDeleted();
    } catch (err) {
      setDeleteError((err as Error).message || 'Could not delete account.');
    }
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal-panel">
        <div className="modal-header">
          <h2 style={{ margin: 0, fontSize: '1.1rem' }}>B.U.T.L.E.R. Settings</h2>
          <button type="button" className="btn btn-sm" onClick={onClose} aria-label="Close">
            <X size={16} />
          </button>
        </div>

        <div className="workspace-tabs">
          {(['general', 'voice', 'privacy', 'feedback', 'license'] as const).map((tKey) => (
            <button
              key={tKey}
              type="button"
              className={`tab-btn ${tab === tKey ? 'active' : ''}`}
              onClick={() => setTab(tKey)}
            >
              {tKey === 'general'
                ? 'General & Theme'
                : tKey === 'voice'
                  ? 'Voice'
                  : tKey === 'privacy'
                    ? 'Privacy & Permissions'
                    : tKey === 'feedback'
                      ? 'Feedback'
                      : 'License'}
            </button>
          ))}
        </div>

        <div className="modal-body">
          {tab === 'general' && (
            <>
              <div className="form-grid">
                <div className="form-field">
                  <label className="field-label">Display name</label>
                  <input
                    className="input"
                    value={draft.profile_name}
                    onChange={(e) => setDraft({ ...draft, profile_name: e.target.value })}
                  />
                </div>
                <div className="form-field">
                  <label className="field-label">Nickname</label>
                  <input
                    className="input"
                    value={draft.profile_nickname}
                    onChange={(e) => setDraft({ ...draft, profile_nickname: e.target.value })}
                    placeholder="@handle"
                  />
                </div>
                <div className="form-field full">
                  <label className="field-label">About</label>
                  <input
                    className="input"
                    value={draft.profile_about}
                    onChange={(e) => setDraft({ ...draft, profile_about: e.target.value })}
                    placeholder="Short local bio"
                  />
                </div>
                <div className="form-field">
                  <label className="field-label">Language</label>
                  <select
                    className="select"
                    value={draft.language}
                    onChange={(e) => setDraft({ ...draft, language: e.target.value })}
                  >
                    {LANGUAGE_OPTIONS.map((l) => (
                      <option key={l.code} value={l.code}>
                        {l.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-field">
                  <label className="field-label">Assistant personality</label>
                  <select
                    className="select"
                    value={draft.personality}
                    onChange={(e) => setDraft({ ...draft, personality: e.target.value })}
                  >
                    {PERSONALITIES.map((p) => (
                      <option key={p} value={p}>
                        {p}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-field">
                  <label className="field-label">Work profile</label>
                  <select
                    className="select"
                    value={draft.work_mode}
                    onChange={(e) => setDraft({ ...draft, work_mode: e.target.value })}
                  >
                    {WORK_MODES.map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-field">
                  <label className="field-label">Text size</label>
                  <select
                    className="select"
                    value={draft.text_size}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        text_size: e.target.value as UserPreferences['text_size'],
                      })
                    }
                  >
                    <option value="compact">Compact</option>
                    <option value="comfortable">Comfortable</option>
                    <option value="large">Large</option>
                  </select>
                </div>
              </div>

              <div>
                <div className="field-label" style={{ marginBottom: 8 }}>
                  Theme palette (10 built-in B.U.T.L.E.R. themes)
                </div>
                <div className="theme-grid">
                  {Object.entries(THEMES).map(([name, pal]) => (
                    <button
                      key={name}
                      type="button"
                      className={`theme-swatch ${draft.theme === name ? 'active' : ''}`}
                      onClick={() => setDraft({ ...draft, theme: name, accent_color: '' })}
                    >
                      <span>{name}</span>
                      <div className="swatch-bars">
                        <span style={{ flex: 1, background: pal.background }} />
                        <span style={{ flex: 1, background: pal.panel }} />
                        <span style={{ flex: 1, background: pal.accent }} />
                      </div>
                    </button>
                  ))}
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <label className="field-label">Custom accent override:</label>
                <input
                  type="color"
                  value={draft.accent_color || THEMES[draft.theme]?.accent || '#7bd3bd'}
                  onChange={(e) => setDraft({ ...draft, accent_color: e.target.value })}
                />
                {draft.accent_color && (
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => setDraft({ ...draft, accent_color: '' })}
                  >
                    Reset accent
                  </button>
                )}
              </div>
            </>
          )}

          {tab === 'voice' && (
            <div className="card">
              <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <input
                  type="checkbox"
                  checked={draft.speech_enabled}
                  onChange={(e) => setDraft({ ...draft, speech_enabled: e.target.checked })}
                />
                Enable browser speech synthesis output for replies
              </label>

              <div className="form-field">
                <label className="field-label">Speech rate ({draft.speech_rate} wpm)</label>
                <input
                  type="range"
                  min={80}
                  max={300}
                  value={draft.speech_rate}
                  onChange={(e) => setDraft({ ...draft, speech_rate: Number(e.target.value) })}
                />
              </div>

              <div className="form-field">
                <label className="field-label">
                  Volume ({Math.round(draft.speech_volume * 100)}%)
                </label>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  value={draft.speech_volume}
                  onChange={(e) => setDraft({ ...draft, speech_volume: Number(e.target.value) })}
                />
              </div>

              <div>
                <button type="button" className="btn btn-sm" onClick={previewSpeech}>
                  <Volume2 size={14} /> Preview Speech
                </button>
              </div>
            </div>
          )}

          {tab === 'privacy' && (
            <>
              <div className="card">
                <div style={{ fontSize: '0.88rem', color: 'var(--muted)' }}>
                  AI engine status:{' '}
                  <strong style={{ color: 'var(--text)' }}>
                    {geminiConfigured
                      ? 'Gemini AI active on server'
                      : aiConfigured
                        ? 'Server AI active'
                        : 'No server AI key configured (local deterministic tools still work)'}
                  </strong>
                </div>

                <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <input
                    type="checkbox"
                    checked={draft.system_monitor}
                    onChange={(e) => setDraft({ ...draft, system_monitor: e.target.checked })}
                  />
                  Enable live local system monitor (CPU, memory, disk, network)
                </label>

                <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <input
                    type="checkbox"
                    checked={draft.include_memory_online}
                    onChange={(e) =>
                      setDraft({ ...draft, include_memory_online: e.target.checked })
                    }
                  />
                  Include my saved memories in online AI chats
                </label>

                <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <input
                    type="checkbox"
                    checked={draft.include_knowledge_online}
                    onChange={(e) =>
                      setDraft({ ...draft, include_knowledge_online: e.target.checked })
                    }
                  />
                  Allow relevant local knowledge excerpts in online AI chats
                </label>
              </div>

              <div className="card">
                <div className="row-between">
                  <h3 className="card-title">
                    <ShieldCheck size={16} /> {uiText(draft.language, 'termsModalTitle')}
                  </h3>
                  <span className={`sev-label ${termsAcceptedAt ? 'sev-ok' : 'sev-medium'}`}>
                    {termsAcceptedAt ? uiText(draft.language, 'termsAppliedTag') : 'PENDING'}
                  </span>
                </div>
                <div className="muted-copy">
                  {termsAcceptedAt
                    ? `Terms of Use & Privacy Policy applied on ${termsAcceptedAt.slice(0, 10)}.`
                    : uiText(draft.language, 'termsNoticeSummary')}
                </div>
                <div>
                  <button type="button" className="btn btn-sm" onClick={onOpenTerms}>
                    <FileText size={13} /> {uiText(draft.language, 'termsReviewBtn')}
                  </button>
                </div>
              </div>

              {!user.isLocalMode && (
                <div className="card">
                  <h3 className="card-title" style={{ color: '#ff8fa3' }}>
                    <Trash2 size={16} /> Delete Account
                  </h3>
                  <div style={{ fontSize: '0.85rem', color: 'var(--muted)' }}>
                    Deleting your account removes your credentials, notes, saved memories, and local knowledge.
                  </div>
                  {deleteError && <div className="error-banner">{deleteError}</div>}
                  <div style={{ display: 'flex', gap: 8 }}>
                    <input
                      className="input"
                      placeholder={`Type "${user.name}" to confirm`}
                      value={confirmDelete}
                      onChange={(e) => setConfirmDelete(e.target.value)}
                    />
                    <button type="button" className="btn btn-danger" onClick={deleteAccount}>
                      Delete Account
                    </button>
                  </div>
                </div>
              )}
            </>
          )}

          {tab === 'feedback' && (
            <form onSubmit={submitFeedback} className="card">
              <div className="form-field">
                <label className="field-label">Category</label>
                <select
                  className="select"
                  value={feedbackCat}
                  onChange={(e) => setFeedbackCat(e.target.value)}
                >
                  <option value="General">General</option>
                  <option value="Bug report">Bug report</option>
                  <option value="Cybersecurity & Privacy">Cybersecurity & Privacy</option>
                  <option value="Feature request">Feature request</option>
                </select>
              </div>
              <div className="form-field">
                <label className="field-label">Notes (saved locally only)</label>
                <textarea
                  className="textarea"
                  rows={4}
                  value={feedbackMsg}
                  onChange={(e) => setFeedbackMsg(e.target.value)}
                  placeholder="Write local feedback..."
                  required
                />
              </div>
              {feedbackStatus && (
                <div style={{ color: 'var(--accent)', fontSize: '0.85rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                  <CheckCircle2 size={14} /> {feedbackStatus}
                </div>
              )}
              <div>
                <button type="submit" className="btn btn-accent btn-sm">
                  Save Feedback Locally
                </button>
              </div>
            </form>
          )}

          {tab === 'license' && (
            <div className="card">
              <div className="row-between">
                <h3 className="card-title">B.U.T.L.E.R. Vanilla Edition 1.0.0</h3>
                <span className="mono-label">SPDX: MIT</span>
              </div>
              <p className="muted-copy" style={{ margin: 0 }}>
                Copyright (c) 2026 B.U.T.L.E.R. contributors. Open-source local-first defensive cybersecurity workbench distributed under the MIT License.
              </p>
              <div className="mono-box">
                Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, subject to the MIT copyright and permission notice.
              </div>
              <div className="stack-xs">
                <div className="mono-label">THIRD-PARTY OPEN SOURCE NOTICE</div>
                <div className="muted-copy">
                  React &amp; React DOM (MIT) · Express (MIT) · Vite (MIT) · Lucide Icons (ISC) · @google/genai SDK (Apache-2.0) · TypeScript (Apache-2.0). See NOTICE.md for full attribution.
                </div>
              </div>
              <div className="stack-xs">
                <div className="mono-label">ISO/IEC 27001 &amp; 27003 DISCLAIMER</div>
                <div className="muted-copy">
                  ISO/IEC 27001:2022 controls and ISO/IEC 27003:2017 guidance included in the workspace are original educational &amp; operational readiness summaries and do not constitute formal certification or reproduce ISO/IEC standard texts.
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="modal-footer">
          <button type="button" className="btn" onClick={onClose}>
            Cancel
          </button>
          <button type="button" className="btn btn-accent" onClick={handleSave} disabled={saving}>
            {saving ? 'Saving...' : 'Apply & Save'}
          </button>
        </div>
      </div>
    </div>
  );
};

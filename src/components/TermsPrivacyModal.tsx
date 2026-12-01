import React, { useState } from 'react';
import { CheckCircle2, FileText, ShieldCheck, X } from 'lucide-react';
import { uiText } from '../i18n';

interface TermsPrivacyModalProps {
  language: string;
  acceptedAt: string | null;
  onAccept: () => void;
  onClose: () => void;
}

export const TermsPrivacyModal: React.FC<TermsPrivacyModalProps> = ({
  language,
  acceptedAt,
  onAccept,
  onClose,
}) => {
  const [tab, setTab] = useState<'terms' | 'privacy'>('terms');

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="legal-modal-title">
      <div className="modal-panel">
        <div className="modal-header">
          <h2 id="legal-modal-title" style={{ margin: 0, fontSize: '1.08rem', display: 'flex', alignItems: 'center', gap: 8 }}>
            <ShieldCheck size={18} /> {uiText(language, 'termsModalTitle')}
          </h2>
          <button
            type="button"
            className="btn btn-sm"
            onClick={onClose}
            aria-label={uiText(language, 'close')}
          >
            <X size={16} />
          </button>
        </div>

        <div className="workspace-tabs">
          <button
            type="button"
            className={`tab-btn ${tab === 'terms' ? 'active' : ''}`}
            onClick={() => setTab('terms')}
          >
            <FileText size={13} style={{ verticalAlign: 'middle', marginRight: 5 }} />
            {uiText(language, 'termsTabLabel')}
          </button>
          <button
            type="button"
            className={`tab-btn ${tab === 'privacy' ? 'active' : ''}`}
            onClick={() => setTab('privacy')}
          >
            <ShieldCheck size={13} style={{ verticalAlign: 'middle', marginRight: 5 }} />
            {uiText(language, 'privacyTabLabel')}
          </button>
        </div>

        <div className="modal-body">
          {acceptedAt && (
            <div className="success-banner" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <CheckCircle2 size={15} />
              <span>
                {uiText(language, 'termsAppliedTag')} · Effective since {acceptedAt.slice(0, 10)}
              </span>
            </div>
          )}

          {tab === 'terms' ? (
            <div className="stack-sm">
              <div className="hairline-list">
                <div className="hairline-item">
                  <strong>1. Authorized Defensive &amp; Educational Use Only</strong>
                  <div className="muted-copy">
                    B.U.T.L.E.R. cybersecurity checks, Suricata EVE parsers, Docker auditors, ISO/IEC 27001 &amp; 27003 controls, and hands-on labs are designed strictly for defensive hardening, compliance readiness, and authorized lab environments. You agree not to apply any workflow against systems without explicit permission.
                  </div>
                </div>
                <div className="hairline-item">
                  <strong>2. Read-Only Local Inspection</strong>
                  <div className="muted-copy">
                    Static code, secret, Dockerfile/Compose, and Suricata scanners inspect pasted or uploaded text statically without executing untrusted payloads. You remain responsible for validating remediations before applying changes to production hosts.
                  </div>
                </div>
                <div className="hairline-item">
                  <strong>3. Open-Source License &amp; Standards Notice</strong>
                  <div className="muted-copy">
                    Software is provided under the MIT License without warranty. ISO/IEC 27001:2022 and ISO/IEC 27003:2017 summaries are operational readiness aids and do not replace formal accredited certification audits.
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="stack-sm">
              <div className="hairline-list">
                <div className="hairline-item">
                  <strong>1. Local-First Session Storage</strong>
                  <div className="muted-copy">
                    Notes, saved memories, local knowledge chunks, IOC watchlists, feedback notes, and ISO control notes are held strictly per session in application memory and never exported or sold to third parties. Password candidates evaluated offline are never stored or logged.
                  </div>
                </div>
                <div className="hairline-item">
                  <strong>2. Optional Gemini AI &amp; Web Grounding</strong>
                  <div className="muted-copy">
                    In Offline Only mode, zero requests leave the server. When you explicitly switch to Gemini AI mode and submit a prompt or artifact, only that submission (plus user-approved memory/knowledge if toggled on in Settings) is sent to the configured AI API. Scrub live secrets before submitting artifacts online.
                  </div>
                </div>
                <div className="hairline-item">
                  <strong>3. Browser Speech &amp; Local Preferences</strong>
                  <div className="muted-copy">
                    Optional microphone voice dictation and speech synthesis use your browser&apos;s native Web Speech APIs. Acknowledgement of these policies is stored locally so you are only prompted when terms apply or update.
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="modal-footer">
          <button type="button" className="btn" onClick={onClose}>
            {uiText(language, 'close')}
          </button>
          <button
            type="button"
            className="btn btn-accent"
            onClick={() => {
              onAccept();
              onClose();
            }}
          >
            <CheckCircle2 size={14} /> {uiText(language, 'termsAcceptBtn')}
          </button>
        </div>
      </div>
    </div>
  );
};

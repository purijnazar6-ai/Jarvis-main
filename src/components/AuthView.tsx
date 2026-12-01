import React, { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, FileText, LogIn, RotateCcw, Shield, ShieldCheck, Terminal, UserPlus } from 'lucide-react';
import { isRtlLanguage, normalizeClientLanguage, uiText } from '../i18n';
import { LANGUAGE_OPTIONS, UserInfo, UserPreferences } from '../types';

export interface AuthSuccessPayload {
  token: string;
  user: UserInfo;
  preferences: UserPreferences;
  offline: boolean;
  workMode: string;
  aiConfigured: boolean;
  geminiConfigured?: boolean;
  message?: string;
}

interface AuthViewProps {
  onSuccess: (payload: AuthSuccessPayload) => void;
  termsAcceptedAt: string | null;
  onAcceptTerms: () => void;
  onOpenTerms: () => void;
}

export const AuthView: React.FC<AuthViewProps> = ({
  onSuccess,
  termsAcceptedAt,
  onAcceptTerms,
  onOpenTerms,
}) => {
  const [tab, setTab] = useState<'login' | 'register' | 'restore'>('login');
  const [lang, setLang] = useState('en');

  useEffect(() => {
    document.documentElement.lang = normalizeClientLanguage(lang);
    document.documentElement.dir = isRtlLanguage(lang) ? 'rtl' : 'ltr';
  }, [lang]);
  const [name, setName] = useState('');
  const [password, setPassword] = useState('');
  const [repeatPassword, setRepeatPassword] = useState('');
  const [age, setAge] = useState('25');
  const [location, setLocation] = useState('London');
  const [ip, setIp] = useState('127.0.0.1');
  const [port, setPort] = useState('8080');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const acceptance = () => ({
    terms_accepted: true,
    terms_accepted_at: termsAcceptedAt,
  });

  const launchLocalMode = async () => {
    setError('');
    if (!termsAcceptedAt) {
      setError(uiText(lang, 'termsRequired'));
      return;
    }
    setBusy(true);
    try {
      const resp = await fetch('/api/auth/local', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lang, ...acceptance() }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || 'Could not start local mode');
      onSuccess(data);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (!termsAcceptedAt) {
      setError(uiText(lang, 'termsRequired'));
      return;
    }

    if (tab === 'register' && password !== repeatPassword) {
      setError(uiText(lang, 'passwordsMismatch'));
      return;
    }

    setBusy(true);
    try {
      const endpoint =
        tab === 'login' ? '/api/auth/login' : tab === 'register' ? '/api/auth/register' : '/api/auth/resurrect';
      const payload =
        tab === 'login'
          ? { name, password, lang, ...acceptance() }
          : { name, password, age: Number(age), location, ip, port, lang, ...acceptance() };

      const resp = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      if (!resp.ok) {
        setError(data.error || 'Authentication failed.');
        return;
      }
      onSuccess(data);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-shell">
      <div className="auth-card">
        <div className="auth-header">
          <img src="/butler-logo.png" alt="B.U.T.L.E.R." className="brand-logo" />
          <div>
            <h1 className="brand-title">B.U.T.L.E.R.</h1>
            <div className="brand-subtitle">
              Vanilla Edition 1.0.0 · GNU/Linux · Cybersecurity · Open Source
            </div>
          </div>
        </div>

        <div className="form-field">
          <label className="field-label" htmlFor="auth-lang">
            {uiText(lang, 'authLangLabel')}
          </label>
          <select
            id="auth-lang"
            className="select"
            value={lang}
            onChange={(e) => setLang(e.target.value)}
          >
            {LANGUAGE_OPTIONS.map((opt) => (
              <option key={opt.code} value={opt.code}>
                {opt.label} ({opt.code})
              </option>
            ))}
          </select>
        </div>

        <div className="policy-notice-card" role="region" aria-label="Terms of Use and Privacy Policy Notice">
          <div className="row-between">
            <strong style={{ fontSize: '0.86rem', display: 'flex', alignItems: 'center', gap: 6 }}>
              <ShieldCheck size={15} /> {uiText(lang, 'termsNoticeTitle')}
            </strong>
            {termsAcceptedAt && (
              <span className="sev-label sev-ok" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                <CheckCircle2 size={12} /> {uiText(lang, 'termsAppliedTag')}
              </span>
            )}
          </div>
          <div className="muted-copy" style={{ fontSize: '0.8rem' }}>
            {uiText(lang, 'termsNoticeSummary')}
          </div>
          {!termsAcceptedAt && (
            <div className="policy-required-notice" role="alert" aria-live="assertive">
              <AlertTriangle size={15} aria-hidden="true" />
              <span>{uiText(lang, 'termsRequired')}</span>
            </div>
          )}
          <div className="row-gap">
            {!termsAcceptedAt && (
              <button type="button" className="btn btn-sm btn-accent" onClick={onAcceptTerms}>
                <CheckCircle2 size={13} /> {uiText(lang, 'termsAcceptBtn')}
              </button>
            )}
            <button type="button" className="btn btn-sm" onClick={onOpenTerms}>
              <FileText size={13} /> {uiText(lang, 'termsReviewBtn')}
            </button>
          </div>
        </div>

        <button
          type="button"
          className="btn btn-accent"
          onClick={launchLocalMode}
          disabled={busy || !termsAcceptedAt}
        >
          <Terminal size={16} />
          {uiText(lang, 'launchLocal')}
        </button>

        <div className="divider" />

        <div className="auth-tabs">
          <button
            type="button"
            className={`auth-tab ${tab === 'login' ? 'active' : ''}`}
            onClick={() => {
              setTab('login');
              setError('');
            }}
          >
            <LogIn size={14} style={{ verticalAlign: 'middle', marginRight: 5 }} />
            {uiText(lang, 'signIn')}
          </button>
          <button
            type="button"
            className={`auth-tab ${tab === 'register' ? 'active' : ''}`}
            onClick={() => {
              setTab('register');
              setError('');
            }}
          >
            <UserPlus size={14} style={{ verticalAlign: 'middle', marginRight: 5 }} />
            {uiText(lang, 'createAccount')}
          </button>
          <button
            type="button"
            className={`auth-tab ${tab === 'restore' ? 'active' : ''}`}
            onClick={() => {
              setTab('restore');
              setError('');
            }}
          >
            <RotateCcw size={14} style={{ verticalAlign: 'middle', marginRight: 5 }} />
            {uiText(lang, 'restore')}
          </button>
        </div>

        {tab === 'restore' && (
          <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>
            Use your original username and password to restore an account deleted after 3 failed sign-ins. Recovery works once.
          </div>
        )}

        {error && <div className="error-banner">{error}</div>}

        <form onSubmit={handleSubmit} className="form-grid">
          <div className="form-field full">
            <label className="field-label" htmlFor="auth-name">
              {uiText(lang, 'username')}
            </label>
            <input
              id="auth-name"
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Letters, spaces, hyphens"
              required
            />
          </div>

          <div className={`form-field ${tab === 'register' ? '' : 'full'}`}>
            <label className="field-label" htmlFor="auth-pw">
              {uiText(lang, 'password')}
            </label>
            <input
              id="auth-pw"
              type="password"
              className="input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={tab === 'register' ? '8+ chars, upper/lower/digit/special' : 'Enter password'}
              required
            />
          </div>

          {tab === 'register' && (
            <div className="form-field">
              <label className="field-label" htmlFor="auth-pw2">
                {uiText(lang, 'repeatPassword')}
              </label>
              <input
                id="auth-pw2"
                type="password"
                className="input"
                value={repeatPassword}
                onChange={(e) => setRepeatPassword(e.target.value)}
                required
              />
            </div>
          )}

          {(tab === 'register' || tab === 'restore') && (
            <>
              <div className="form-field">
                <label className="field-label" htmlFor="auth-age">
                  Age (18+)
                </label>
                <input
                  id="auth-age"
                  type="number"
                  min={1}
                  className="input"
                  value={age}
                  onChange={(e) => setAge(e.target.value)}
                  required
                />
              </div>
              <div className="form-field">
                <label className="field-label" htmlFor="auth-loc">
                  Location
                </label>
                <input
                  id="auth-loc"
                  className="input"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  required
                />
              </div>
              <div className="form-field">
                <label className="field-label" htmlFor="auth-ip">
                  IP address
                </label>
                <input
                  id="auth-ip"
                  className="input"
                  value={ip}
                  onChange={(e) => setIp(e.target.value)}
                  required
                />
              </div>
              <div className="form-field">
                <label className="field-label" htmlFor="auth-port">
                  Port (1–65535)
                </label>
                <input
                  id="auth-port"
                  className="input"
                  value={port}
                  onChange={(e) => setPort(e.target.value)}
                  required
                />
              </div>
            </>
          )}

          <div className="form-field full" style={{ marginTop: 4 }}>
            <button type="submit" className="btn" disabled={busy || !termsAcceptedAt}>
              <Shield size={15} />
              {busy
                ? uiText(lang, 'working')
                : tab === 'login'
                  ? uiText(lang, 'signIn')
                  : tab === 'register'
                    ? uiText(lang, 'createAccount')
                    : 'Resurrect deleted account'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

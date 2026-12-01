import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  BookOpen,
  BookmarkPlus,
  ClipboardCheck,
  Cpu,
  Database,
  Download,
  FileText,
  Globe,
  KeyRound,
  LogOut,
  MessageSquare,
  Mic,
  MicOff,
  Network,
  Pause,
  Play,
  RotateCcw,
  Send,
  Settings,
  Shield,
  ShieldCheck,
  Sparkles,
  Sun,
  Terminal,
  Trash2,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react';
import { apiJson } from './api';
import { AuthSuccessPayload, AuthView } from './components/AuthView';
import { CybersecurityPanel } from './components/CybersecurityPanel';
import { IsoCompliancePanel } from './components/IsoCompliancePanel';
import { KnowledgePanel } from './components/KnowledgePanel';
import { SettingsModal } from './components/SettingsModal';
import { TermsPrivacyModal } from './components/TermsPrivacyModal';
import { isRtlLanguage, normalizeClientLanguage, toBcp47Locale, uiText } from './i18n';
import { applyThemeCss } from './themes';
import {
  ChatItem,
  GroundingSource,
  PERSONALITIES,
  PROFILE_DESCRIPTIONS,
  SystemSnapshot,
  UserInfo,
  UserPreferences,
  WORK_MODES,
} from './types';

function formatBytesClient(size: number | null): string {
  if (size === null || Number.isNaN(size)) return '—';
  let value = size;
  const units = ['B', 'KB', 'MB', 'GB', 'TB'] as const;
  for (const unit of units) {
    if (value < 1024 || unit === 'TB') {
      return unit === 'B' ? `${value.toFixed(0)} ${unit}` : `${value.toFixed(1)} ${unit}`;
    }
    value /= 1024;
  }
  return `${value.toFixed(1)} TB`;
}

function formatRateClient(rate: number | null): string {
  return rate !== null ? `${formatBytesClient(rate)}/s` : '—';
}

function formatUptimeClient(seconds: number | null): string {
  if (seconds === null) return '—';
  const totalMin = Math.floor(seconds / 60);
  const days = Math.floor(totalMin / (24 * 60));
  const hours = Math.floor((totalMin % (24 * 60)) / 60);
  const mins = totalMin % 60;
  if (days) return `${days}d ${hours}h ${mins}m`;
  if (hours) return `${hours}h ${mins}m`;
  return `${mins}m`;
}

function formatClock(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export function App() {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<UserInfo | null>(null);
  const [preferences, setPreferences] = useState<UserPreferences | null>(null);
  const [offline, setOffline] = useState(true);
  const [workMode, setWorkMode] = useState('Cybersecurity learner');
  const [aiConfigured, setAiConfigured] = useState(false);
  const [geminiConfigured, setGeminiConfigured] = useState(false);

  const [activeTab, setActiveTab] = useState<
    'chat' | 'security' | 'iso' | 'network' | 'knowledge' | 'course'
  >('chat');
  const [useGrounding, setUseGrounding] = useState(true);
  const [messages, setMessages] = useState<ChatItem[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);

  const [showSettings, setShowSettings] = useState(false);
  const [showTermsModal, setShowTermsModal] = useState(false);
  const [termsAcceptedAt, setTermsAcceptedAt] = useState<string | null>(() => {
    try {
      return window.localStorage.getItem('butler_terms_accepted_v1');
    } catch {
      return null;
    }
  });
  const [saveReplyModal, setSaveReplyModal] = useState<string | null>(null);
  const [prefilledArtifact, setPrefilledArtifact] = useState('');

  // Focus timer state
  const [focusPreset, setFocusPreset] = useState(25);
  const [focusRemaining, setFocusRemaining] = useState(0);
  const [focusRunning, setFocusRunning] = useState(false);

  // Live system metrics
  const [metrics, setMetrics] = useState<SystemSnapshot | null>(null);

  // Voice input state
  const [listening, setListening] = useState(false);
  const [voiceAutoSend, setVoiceAutoSend] = useState(true);

  const composerRef = useRef<HTMLTextAreaElement | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const recognitionRef = useRef<any>(null);
  const voiceBaseInputRef = useRef('');
  const voiceAutoSendRef = useRef(true);

  useEffect(() => {
    voiceAutoSendRef.current = voiceAutoSend;
  }, [voiceAutoSend]);

  useEffect(() => {
    return () => {
      try {
        recognitionRef.current?.abort?.();
      } catch {
        // ignore cleanup error
      }
    };
  }, []);

  // Apply theme CSS and html lang/dir whenever preferences change
  useEffect(() => {
    if (preferences) {
      applyThemeCss(preferences.theme, preferences.accent_color, preferences.text_size);
      document.documentElement.lang = normalizeClientLanguage(preferences.language);
      document.documentElement.dir = isRtlLanguage(preferences.language) ? 'rtl' : 'ltr';
    } else {
      applyThemeCss('SOC Blue');
      document.documentElement.lang = 'en';
      document.documentElement.dir = 'ltr';
    }
  }, [preferences]);

  // Auto scroll chat
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Keyboard shortcuts: Ctrl+L focuses composer
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'l') {
        e.preventDefault();
        setActiveTab('chat');
        composerRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  // Poll system metrics every 3s
  useEffect(() => {
    if (!token || !preferences?.system_monitor) {
      setMetrics(null);
      return;
    }
    let active = true;
    const poll = async () => {
      try {
        const resp = await fetch('/api/system/metrics', {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!resp.ok || !active) return;
        const data = await resp.json();
        if (!data.disabled && data.snapshot && active) {
          setMetrics(data.snapshot);
        }
      } catch {
        // ignore transient poll errors
      }
    };
    poll();
    const id = setInterval(poll, 3000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, [token, preferences?.system_monitor]);

  // Focus countdown timer
  useEffect(() => {
    if (!focusRunning || focusRemaining <= 0) return;
    const id = setInterval(() => {
      setFocusRemaining((prev) => {
        if (prev <= 1) {
          setFocusRunning(false);
          setMessages((m) => [
            ...m,
            {
              id: `${Date.now()}-focus`,
              role: 'system',
              content: `Your ${focusPreset}-minute focus session is complete. Take a short break.`,
              timestamp: new Date().toTimeString().slice(0, 5),
            },
          ]);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [focusRunning, focusRemaining, focusPreset]);

  const speakText = useCallback(
    (text: string) => {
      if (!preferences?.speech_enabled || typeof window === 'undefined' || !('speechSynthesis' in window)) {
        return;
      }
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = toBcp47Locale(preferences.language);
      utter.rate = Math.min(2, Math.max(0.5, preferences.speech_rate / 175));
      utter.volume = preferences.speech_volume;
      window.speechSynthesis.speak(utter);
    },
    [preferences?.language, preferences?.speech_enabled, preferences?.speech_rate, preferences?.speech_volume],
  );

  useEffect(() => {
    if (!token) return;
    let active = true;
    let polling = false;
    const pollDueReminders = async () => {
      if (polling) return;
      polling = true;
      try {
        const response = await fetch('/api/reminders/due', {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok || !active) return;
        const payload = (await response.json()) as {
          reminders?: Array<{ id: string; text: string; dueAt: string }>;
        };
        for (const reminder of payload.reminders ?? []) {
          if (!active) break;
          const content =
            normalizeClientLanguage(preferences?.language) === 'uk'
              ? `Нагадування: ${reminder.text}`
              : `Reminder: ${reminder.text}`;
          setMessages((previous) =>
            previous.some((message) => message.id === `reminder-${reminder.id}`)
              ? previous
              : [
                  ...previous,
                  {
                    id: `reminder-${reminder.id}`,
                    role: 'system',
                    content,
                    timestamp: new Date().toTimeString().slice(0, 5),
                  },
                ],
          );
          speakText(content);
          if (typeof Notification !== 'undefined' && Notification.permission === 'granted') {
            new Notification('B.U.T.L.E.R.', { body: content });
          }
        }
      } catch {
        // A later poll retries if the server is temporarily unreachable.
      } finally {
        polling = false;
      }
    };

    void pollDueReminders();
    const intervalId = window.setInterval(() => void pollDueReminders(), 10000);
    return () => {
      active = false;
      window.clearInterval(intervalId);
    };
  }, [preferences?.language, speakText, token]);

  const acceptTermsAndPrivacy = useCallback(async () => {
    const stamp = new Date().toISOString();
    setTermsAcceptedAt(stamp);
    try {
      window.localStorage.setItem('butler_terms_accepted_v1', stamp);
    } catch {
      // ignore storage failure in private browsing
    }
    if (token) {
      try {
        const updated = await apiJson<UserPreferences>('/api/preferences', token, {
          method: 'PUT',
          body: { terms_accepted: true, terms_accepted_at: stamp },
        });
        setPreferences(updated);
      } catch {
        // keep local acknowledgement
      }
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-terms`,
          role: 'system',
          content: 'Terms of Use and Privacy Policy accepted and applied.',
          timestamp: new Date().toTimeString().slice(0, 5),
        },
      ]);
    }
  }, [token]);

  const handleAuthSuccess = (payload: AuthSuccessPayload) => {
    setToken(payload.token);
    setUser(payload.user);
    setPreferences(payload.preferences);
    setOffline(payload.offline);
    setWorkMode(payload.workMode);
    setAiConfigured(payload.aiConfigured);
    setGeminiConfigured(Boolean(payload.geminiConfigured));
    if (payload.preferences.terms_accepted && payload.preferences.terms_accepted_at && !termsAcceptedAt) {
      setTermsAcceptedAt(payload.preferences.terms_accepted_at);
    } else if (termsAcceptedAt && !payload.preferences.terms_accepted) {
      apiJson<UserPreferences>('/api/preferences', payload.token, {
        method: 'PUT',
        body: { terms_accepted: true, terms_accepted_at: termsAcceptedAt },
      }).catch(() => {});
    }
    setActiveTab('chat');
    setMessages([
      {
        id: 'welcome',
        role: 'assistant',
        content: payload.offline
          ? 'B.U.T.L.E.R. cybersecurity workbench ready in Offline mode. Local host audits, IP/CIDR inspection, Suricata EVE parsing, notes, memory, and the 9-lesson defensive course run locally. Type "help" for built-in commands.'
          : `B.U.T.L.E.R. cybersecurity workbench ready for ${payload.user.name}. Gemini AI streaming and structured security triage are active alongside local deterministic tools.`,
        timestamp: new Date().toTimeString().slice(0, 5),
      },
    ]);
  };

  const sendMessage = async (rawText: string) => {
    const text = rawText.trim();
    if (!text || !token || sending) return;
    setActiveTab('chat');

    const nowStamp = new Date().toTimeString().slice(0, 5);
    const assistantMsgId = `${Date.now()}-a`;
    setMessages((prev) => [
      ...prev,
      { id: `${Date.now()}-u`, role: 'user', content: text, timestamp: nowStamp },
      { id: assistantMsgId, role: 'assistant', content: '', timestamp: nowStamp },
    ]);
    setSending(true);

    try {
      const resp = await fetch('/api/assistant/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ text, useGrounding }),
      });

      if (!resp.ok || !resp.body) {
        const errText = await resp.text();
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId ? { ...m, content: errText || 'Request failed.' } : m,
          ),
        );
        return;
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let accumulated = '';
      let finalReply = '';
      let finalOpenUrl: string | undefined;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split('\n\n');
        buffer = events.pop() ?? '';

        for (const rawEvent of events) {
          const line = rawEvent
            .split('\n')
            .find((l) => l.startsWith('data: '));
          if (!line) continue;
          const payload = JSON.parse(line.slice(6)) as {
            chunk?: string;
            done?: boolean;
            reply?: string;
            openUrl?: string;
            sources?: GroundingSource[];
            timer?: { seconds: number; label: string; kind: 'timer' | 'focus' };
            recent_commands?: string[];
            error?: string;
          };

          if (payload.error) {
            accumulated = `Error: ${payload.error}`;
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantMsgId ? { ...m, content: accumulated } : m)),
            );
            return;
          }

          if (payload.chunk) {
            accumulated += payload.chunk;
            const snapshot = accumulated;
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantMsgId ? { ...m, content: snapshot } : m)),
            );
          }

          if (payload.done) {
            finalReply = payload.reply ?? accumulated;
            finalOpenUrl = payload.openUrl;
            const finalSources = Array.isArray(payload.sources) ? payload.sources : undefined;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      content: finalReply,
                      timestamp: new Date().toTimeString().slice(0, 5),
                      openUrl: finalOpenUrl,
                      sources: finalSources,
                    }
                  : m,
              ),
            );
            if (payload.recent_commands && preferences) {
              setPreferences({ ...preferences, recent_commands: payload.recent_commands });
            }
            if (payload.timer && payload.timer.seconds > 0) {
              const secs = Number(payload.timer.seconds);
              const timerInfo = payload.timer;
              setTimeout(() => {
                const notice =
                  timerInfo.kind === 'focus'
                    ? `Focus session (${timerInfo.label}) complete.`
                    : `Your ${timerInfo.label} timer is done.`;
                setMessages((prev) => [
                  ...prev,
                  {
                    id: `${Date.now()}-t`,
                    role: 'system',
                    content: notice,
                    timestamp: new Date().toTimeString().slice(0, 5),
                  },
                ]);
                speakText(notice);
              }, Math.min(secs * 1000, 2147483647));
            }
          }
        }
      }

      if (finalReply) {
        speakText(finalReply);
      }
    } catch (err) {
      const msg = (err as Error).message || 'Request failed.';
      setMessages((prev) =>
        prev.map((m) => (m.id === assistantMsgId ? { ...m, content: `Error: ${msg}` } : m)),
      );
    } finally {
      setSending(false);
    }
  };

  const handleWorkModeChange = async (nextMode: string) => {
    setWorkMode(nextMode);
    if (!token) return;
    await apiJson('/api/assistant/mode', token, {
      method: 'POST',
      body: { workMode: nextMode },
    });
    if (preferences) {
      setPreferences({ ...preferences, work_mode: nextMode });
    }
  };

  const handlePersonalityChange = async (nextPersonality: string) => {
    if (!token || !preferences) return;
    setPreferences({ ...preferences, personality: nextPersonality });
    await apiJson('/api/preferences', token, {
      method: 'PUT',
      body: { personality: nextPersonality },
    });
  };

  const setOnlineMode = async (nextOffline: boolean) => {
    if (!token || nextOffline === offline) return;
    await apiJson('/api/assistant/mode', token, {
      method: 'POST',
      body: { offline: nextOffline },
    });
    setOffline(nextOffline);
    setMessages((prev) => [
      ...prev,
      {
        id: `${Date.now()}-mode`,
        role: 'system',
        content: nextOffline
          ? 'Switched to Offline Only mode. Built-in security tools remain active; external AI is paused.'
          : 'Switched to Gemini AI mode. Streaming responses and structured security triage are active.',
        timestamp: new Date().toTimeString().slice(0, 5),
      },
    ]);
  };

  const handleOpenSafeFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) {
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-file-err`,
          role: 'system',
          content: `File "${file.name}" exceeds the 10 MB safety limit.`,
          timestamp: new Date().toTimeString().slice(0, 5),
        },
      ]);
      return;
    }
    const content = await file.text();
    const preview = content.slice(0, 12000);
    setActiveTab('chat');
    setMessages((prev) => [
      ...prev,
      {
        id: `${Date.now()}-file`,
        role: 'assistant',
        content: `Safe local preview of "${file.name}" (${file.size} bytes, not executed):\n\n${preview}${content.length > 12000 ? '\n\n… [truncated at 12,000 characters]' : ''}`,
        timestamp: new Date().toTimeString().slice(0, 5),
      },
    ]);
  };

  const handleExportChat = () => {
    const lines = messages.map((m) => `[${m.timestamp}] ${m.role.toUpperCase()}: ${m.content}`);
    const blob = new Blob([lines.join('\n\n')], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `butler-session-${new Date().toISOString().slice(0, 10)}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleClearChat = async () => {
    if (token) {
      await apiJson('/api/assistant/clear-chat', token, { method: 'POST' });
    }
    setMessages([
      {
        id: `${Date.now()}-new`,
        role: 'system',
        content: 'Started a new conversation.',
        timestamp: new Date().toTimeString().slice(0, 5),
      },
    ]);
  };

  const stopVoiceInput = useCallback(() => {
    try {
      recognitionRef.current?.stop?.();
    } catch {
      // ignore stop errors
    }
    recognitionRef.current = null;
    setListening(false);
  }, []);

  const submitComposer = useCallback(
    (overrideText?: string) => {
      if (listening) {
        stopVoiceInput();
      }
      const text = (overrideText ?? input).trim();
      if (!text || sending) return;
      setInput('');
      voiceBaseInputRef.current = '';
      sendMessage(text);
    },
    [input, listening, sending, stopVoiceInput],
  );

  const toggleVoiceInput = () => {
    if (listening) {
      stopVoiceInput();
      composerRef.current?.focus();
      return;
    }

    const SpeechRecognition =
      (window as unknown as Record<string, unknown>).SpeechRecognition ||
      (window as unknown as Record<string, unknown>).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-mic`,
          role: 'system',
          content: 'Browser speech recognition is unavailable in this browser.',
          timestamp: new Date().toTimeString().slice(0, 5),
        },
      ]);
      return;
    }

    voiceBaseInputRef.current = input.trim();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const recognition = new (SpeechRecognition as any)();
    recognition.lang = toBcp47Locale(preferences?.language);
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;
    recognitionRef.current = recognition;
    setListening(true);

    recognition.onresult = (event: {
      results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }>;
    }) => {
      const parts: string[] = [];
      let hasFinal = false;
      for (let i = 0; i < event.results.length; i++) {
        const res = event.results[i];
        const piece = res?.[0]?.transcript?.trim();
        if (piece) parts.push(piece);
        if (res?.isFinal) hasFinal = true;
      }
      const spoken = parts.join(' ').trim();
      const combined = [voiceBaseInputRef.current, spoken].filter(Boolean).join(' ');
      setInput(combined);

      if (hasFinal && spoken) {
        stopVoiceInput();
        if (voiceAutoSendRef.current) {
          setInput('');
          voiceBaseInputRef.current = '';
          sendMessage(combined);
        } else {
          composerRef.current?.focus();
        }
      }
    };
    recognition.onerror = () => {
      recognitionRef.current = null;
      setListening(false);
    };
    recognition.onend = () => {
      recognitionRef.current = null;
      setListening(false);
    };
    recognition.start();
  };

  const handleLogout = async () => {
    if (token) {
      await apiJson('/api/auth/logout', token, { method: 'POST' });
    }
    setToken(null);
    setUser(null);
    setPreferences(null);
    setMessages([]);
  };

  const handleEmergencyExit = () => {
    const activeToken = token;
    try {
      recognitionRef.current?.abort?.();
    } catch (err) {
      console.error('Could not stop voice recognition during emergency exit.', err);
    }
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    setListening(false);
    setFocusRunning(false);
    setShowSettings(false);
    setShowTermsModal(false);
    setSaveReplyModal(null);
    setPrefilledArtifact('');
    setToken(null);
    setUser(null);
    setPreferences(null);
    setMessages([]);

    if (activeToken) {
      void apiJson('/api/auth/logout', activeToken, { method: 'POST' }).catch((err) => {
        console.error('Could not invalidate the session during emergency exit.', err);
      });
    }

    window.close();
  };

  const handleSaveMemoryModal = async () => {
    if (!token || !saveReplyModal?.trim()) return;
    await apiJson('/api/memory', token, {
      method: 'POST',
      body: { detail: saveReplyModal.trim() },
    });
    setSaveReplyModal(null);
    setMessages((prev) => [
      ...prev,
      {
        id: `${Date.now()}-mem`,
        role: 'system',
        content: 'Saved excerpt to local memory.',
        timestamp: new Date().toTimeString().slice(0, 5),
      },
    ]);
  };

  if (!token || !user || !preferences) {
    return (
      <>
        <AuthView
          onSuccess={handleAuthSuccess}
          termsAcceptedAt={termsAcceptedAt}
          onAcceptTerms={acceptTermsAndPrivacy}
          onOpenTerms={() => setShowTermsModal(true)}
        />
        {showTermsModal && (
          <TermsPrivacyModal
            language={document.documentElement.lang || 'en'}
            acceptedAt={termsAcceptedAt}
            onAccept={acceptTermsAndPrivacy}
            onClose={() => setShowTermsModal(false)}
          />
        )}
      </>
    );
  }

  return (
    <div className="app-shell">
      {/* 3-Zone Top Bar */}
      <header className="app-header">
        <div className="brand-group">
          <img src="/butler-logo.png" alt="B.U.T.L.E.R." className="brand-logo" />
          <h1 className="brand-title">B.U.T.L.E.R.</h1>
        </div>

        <nav className="top-nav" aria-label="Workspace sections">
          <button
            type="button"
            className={`nav-tab ${activeTab === 'chat' ? 'active' : ''}`}
            onClick={() => setActiveTab('chat')}
          >
            <MessageSquare size={15} /> {uiText(preferences.language, 'navAssistant')}
          </button>
          <button
            type="button"
            className={`nav-tab ${activeTab === 'security' || activeTab === 'course' ? 'active' : ''}`}
            onClick={() => setActiveTab('security')}
          >
            <Shield size={15} /> {uiText(preferences.language, 'navSecurity')}
          </button>
          <button
            type="button"
            className={`nav-tab ${activeTab === 'iso' ? 'active' : ''}`}
            onClick={() => setActiveTab('iso')}
          >
            <ClipboardCheck size={15} /> {uiText(preferences.language, 'navIso')}
          </button>
          <button
            type="button"
            className={`nav-tab ${activeTab === 'network' ? 'active' : ''}`}
            onClick={() => setActiveTab('network')}
          >
            <Network size={15} /> {uiText(preferences.language, 'navNetwork')}
          </button>
          <button
            type="button"
            className={`nav-tab ${activeTab === 'knowledge' ? 'active' : ''}`}
            onClick={() => setActiveTab('knowledge')}
          >
            <Database size={15} /> {uiText(preferences.language, 'navKnowledge')}
          </button>
        </nav>

        <div className="header-actions">
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setShowSettings(true)}
          >
            <Settings size={14} /> {uiText(preferences.language, 'settings')}
          </button>
          <button type="button" className="btn btn-sm" onClick={handleLogout}>
            <LogOut size={14} /> {uiText(preferences.language, 'signOut')}
          </button>
          <button
            type="button"
            className="btn btn-sm btn-danger"
            onClick={handleEmergencyExit}
            aria-label={uiText(preferences.language, 'emergencyExit')}
            title={uiText(preferences.language, 'emergencyExit')}
          >
            <LogOut size={14} /> {uiText(preferences.language, 'emergencyExit')}
          </button>
        </div>
      </header>

      {/* Main Workspace */}
      <div className="workspace-grid">
        {/* Left Telemetry & Quick Ops Rail */}
        <aside className="sidebar">
          {preferences.system_monitor && (
            <section className="rail-section">
              <div className="rail-heading">
                <span>Host Telemetry</span>
                <span className="mono-text">{metrics ? formatUptimeClient(metrics.uptime_seconds) : '—'}</span>
              </div>
              {metrics ? (
                <div className="telemetry-grid">
                  <div className="telemetry-row">
                    <div className="telemetry-top">
                      <span className="muted-copy">CPU</span>
                      <span className="mono-text">
                        {metrics.cpu_percent !== null ? `${metrics.cpu_percent.toFixed(0)}%` : '—'}
                        {metrics.cpu_temperature_c !== null ? ` · ${metrics.cpu_temperature_c.toFixed(0)}°C` : ''}
                      </span>
                    </div>
                    <div className="telemetry-bar">
                      <div
                        className="telemetry-fill"
                        style={{ width: `${Math.min(100, metrics.cpu_percent ?? 0)}%` }}
                      />
                    </div>
                  </div>

                  <div className="telemetry-row">
                    <div className="telemetry-top">
                      <span className="muted-copy">Memory</span>
                      <span className="mono-text">
                        {metrics.memory_percent !== null ? `${metrics.memory_percent.toFixed(0)}%` : '—'} ·{' '}
                        {formatBytesClient(metrics.memory_used_bytes)}
                      </span>
                    </div>
                    <div className="telemetry-bar">
                      <div
                        className="telemetry-fill"
                        style={{ width: `${Math.min(100, metrics.memory_percent ?? 0)}%` }}
                      />
                    </div>
                  </div>

                  <div className="telemetry-row">
                    <div className="telemetry-top">
                      <span className="muted-copy">Disk</span>
                      <span className="mono-text">
                        {metrics.disk_percent.toFixed(0)}% · {formatBytesClient(metrics.disk_used_bytes)}
                      </span>
                    </div>
                    <div className="telemetry-bar">
                      <div
                        className="telemetry-fill"
                        style={{ width: `${Math.min(100, metrics.disk_percent)}%` }}
                      />
                    </div>
                  </div>

                  <div className="telemetry-top">
                    <span className="muted-copy">Net RX / TX</span>
                    <span className="mono-text">
                      {formatRateClient(metrics.network_receive_bytes_per_second)} /{' '}
                      {formatRateClient(metrics.network_send_bytes_per_second)}
                    </span>
                  </div>
                </div>
              ) : (
                <div className="muted-copy">Sampling telemetry...</div>
              )}
            </section>
          )}

          <div className="divider" />

          <section className="rail-section">
            <div className="rail-heading">
              <span>Quick Security Ops</span>
            </div>
            <div className="sidebar-stack">
              <button
                type="button"
                className="btn btn-left"
                onClick={() => sendMessage('security check')}
              >
                <ShieldCheck size={14} /> Host Baseline Audit
              </button>
              <button
                type="button"
                className="btn btn-left"
                onClick={() => sendMessage('os security')}
              >
                <Activity size={14} /> OS &amp; Kernel Info
              </button>
              <button
                type="button"
                className="btn btn-left"
                onClick={() => sendMessage('ssh security')}
              >
                <KeyRound size={14} /> SSH Permissions
              </button>
              <button
                type="button"
                className="btn btn-left"
                onClick={() => setActiveTab('iso')}
              >
                <ClipboardCheck size={14} /> ISO 27001 / 27003
              </button>
              <button
                type="button"
                className="btn btn-left"
                onClick={() => setActiveTab('course')}
              >
                <BookOpen size={14} /> Defensive Course
              </button>
              <button
                type="button"
                className="btn btn-left"
                onClick={() => sendMessage('daily briefing')}
              >
                <Sun size={14} /> Daily Briefing
              </button>
              <button
                type="button"
                className="btn btn-left"
                onClick={() => sendMessage('pc specs')}
              >
                <Cpu size={14} /> PC Specifications
              </button>
            </div>
          </section>

          <div className="divider" />

          <section className="rail-section">
            <div className="rail-heading">
              <span>Focus Timer</span>
              <select
                className="select compact-select"
                value={focusPreset}
                onChange={(e) => setFocusPreset(Number(e.target.value))}
                aria-label="Focus preset"
              >
                {[15, 25, 45, 60].map((m) => (
                  <option key={m} value={m}>
                    {m}m
                  </option>
                ))}
              </select>
            </div>
            {focusRemaining > 0 && (
              <div className="focus-readout">{formatClock(focusRemaining)}</div>
            )}
            <div className="focus-row">
              {focusRemaining === 0 ? (
                <button
                  type="button"
                  className="btn btn-sm btn-accent"
                  style={{ flex: 1 }}
                  onClick={() => {
                    setFocusRemaining(focusPreset * 60);
                    setFocusRunning(true);
                  }}
                >
                  <Play size={13} /> Start {focusPreset}m
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    className="btn btn-sm"
                    style={{ flex: 1 }}
                    onClick={() => setFocusRunning(!focusRunning)}
                  >
                    {focusRunning ? <Pause size={13} /> : <Play size={13} />}
                    {focusRunning ? 'Pause' : 'Resume'}
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => {
                      setFocusRunning(false);
                      setFocusRemaining(0);
                    }}
                    aria-label="Reset focus timer"
                  >
                    <RotateCcw size={13} />
                  </button>
                </>
              )}
            </div>
          </section>

          {preferences.recent_commands.length > 0 && (
            <>
              <div className="divider" />
              <section className="rail-section">
                <div className="rail-heading">
                  <span>Recent Commands</span>
                </div>
                <div className="sidebar-stack">
                  {preferences.recent_commands.slice(0, 6).map((cmd) => (
                    <button
                      key={cmd}
                      type="button"
                      className="quick-chip"
                      style={{ textAlign: 'left', overflow: 'hidden', textOverflow: 'ellipsis' }}
                      onClick={() => sendMessage(cmd)}
                      title={cmd}
                    >
                      {cmd}
                    </button>
                  ))}
                </div>
              </section>
            </>
          )}
        </aside>

        {/* Main Content Panel */}
        <main className="main-panel">
          {/* Workspace Toolbar */}
          <div className="workspace-toolbar">
            <div className="toolbar-group">
              <div className="segmented" role="group" aria-label="AI Engine Mode">
                <button
                  type="button"
                  className={`segmented-btn ${!offline ? 'active' : ''}`}
                  onClick={() => setOnlineMode(false)}
                >
                  {uiText(preferences.language, 'geminiAi')}
                </button>
                <button
                  type="button"
                  className={`segmented-btn ${offline ? 'active' : ''}`}
                  onClick={() => setOnlineMode(true)}
                >
                  {uiText(preferences.language, 'offlineOnly')}
                </button>
              </div>

              <select
                className="select compact-select"
                value={workMode}
                onChange={(e) => handleWorkModeChange(e.target.value)}
                title={PROFILE_DESCRIPTIONS[workMode]}
                aria-label="Work profile"
              >
                {WORK_MODES.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>

              <select
                className="select compact-select"
                value={preferences.personality}
                onChange={(e) => handlePersonalityChange(e.target.value)}
                aria-label="Assistant personality"
              >
                {PERSONALITIES.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>

            <div className="toolbar-group">
              {!offline && (
                <button
                  type="button"
                  className={`btn btn-sm ${useGrounding ? 'btn-accent' : ''}`}
                  onClick={() => setUseGrounding((v) => !v)}
                  title="Ground online Gemini AI responses with live Google Search citations"
                >
                  <Globe size={13} /> Web Grounding: {useGrounding ? 'On' : 'Off'}
                </button>
              )}

              <span className="inline-meta">
                Operator: {preferences.profile_name} ·{' '}
                {offline
                  ? 'Local deterministic mode'
                  : geminiConfigured || aiConfigured
                    ? 'Gemini AI ready'
                    : 'Server AI key unset'}
              </span>

              {activeTab === 'chat' && (
                <>
                  <label className="btn btn-sm" style={{ margin: 0 }}>
                    <FileText size={13} /> Inspect file
                    <input
                      type="file"
                      accept=".txt,.md,.json,.jsonl,.py,.ts,.tsx,.js,.css,.html,.sh,.log,.csv,.yml,.yaml"
                      hidden
                      onChange={handleOpenSafeFile}
                    />
                  </label>
                  <button type="button" className="btn btn-sm" onClick={handleExportChat}>
                    <Download size={13} /> Export
                  </button>
                  <button type="button" className="btn btn-sm" onClick={handleClearChat}>
                    <Trash2 size={13} /> Clear
                  </button>
                </>
              )}
            </div>
          </div>

          {!termsAcceptedAt && (
            <div className="policy-notice-bar" role="status" aria-live="polite">
              <div className="policy-notice-copy">
                <strong style={{ fontSize: '0.86rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                  <ShieldCheck size={15} /> {uiText(preferences.language, 'termsNoticeTitle')}
                </strong>
                <span className="muted-copy" style={{ fontSize: '0.8rem' }}>
                  {uiText(preferences.language, 'termsNoticeSummary')}
                </span>
              </div>
              <div className="row-gap">
                <button type="button" className="btn btn-sm" onClick={() => setShowTermsModal(true)}>
                  <FileText size={13} /> {uiText(preferences.language, 'termsReviewBtn')}
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-accent"
                  onClick={acceptTermsAndPrivacy}
                >
                  {uiText(preferences.language, 'termsAcceptBtn')}
                </button>
              </div>
            </div>
          )}

          {activeTab === 'chat' && (
            <div className="chat-container">
              <div className="quick-prompts" role="group" aria-label="Quick commands">
                {(offline
                  ? [
                      { label: 'System status', cmd: 'system status' },
                      { label: 'SSH permissions', cmd: 'ssh security' },
                      { label: 'Daily briefing', cmd: 'daily briefing' },
                      { label: 'PC specs', cmd: 'pc specs' },
                      { label: 'ISO 27001 audit', cmd: 'iso audit' },
                      { label: 'ISO 27003 guide', cmd: 'iso 27003 clause 6' },
                      { label: 'Host audit', cmd: 'security check' },
                      { label: 'Port 22', cmd: 'port 22' },
                      { label: 'SHA-256', cmd: 'sha256 butler-offline-verify' },
                      { label: 'Check password', cmd: 'check password CorrectHorse99!' },
                      { label: 'Export SoA', cmd: 'export soa' },
                      { label: 'Help', cmd: 'help' },
                    ]
                  : [
                      { label: 'System status', cmd: 'system status' },
                      { label: 'SSH permissions', cmd: 'ssh security' },
                      { label: 'Daily briefing', cmd: 'daily briefing' },
                      { label: 'PC specs', cmd: 'pc specs' },
                      { label: 'Host audit', cmd: 'security check' },
                      { label: 'ISO 27001 A.8.15', cmd: 'iso 27001 A.8.15' },
                      {
                        label: 'Latest Linux/OpenSSH CVEs',
                        cmd: 'Summarize recent high-impact Linux kernel or OpenSSH CVEs and defensive patch steps.',
                      },
                      {
                        label: 'Explain MITRE T1071',
                        cmd: 'Explain MITRE ATT&CK T1071 and how to detect it in Suricata logs.',
                      },
                      {
                        label: 'Linux hardening',
                        cmd: 'Give me a concise Linux server hardening checklist aligned with ISO 27001.',
                      },
                      { label: 'Export SoA', cmd: 'export soa' },
                      { label: 'Help', cmd: 'help' },
                    ]
                ).map((q) => (
                  <button
                    key={q.label}
                    type="button"
                    className="quick-chip"
                    disabled={sending}
                    title={q.cmd}
                    onClick={() => sendMessage(q.cmd)}
                  >
                    {q.label}
                  </button>
                ))}
              </div>

              <div className="chat-messages">
                {messages.map((msg) => (
                  <div key={msg.id} className={`msg-row ${msg.role}`}>
                    <div className="msg-meta">
                      <span>
                        {msg.role === 'user'
                          ? preferences.profile_name
                          : msg.role === 'system'
                            ? 'System Notice'
                            : 'B.U.T.L.E.R.'}
                      </span>
                      <span className="mono-text">{msg.timestamp}</span>
                      {msg.role === 'assistant' && msg.content && (
                        <>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{ padding: '2px 7px', fontSize: '0.72rem' }}
                            onClick={() => setSaveReplyModal(msg.content)}
                            title="Trim and save reply to local memory"
                          >
                            <BookmarkPlus size={12} /> Save
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{ padding: '2px 7px', fontSize: '0.72rem' }}
                            onClick={() => {
                              setPrefilledArtifact(msg.content);
                              setActiveTab('security');
                            }}
                            title="Send snippet to Security Lab Code Auditor"
                          >
                            <Sparkles size={12} /> Security Lab
                          </button>
                        </>
                      )}
                    </div>
                    <div className="msg-bubble">
                      {msg.content || (sending ? 'Analyzing…' : '')}
                      {msg.openUrl && (
                        <div style={{ marginTop: 8 }}>
                          <a
                            href={msg.openUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            style={{ color: 'var(--accent)', fontWeight: 600 }}
                          >
                            Open link: {msg.openUrl} ↗
                          </a>
                        </div>
                      )}
                      {msg.sources && msg.sources.length > 0 && (
                        <div className="sources-wrap">
                          <div className="mono-label">WEB GROUNDING SOURCES</div>
                          <div className="sources-list">
                            {msg.sources.map((src, i) => (
                              <a
                                key={`${src.uri}-${i}`}
                                href={src.uri}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="source-link"
                              >
                                <Globe size={12} /> {src.title} ↗
                              </a>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
                <div ref={chatEndRef} />
              </div>

              <div className="chat-composer">
                <div className={`composer-dock ${listening ? 'listening' : ''}`}>
                  <textarea
                    ref={composerRef}
                    className="composer-textarea"
                    placeholder={
                      listening
                        ? 'Listening… speak now (click mic to stop or Send immediately)'
                        : "Ask B.U.T.L.E.R. cybersecurity questions, paste code with 'review code:', or use voice…"
                    }
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={(e) => {
                      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                        e.preventDefault();
                        submitComposer();
                      } else if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        submitComposer();
                      }
                    }}
                  />
                  <div className="composer-actions">
                    <button
                      type="button"
                      className={`composer-icon-btn ${listening ? 'recording' : ''}`}
                      onClick={toggleVoiceInput}
                      title={listening ? 'Stop voice input' : 'Start voice input'}
                      aria-label={listening ? 'Stop voice input' : 'Start voice input'}
                      aria-pressed={listening}
                    >
                      {listening ? <MicOff size={16} /> : <Mic size={16} />}
                    </button>
                    <button
                      type="button"
                      className={`composer-icon-btn ${preferences.speech_enabled ? 'active' : ''}`}
                      onClick={async () => {
                        const nextSpeech = !preferences.speech_enabled;
                        setPreferences({ ...preferences, speech_enabled: nextSpeech });
                        await apiJson('/api/preferences', token, {
                          method: 'PUT',
                          body: { speech_enabled: nextSpeech },
                        });
                      }}
                      title={preferences.speech_enabled ? 'Mute speech output' : 'Enable speech output'}
                      aria-label="Toggle speech output"
                      aria-pressed={preferences.speech_enabled}
                    >
                      {preferences.speech_enabled ? <Volume2 size={16} /> : <VolumeX size={16} />}
                    </button>
                    <button
                      type="button"
                      className="btn btn-accent composer-send-btn"
                      disabled={sending || !input.trim()}
                      onClick={() => submitComposer()}
                    >
                      <Send size={15} /> {uiText(preferences.language, 'send')}
                    </button>
                  </div>
                </div>
                <div className="composer-hint">
                  <div className="row-gap">
                    <span>
                      <Terminal size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                      {workMode} · {preferences.personality}
                    </span>
                    <label className="voice-toggle-label">
                      <input
                        type="checkbox"
                        checked={voiceAutoSend}
                        onChange={(e) => setVoiceAutoSend(e.target.checked)}
                      />
                      Auto-send voice
                    </label>
                  </div>
                  <span className="mono-text">
                    {listening
                      ? 'Mic active · speak or click Send'
                      : sending
                        ? 'Streaming...'
                        : 'Ctrl+L focus · Enter send'}
                  </span>
                </div>
              </div>
            </div>
          )}

          {(activeTab === 'security' || activeTab === 'network' || activeTab === 'course') && (
            <CybersecurityPanel
              token={token}
              viewMode={activeTab}
              offline={offline}
              aiConfigured={geminiConfigured || aiConfigured}
              iocs={preferences.network_iocs}
              prefilledArtifact={prefilledArtifact}
              onAskAssistant={(prompt) => sendMessage(prompt)}
              onUpdateIocs={async (nextIocs) => {
                setPreferences({ ...preferences, network_iocs: nextIocs });
                await apiJson('/api/preferences', token, {
                  method: 'PUT',
                  body: { network_iocs: nextIocs },
                });
              }}
            />
          )}

          {activeTab === 'iso' && (
            <IsoCompliancePanel
              token={token}
              offline={offline}
              aiConfigured={geminiConfigured || aiConfigured}
              onAskAssistant={(prompt) => sendMessage(prompt)}
            />
          )}

          {activeTab === 'knowledge' && <KnowledgePanel token={token} />}
        </main>
      </div>

      {/* Settings Modal */}
      {showSettings && (
        <SettingsModal
          token={token}
          user={user}
          preferences={preferences}
          aiConfigured={aiConfigured}
          geminiConfigured={geminiConfigured}
          termsAcceptedAt={termsAcceptedAt}
          onOpenTerms={() => setShowTermsModal(true)}
          onClose={() => setShowSettings(false)}
          onSavePreferences={(updated) => {
            setPreferences(updated);
            setWorkMode(updated.work_mode);
          }}
          onAccountDeleted={() => {
            setShowSettings(false);
            setToken(null);
            setUser(null);
            setPreferences(null);
            setMessages([]);
          }}
        />
      )}

      {showTermsModal && (
        <TermsPrivacyModal
          language={preferences.language}
          acceptedAt={termsAcceptedAt}
          onAccept={acceptTermsAndPrivacy}
          onClose={() => setShowTermsModal(false)}
        />
      )}

      {/* Save AI Reply to Memory Modal */}
      {saveReplyModal !== null && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-panel" style={{ maxWidth: 540 }}>
            <div className="modal-header">
              <h3 style={{ margin: 0 }}>Save Excerpt to Local Memory</h3>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setSaveReplyModal(null)}
              >
                <X size={15} />
              </button>
            </div>
            <div className="modal-body">
              <div className="muted-copy">
                Trim or edit this text before saving it to local memory (400 character limit):
              </div>
              <textarea
                className="textarea"
                rows={5}
                maxLength={400}
                value={saveReplyModal}
                onChange={(e) => setSaveReplyModal(e.target.value)}
              />
            </div>
            <div className="modal-footer">
              <button
                type="button"
                className="btn"
                onClick={() => setSaveReplyModal(null)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-accent"
                onClick={handleSaveMemoryModal}
              >
                Save to Memory
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;

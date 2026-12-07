import React, { useState, useEffect } from 'react';
import { useAuth } from '../../context/AuthContext';
import { ApiClientError } from '../../api/client';
import { Modal } from '../common/Modal';
import { Lock, Mail, AlertCircle, CheckCircle2, Clock } from 'lucide-react';

interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const AuthModal: React.FC<AuthModalProps> = ({ isOpen, onClose }) => {
  const { login, register } = useAuth();
  const [isRegisterTab, setIsRegisterTab] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [rateLimitCountdown, setRateLimitCountdown] = useState<number | null>(null);

  useEffect(() => {
    if (rateLimitCountdown === null || rateLimitCountdown <= 0) return;
    const timer = setInterval(() => {
      setRateLimitCountdown((prev) => (prev && prev > 1 ? prev - 1 : null));
    }, 1000);
    return () => clearInterval(timer);
  }, [rateLimitCountdown]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSuccessMsg(null);

    if (!email.trim() || !password) {
      setErrorMsg('Please provide both email and password.');
      return;
    }

    if (isRegisterTab && password.length < 8) {
      setErrorMsg('Password must be at least 8 characters in length.');
      return;
    }

    setLoading(true);
    try {
      if (isRegisterTab) {
        await register({ email: email.trim(), password });
        setSuccessMsg('Account registered successfully. Signing in...');
      }
      await login({ username: email.trim(), password });
      onClose();
    } catch (err: unknown) {
      if (err instanceof ApiClientError && err.status === 429) {
        const waitSec = err.retryAfter || 60;
        setRateLimitCountdown(waitSec);
        setErrorMsg(`Rate limit exceeded on authentication endpoint. Please wait ${waitSec}s.`);
      } else if (err instanceof Error) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg('Authentication failed. Please verify credentials.');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={isRegisterTab ? 'Register Account' : 'Authenticate Session'}
      icon={<Lock size={14} color="var(--color-primary)" />}
      maxWidth="390px"
    >
      <div style={{ display: 'flex', borderBottom: '1px solid var(--border-subtle)' }}>
        {[
          { label: 'Sign In', reg: false },
          { label: 'Register', reg: true },
        ].map((tab) => {
          const active = isRegisterTab === tab.reg;
          return (
            <button
              key={tab.label}
              type="button"
              onClick={() => {
                setIsRegisterTab(tab.reg);
                setErrorMsg(null);
              }}
              style={{
                flex: 1,
                padding: '9px 12px',
                fontSize: '12.5px',
                fontWeight: active ? 600 : 500,
                background: 'none',
                border: 'none',
                borderBottom: active ? '2px solid var(--color-ink)' : '2px solid transparent',
                color: active ? 'var(--text-primary)' : 'var(--text-muted)',
                cursor: 'pointer',
              }}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      <form onSubmit={handleSubmit} style={{ padding: '16px' }}>
        {errorMsg && (
          <div className="callout callout-error" style={{ marginBottom: '14px', fontSize: '12px' }}>
            <AlertCircle size={14} style={{ flexShrink: 0, marginTop: '2px' }} />
            <div>
              <span>{errorMsg}</span>
              {rateLimitCountdown !== null && (
                <div style={{ marginTop: '4px', display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <Clock size={12} />
                  <span className="font-mono tabular-nums">Unlocks in {rateLimitCountdown}s</span>
                </div>
              )}
            </div>
          </div>
        )}

        {successMsg && (
          <div
            className="callout"
            style={{
              borderColor: 'rgba(22, 163, 74, 0.28)',
              backgroundColor: 'var(--color-emerald-subtle)',
              color: 'var(--color-emerald)',
              marginBottom: '14px',
              fontSize: '12px',
            }}
          >
            <CheckCircle2 size={14} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{successMsg}</span>
          </div>
        )}

        <div style={{ marginBottom: '14px' }}>
          <label className="kpi-label" style={{ display: 'block', marginBottom: '6px' }}>
            Email Address
          </label>
          <div style={{ position: 'relative' }}>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="developer@company.com"
              style={{ width: '100%', paddingLeft: '30px' }}
              autoComplete="email"
              autoFocus
            />
            <Mail size={14} color="var(--text-muted)" style={{ position: 'absolute', left: '9px', top: '10px' }} />
          </div>
        </div>

        <div style={{ marginBottom: '18px' }}>
          <label className="kpi-label" style={{ display: 'block', marginBottom: '6px' }}>
            Password
          </label>
          <div style={{ position: 'relative' }}>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={isRegisterTab ? 'At least 8 characters' : 'Enter password'}
              style={{ width: '100%', paddingLeft: '30px' }}
              autoComplete={isRegisterTab ? 'new-password' : 'current-password'}
            />
            <Lock size={14} color="var(--text-muted)" style={{ position: 'absolute', left: '9px', top: '10px' }} />
          </div>
          {isRegisterTab && (
            <span style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '4px', display: 'block' }}>
              Minimum length: 8 characters.
            </span>
          )}
        </div>

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '8px' }}>
          <button type="button" className="btn btn-secondary" onClick={onClose} disabled={loading}>
            Cancel
          </button>
          <button
            type="submit"
            className="btn btn-primary"
            disabled={loading || (rateLimitCountdown !== null && rateLimitCountdown > 0)}
          >
            {loading ? (isRegisterTab ? 'Registering...' : 'Signing In...') : isRegisterTab ? 'Create Account' : 'Sign In'}
          </button>
        </div>
      </form>
    </Modal>
  );
};

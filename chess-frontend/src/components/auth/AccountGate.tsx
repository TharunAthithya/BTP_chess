import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { authRequest, clearAccount, getToken, saveAccount, type Account } from '../../auth';
import './AccountGate.css';
import { PlayerWelcome } from './PlayerWelcome';

export function AccountGate({ children }: { children: ReactNode }) {
  const [account, setAccount] = useState<Account | null>(null);
  const [loading, setLoading] = useState(true);
  const [mode, setMode] = useState<'login' | 'signup'>('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [inviteCode, setInviteCode] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const usernameRef = useRef<HTMLInputElement>(null);
  const reopenRef = useRef<HTMLButtonElement>(null);
  const isSignup = mode === 'signup';

  useEffect(() => {
    const sync = () => {
      if (!getToken()) { setAccount(null); setLoading(false); return; }
      authRequest('me').then((user: Account) => {
        localStorage.setItem('aura_user_id', user.user_id);
        localStorage.setItem('aura_username', user.username);
        setAccount(user);
      }).catch(() => { clearAccount(); setAccount(null); }).finally(() => setLoading(false));
    };
    sync();
    window.addEventListener('aura:account-changed', sync);
    return () => window.removeEventListener('aura:account-changed', sync);
  }, []);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, [loading, account]);

  function openAuth(nextMode: 'login' | 'signup') {
    setMode(nextMode);
    setPassword('');
    setShowPassword(false);
    setError('');
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
    usernameRef.current?.focus();
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(''); setBusy(true);
    try {
      const user = await authRequest(mode, { username: username.trim(), password,
        ...(isSignup ? { invite_code: inviteCode.trim() } : {}) });
      saveAccount(user);
      setAccount(user);
      setMode('login');
      setPassword('');
      setInviteCode('');
      setShowPassword(false);
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Please retry.'); }
    finally { setBusy(false); }
  }

  if (loading) return <main className="auth-shell"><p role="status">Loading your account…</p></main>;
  if (account) return <PlayerWelcome key={account.user_id}>{children}</PlayerWelcome>;
  return (
    <main className="auth-shell">
      <section className="auth-entry" aria-label="Aura Chess AI">
        <button ref={reopenRef} className="auth-primary" onClick={() => openAuth('login')}>Sign in</button>
        <button className="auth-entry-signup" onClick={() => openAuth('signup')}>Create an account</button>
      </section>
      <dialog ref={dialogRef} className="auth-dialog" aria-labelledby="auth-title"
        onCancel={event => { if (busy) event.preventDefault(); }}
        onClose={() => {
          setPassword('');
          setShowPassword(false);
          setError('');
          reopenRef.current?.focus();
        }}>
        <div className="auth-card">
          <aside className="auth-art">
            <p className="auth-brand"><span aria-hidden="true">♞</span> Aura Chess AI</p>
            <p className="auth-headline">Make your<br />next move count.</p>
            <p className="auth-tagline">Train smarter with your AI chess coach.</p>
          </aside>
          <section className="auth-panel">
            <button type="button" className="auth-close" aria-label="Close account dialog"
              disabled={busy} onClick={() => dialogRef.current?.close()}>×</button>
            <header>
              <h1 id="auth-title">{isSignup ? 'Create an account' : 'Welcome back'}</h1>
              <p>{isSignup ? 'Create an account to save your chess progress.' : 'Sign in to continue your chess training.'}</p>
            </header>
            <form className="auth-form" onSubmit={submit} aria-busy={busy}>
              <div className="auth-field">
                <label htmlFor="auth-name">Username</label>
                <input ref={usernameRef} id="auth-name" autoComplete="username" value={username} minLength={3} maxLength={32}
                  placeholder={isSignup ? 'Choose a username' : 'Enter your username'}
                  pattern="[A-Za-z][A-Za-z0-9_]*" required readOnly={busy}
                  aria-describedby={isSignup ? 'auth-name-hint' : undefined}
                  onChange={event => setUsername(event.target.value)} />
                {isSignup && <small id="auth-name-hint">3–32 characters. Start with a letter and use letters, numbers, or underscores.</small>}
              </div>
              <div className="auth-field">
                <label htmlFor="auth-password">Password</label>
                <div className="auth-password">
                  <input id="auth-password" type={showPassword ? 'text' : 'password'}
                    autoComplete={isSignup ? 'new-password' : 'current-password'} placeholder="Enter your password"
                    value={password} minLength={10} maxLength={128} required readOnly={busy}
                    aria-describedby={isSignup ? 'auth-password-hint' : undefined}
                    onChange={event => setPassword(event.target.value)} />
                  <button type="button" className="auth-link" aria-controls="auth-password"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    onClick={() => setShowPassword(visible => !visible)}>{showPassword ? 'Hide' : 'Show'}</button>
                </div>
                {isSignup && <small id="auth-password-hint">Use at least 10 characters.</small>}
              </div>
              {isSignup && <div className="auth-field">
                <label htmlFor="auth-invite">Invitation code</label>
                <input id="auth-invite" value={inviteCode} maxLength={200} readOnly={busy}
                  placeholder="Code shared by your host" autoComplete="off"
                  onChange={event => setInviteCode(event.target.value)} />
              </div>}
              {error && <p className="auth-error" role="alert">{error}</p>}
              <button type="submit" className="auth-primary" disabled={busy}>
                {busy ? (isSignup ? 'Creating account…' : 'Signing in…') : (isSignup ? 'Create account' : 'Sign in')}
              </button>
            </form>
            <p className="auth-switch">
              {isSignup ? 'Already have an account?' : 'New to Aura Chess AI?'}
              <button type="button" className="auth-link" disabled={busy}
                onClick={() => openAuth(isSignup ? 'login' : 'signup')}>
                {isSignup ? 'Sign in' : 'Create an account'}
              </button>
            </p>
          </section>
        </div>
      </dialog>
    </main>
  );
}

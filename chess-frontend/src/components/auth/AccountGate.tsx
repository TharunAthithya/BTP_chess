import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { authRequest, clearAccount, getToken, saveAccount, type Account } from '../../auth';
import './AccountGate.css';
import { PlayerWelcome } from './PlayerWelcome';
import { RecoveryCode } from './RecoveryCode';

export function AccountGate({ children }: { children: ReactNode }) {
  const [account, setAccount] = useState<Account | null>(null);
  const [loading, setLoading] = useState(true);
  const [mode, setMode] = useState<'login' | 'signup' | 'reset'>('login');
  const [code, setCode] = useState('');
  const [fresh, setFresh] = useState<{ user: Account & { token: string }; code: string } | null>(null);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [inviteCode, setInviteCode] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const usernameRef = useRef<HTMLInputElement>(null);
  const reopenRef = useRef<HTMLButtonElement>(null);
  const isSignup = mode === 'signup', isReset = mode === 'reset';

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

  function openAuth(nextMode: 'login' | 'signup' | 'reset') {
    setMode(nextMode);
    setPassword('');
    setShowPassword(false);
    setError('');
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
    usernameRef.current?.focus();
  }

  function enter(user: Account & { token: string }) {
    saveAccount(user); setAccount(user); setFresh(null);
    setMode('login'); setPassword(''); setInviteCode(''); setCode(''); setShowPassword(false);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(''); setBusy(true);
    try {
      const user = await authRequest(mode, { username: username.trim(), password,
        ...(isSignup ? { invite_code: inviteCode.trim() } : {}), ...(isReset ? { code: code.trim() } : {}) });
      // A new code must be seen before the app opens; it cannot be shown again.
      if (user.recovery_code) setFresh({ user, code: user.recovery_code });
      else enter(user);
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
        onCancel={event => { if (busy || fresh) event.preventDefault(); }}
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
              disabled={busy || !!fresh} onClick={() => dialogRef.current?.close()}>×</button>
            {fresh ? <div className="auth-form">
              <header>
                <h1 id="auth-title">Save your recovery code</h1>
                <p>It is the only way back in if you forget your password. We show it once.</p>
              </header>
              <RecoveryCode code={fresh.code} />
              <button type="button" className="auth-primary" onClick={() => enter(fresh.user)}>I saved it</button>
            </div> : <>
            <header>
              <h1 id="auth-title">{isSignup ? 'Create an account' : isReset ? 'Reset your password' : 'Welcome back'}</h1>
              <p>{isSignup ? 'Create an account to save your chess progress.' : isReset ? 'Use the recovery code you saved.' : 'Sign in to continue your chess training.'}</p>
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
              {isReset && <div className="auth-field">
                <label htmlFor="auth-code">Recovery code</label>
                <input id="auth-code" value={code} minLength={10} maxLength={60} required readOnly={busy} autoComplete="off" spellCheck={false}
                  placeholder="XXXX-XXXX-XXXX-XXXX-XXXX" onChange={event => setCode(event.target.value)} />
              </div>}
              <div className="auth-field">
                <label htmlFor="auth-password">{isReset ? 'New password' : 'Password'}</label>
                <div className="auth-password">
                  <input id="auth-password" type={showPassword ? 'text' : 'password'}
                    autoComplete={isSignup || isReset ? 'new-password' : 'current-password'} placeholder="Enter your password"
                    value={password} minLength={10} maxLength={128} required readOnly={busy}
                    aria-describedby={isSignup || isReset ? 'auth-password-hint' : undefined}
                    onChange={event => setPassword(event.target.value)} />
                  <button type="button" className="auth-link" aria-controls="auth-password"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    onClick={() => setShowPassword(visible => !visible)}>{showPassword ? 'Hide' : 'Show'}</button>
                </div>
                {(isSignup || isReset) && <small id="auth-password-hint">Use at least 10 characters.</small>}
              </div>
              {isSignup && <div className="auth-field">
                <label htmlFor="auth-invite">Invitation code</label>
                <input id="auth-invite" value={inviteCode} maxLength={200} readOnly={busy}
                  placeholder="Code shared by your host" autoComplete="off"
                  onChange={event => setInviteCode(event.target.value)} />
              </div>}
              {error && <p className="auth-error" role="alert">{error}</p>}
              <button type="submit" className="auth-primary" disabled={busy}>
                {isReset ? (busy ? 'Saving…' : 'Set new password') : busy ? (isSignup ? 'Creating account…' : 'Signing in…') : (isSignup ? 'Create account' : 'Sign in')}
              </button>
            </form>
            {mode === 'login' && <p className="auth-switch"><button type="button" className="auth-link" disabled={busy} onClick={() => openAuth('reset')}>Forgot your password?</button></p>}
            <p className="auth-switch">
              {isSignup ? 'Already have an account?' : isReset ? 'Remembered it?' : 'New to Aura Chess AI?'}
              <button type="button" className="auth-link" disabled={busy}
                onClick={() => openAuth(mode === 'login' ? 'signup' : 'login')}>
                {mode !== 'login' ? 'Sign in' : 'Create an account'}
              </button>
            </p></>}
          </section>
        </div>
      </dialog>
    </main>
  );
}

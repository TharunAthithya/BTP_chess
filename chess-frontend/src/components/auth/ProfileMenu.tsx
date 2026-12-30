import { useEffect, useRef, useState } from 'react';
import { authRequest, clearAccount, getToken } from '../../auth';
import { API_BASE } from '../../services/api-config';
import './ProfileMenu.css';
import { RecoveryCode } from './RecoveryCode';

export function ProfileMenu() {
  const trigger = useRef<HTMLButtonElement>(null);
  const popover = useRef<HTMLDivElement>(null);
  const [busy, setBusy] = useState(false);
  const [owner, setOwner] = useState(false);
  const [asking, setAsking] = useState(false);
  const [password, setPassword] = useState('');
  const [code, setCode] = useState('');
  const [problem, setProblem] = useState('');
  const username = localStorage.getItem('aura_username') || 'Player';
  const initial = Array.from(username.trim())[0]?.toUpperCase() || 'P';

  useEffect(() => {
    let active = true;
    const checkOwner = () => {
      const token = getToken();
      if (!token) { setOwner(false); return; }
      fetch(`${API_BASE}/api/owner/eligibility`, {
        headers: { Authorization: `Bearer ${token}` },
      }).then(response => response.ok ? response.json() : { owner: false })
        .then(data => { if (active) setOwner(data.owner === true); })
        .catch(() => { if (active) setOwner(false); });
    };
    checkOwner();
    window.addEventListener('aura:account-changed', checkOwner);
    return () => { active = false; window.removeEventListener('aura:account-changed', checkOwner); };
  }, [username]);

  async function newCode() {
    setBusy(true); setProblem('');
    try { setCode((await authRequest('recovery-code', { password })).recovery_code); setPassword(''); }
    catch (cause) { setProblem(cause instanceof Error ? cause.message : 'Please try again.'); }
    finally { setBusy(false); }
  }

  async function logout() {
    setBusy(true);
    try {
      await authRequest('logout', {});
    } finally {
      clearAccount();
    }
  }

  return (
    <div className="account-menu">
      <button ref={trigger} className="account-avatar" popoverTarget="account-popover"
        aria-label={`Open account options for ${username}`} title={username}>
        {initial}
      </button>
      <div ref={popover} id="account-popover" popover="auto" className="account-popover"
        onToggle={event => {
          if (event.newState === 'closed') { trigger.current?.focus(); setAsking(false); setPassword(''); setCode(''); setProblem(''); }
        }}>
        <div className="account-identity">
          <span className="account-avatar account-avatar-small" aria-hidden="true">{initial}</span>
          <strong>{username}</strong>
        </div>
        <a href="#profile" onClick={() => popover.current?.hidePopover()}>My profile</a>
        {owner && <a href="#owner" onClick={() => popover.current?.hidePopover()}>Owner dashboard</a>}
        {!asking ? <button type="button" onClick={() => setAsking(true)}>Get a recovery code</button>
          : code ? <div className="account-recovery"><p>Save this code. We show it once.</p><RecoveryCode code={code} /></div>
          : <form className="account-recovery" onSubmit={event => { event.preventDefault(); void newCode(); }}>
            <label htmlFor="recovery-password">Your password</label>
            <input id="recovery-password" type="password" autoComplete="current-password" value={password} required autoFocus onChange={event => setPassword(event.target.value)} />
            <p>The new code replaces your old one.</p>
            {problem && <p role="alert">{problem}</p>}
            <button type="submit" disabled={busy || !password}>Show my code</button>
          </form>}
        <button type="button" disabled={busy} onClick={() => void logout()}>
          Log out
        </button>
      </div>
    </div>
  );
}

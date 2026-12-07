import { useRef, useState } from 'react';
import { authRequest, clearAccount } from '../../auth';
import './ProfileMenu.css';

export function ProfileMenu() {
  const trigger = useRef<HTMLButtonElement>(null);
  const popover = useRef<HTMLDivElement>(null);
  const [busy, setBusy] = useState(false);
  const username = localStorage.getItem('aura_username') || 'Player';
  const initial = Array.from(username.trim())[0]?.toUpperCase() || 'P';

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
          if (event.newState === 'closed') trigger.current?.focus();
        }}>
        <div className="account-identity">
          <span className="account-avatar account-avatar-small" aria-hidden="true">{initial}</span>
          <strong>{username}</strong>
        </div>
        <a href="#profile" onClick={() => popover.current?.hidePopover()}>My profile</a>
        <button type="button" disabled={busy} onClick={() => void logout()}>
          {busy ? 'Logging out…' : 'Log out'}
        </button>
      </div>
    </div>
  );
}

import { useEffect, useRef, useState } from 'react';
import { authRequest, clearAccount, getToken } from '../../auth';
import { API_BASE } from '../../services/api-config';
import './ProfileMenu.css';

export function ProfileMenu() {
  const trigger = useRef<HTMLButtonElement>(null);
  const popover = useRef<HTMLDivElement>(null);
  const [busy, setBusy] = useState(false);
  const [owner, setOwner] = useState(false);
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
        {owner && <a href="#owner" onClick={() => popover.current?.hidePopover()}>Owner dashboard</a>}
        <button type="button" disabled={busy} onClick={() => void logout()}>
          {busy ? 'Logging out…' : 'Log out'}
        </button>
      </div>
    </div>
  );
}

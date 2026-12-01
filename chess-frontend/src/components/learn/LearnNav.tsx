import { useEffect, useRef, useState } from 'react';

/** Site navigation in the Aura style, with the player switcher behind the profile button. */
export function LearnNav({ user, busy, onSwitchUser, active = 'learn' }: { user: string; busy: boolean; onSwitchUser: (name: string) => void; active?: 'learn' | 'improve' | 'profile' | 'lab' }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState(user);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => setName(user), [user]);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('mousedown', close); document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', esc); };
  }, [open]);
  return <header className="lx-nav">
    <a href="#" className="lx-brand">
      <svg width="16" height="20" viewBox="0 0 16 20" aria-hidden="true"><path d="M2 2v16M8 2v16M14 2v16" stroke="currentColor" strokeWidth="2" strokeLinecap="round" fill="none" /></svg>
      AURA CHESS
    </a>
    <nav className="lx-nav-pill" aria-label="Main">
      <a href="#play">PLAY</a><a href="#learn" aria-current={active === 'learn' ? 'page' : undefined}>LEARN</a>
      <a href="#improve" aria-current={active === 'improve' ? 'page' : undefined}>IMPROVE</a>
      <a href="#lab" aria-current={active === 'lab' ? 'page' : undefined}>DEV LAB</a>
    </nav>
    <div className="lx-profile" ref={box}>
      <button className={`lx-icon-btn${active === 'profile' ? ' is-on' : ''}`} aria-label={`Player: ${user}. Profile and player switch`} aria-expanded={open} onClick={() => setOpen(v => !v)}>
        <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6"><circle cx="12" cy="8" r="4" /><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" /></svg>
      </button>
      {open && <form className="lx-profile-pop" onSubmit={e => { e.preventDefault(); if (name.trim()) { onSwitchUser(name.trim()); setOpen(false); } }}>
        <a className="lx-btn lx-btn-white" href="#profile" onClick={() => setOpen(false)}>Open your profile</a>
        <label htmlFor="lx-player">Switch player</label>
        <input id="lx-player" value={name} maxLength={100} autoFocus onChange={e => setName(e.target.value)} />
        <button className="lx-btn lx-btn-light" disabled={busy || !name.trim() || name.trim() === user}>Load progress</button>
      </form>}
    </div>
  </header>;
}

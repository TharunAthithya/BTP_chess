import { ProfileMenu } from '../auth/ProfileMenu';

export function LearnNav({ active = 'learn' }: { user: string; busy: boolean; onSwitchUser?: (name: string) => void; active?: 'learn' | 'improve' | 'profile' | 'lab' }) {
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
    <ProfileMenu />
  </header>;
}

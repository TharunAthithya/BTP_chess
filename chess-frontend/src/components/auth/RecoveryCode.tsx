import { useState } from 'react';

/** The code is shown only once: Aura keeps just a scrambled copy. */
export function RecoveryCode({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);
  return <div className="recovery-code">
    <code>{code}</code>
    <button type="button" className="auth-link" onClick={() => {
      navigator.clipboard?.writeText(code).then(() => setCopied(true)).catch(() => setCopied(false));
    }}>{copied ? 'Copied' : 'Copy'}</button>
  </div>;
}

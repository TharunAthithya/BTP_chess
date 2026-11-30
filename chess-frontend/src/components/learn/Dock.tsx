import { useRef, type ReactNode } from 'react';

const MAX = 1.22;      // scale of the item directly under the cursor
const RADIUS = 140;    // px of influence either side of the cursor

/** A row of buttons that magnifies under the cursor, like the macOS / iPadOS dock. Layout never shifts. */
export function Dock({ className, label, children }: { className: string; label: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const items = () => Array.from(ref.current?.children ?? []) as HTMLElement[];
  function move(x: number) {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const box = ref.current!.getBoundingClientRect();
    const local = x - box.left;
    // offsetLeft/offsetWidth ignore transforms, so the maths stays stable while items grow.
    const els = items();
    const scales = els.map(el => {
      const d = Math.abs(local - (el.offsetLeft + el.offsetWidth / 2));
      const t = Math.max(0, 1 - d / RADIUS);
      return 1 + (MAX - 1) * (t * t * (3 - 2 * t));
    });
    const extra = els.map((el, i) => el.offsetWidth * (scales[i] - 1));
    const total = extra.reduce((a, b) => a + b, 0);
    let before = 0;
    els.forEach((el, i) => {
      const shift = before + extra[i] / 2 - total / 2;
      before += extra[i];
      el.style.transform = `translateX(${shift.toFixed(1)}px) scale(${scales[i].toFixed(3)})`;
      el.style.zIndex = scales[i] > 1.01 ? '1' : '';
    });
  }
  const reset = () => items().forEach(el => { el.style.transform = ''; el.style.zIndex = ''; });
  return <div ref={ref} role="group" aria-label={label} className={`lx-dock-row ${className}`}
    onPointerMove={e => { if (e.pointerType === 'mouse') move(e.clientX); }} onPointerLeave={reset}>{children}</div>;
}

import { forwardRef, useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import { RoundedBox } from '@react-three/drei';
import { boardTheme } from '../../theme';
import { useGameStore } from '../../store/gameStore';

const colors = boardTheme.clock;
const segments = ['abcdef', 'bc', 'abdeg', 'abcdg', 'bcfg', 'acdfg', 'acdefg', 'abc', 'abcdefg', 'abcdfg'];

// Geometry-drawn LCD digits stay available offline and never wait for a web font.
function drawDigits(ctx: CanvasRenderingContext2D, text: string, x: number, y: number) {
  for (const char of text) {
    if (char === ':') {
      ctx.fillRect(x + 6, y + 32, 8, 8);
      ctx.fillRect(x + 6, y + 75, 8, 8);
      x += 24;
      continue;
    }
    const bars: Record<string, number[]> = {
      a: [9, 0, 42, 8], b: [51, 9, 8, 43], c: [51, 61, 8, 43],
      d: [9, 105, 42, 8], e: [1, 61, 8, 43], f: [1, 9, 8, 43], g: [9, 53, 42, 8],
    };
    for (const name of segments[Number(char)] ?? '') {
      const [dx, dy, w, h] = bars[name];
      ctx.fillRect(x + dx, y + dy, w, h);
    }
    x += 69;
  }
}

function timeText(seconds: number) {
  const total = Math.ceil(Math.max(0, seconds));
  return `${Math.floor(total / 60).toString().padStart(2, '0')}:${(total % 60).toString().padStart(2, '0')}`;
}

export const ChessClock3D = forwardRef<THREE.Group, object>((_, ref) => {
  const rocker = useRef<THREE.Group>(null);
  const screen = useRef<THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>>(null);
  const lastPaint = useRef('');
  const display = useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 1024;
    canvas.height = 320;
    const texture = new THREE.CanvasTexture(canvas);
    texture.colorSpace = THREE.SRGBColorSpace;
    return { canvas, texture };
  }, []);
  useEffect(() => () => display.texture.dispose(), [display]);

  useFrame((_, delta) => {
    const state = useGameStore.getState();
    const running = state.matchActive && state.turnStartedAt !== null && (state.status === 'active' || state.status === 'check');
    const elapsed = running && state.turnStartedAt !== null ? Math.max(0, (Date.now() - state.turnStartedAt) / 1000) : 0;
    const white = Math.max(0, state.whiteTime - (state.currentTurn === 'w' ? elapsed : 0));
    const black = Math.max(0, state.blackTime - (state.currentTurn === 'b' ? elapsed : 0));
    const whiteText = timeText(white);
    const blackText = timeText(black);
    const paintKey = `${whiteText}|${blackText}|${running}|${state.currentTurn}|${state.increment}|${state.moveHistory.length}|${state.status}`;
    if (paintKey !== lastPaint.current) {
      const ctx = display.canvas.getContext('2d');
      if (ctx) {
        [whiteText, blackText].forEach((text, i) => {
          const active = running && state.currentTurn === (i === 0 ? 'w' : 'b');
          const x = i * 512;
          ctx.fillStyle = active ? colors.activeTimer : colors.inactiveTimer;
          ctx.fillRect(x, 0, 512, 320);
          ctx.fillStyle = colors.displayText;
          ctx.font = '600 27px Arial';
          ctx.textAlign = 'left';
          ctx.fillText(i === 0 ? 'WHITE' : 'BLACK', x + 30, 43);
          ctx.textAlign = 'right';
          ctx.fillText(`+${state.increment}s`, x + 482, 43);
          ctx.save();
          ctx.translate(x + 37, 82);
          ctx.scale(1.44, 1.32);
          drawDigits(ctx, text, 0, 0);
          ctx.restore();
          ctx.textAlign = 'left';
          ctx.font = '24px Arial';
          ctx.fillText(active ? '▶ RUNNING' : state.engineError ? 'PAUSED' : state.matchActive ? 'WAITING' : state.status === 'idle' ? 'READY' : 'STOPPED', x + 30, 290);
          ctx.textAlign = 'right';
          ctx.fillText(`MOVE ${Math.floor(state.moveHistory.length / 2) + 1}`, x + 482, 290);
        });
        ctx.fillStyle = colors.divider;
        ctx.fillRect(509, 12, 6, 296);
        if (screen.current?.material.map) screen.current.material.map.needsUpdate = true;
        lastPaint.current = paintKey;
      }
    }
    if (rocker.current) {
      // The player about to move has the raised paddle; completing a move depresses it.
      const target = state.matchConfig ? (state.currentTurn === 'w' ? -0.105 : 0.105) : 0;
      rocker.current.rotation.z = THREE.MathUtils.damp(rocker.current.rotation.z, target, 14, delta);
    }
  });

  return (
    <group ref={ref} position={[6.4, 0.3, -1.0]} rotation={[0, -Math.PI / 18, 0]} scale={1.25}>
      <RoundedBox args={[2.7, 0.28, 1.55]} radius={0.13} smoothness={6} position={[0, -0.08, 0]} castShadow receiveShadow>
        <meshStandardMaterial color={colors.body} roughness={0.85} />
      </RoundedBox>
      <RoundedBox args={[2.65, 0.82, 1.45]} radius={0.25} smoothness={8} position={[0, 0.30, -0.05]} castShadow receiveShadow>
        <meshStandardMaterial color={colors.bodyUpper} roughness={0.8} metalness={0.15} />
      </RoundedBox>
      {/* A shallow, upward-facing panel keeps every display layer ahead of the case. */}
      <group position={[0, 0.34, 0.90]} rotation={[-Math.PI / 5, 0, 0]}>
        <RoundedBox args={[2.35, 0.76, 0.10]} radius={0.065} smoothness={6}>
          <meshStandardMaterial color={colors.accent} metalness={0.8} roughness={0.3} />
        </RoundedBox>
        <mesh ref={screen} position={[0, 0, 0.056]}>
          <planeGeometry args={[2.23, 0.66]} />
          <meshBasicMaterial map={display.texture} toneMapped={false} />
        </mesh>
        <group position={[0, -0.48, 0.02]}>
          {[-0.66, -0.22, 0.22, 0.66].map(x => (
            <RoundedBox key={x} args={[0.23, 0.12, 0.07]} radius={0.035} smoothness={4} position={[x, 0, 0]} castShadow>
              <meshStandardMaterial color={colors.buttonSmall} roughness={0.5} />
            </RoundedBox>
          ))}
        </group>
      </group>
      <RoundedBox args={[2.25, 0.12, 0.77]} radius={0.055} smoothness={5} position={[0, 0.72, -0.17]}>
        <meshStandardMaterial color={colors.body} />
      </RoundedBox>
      <group ref={rocker} position={[0, 0.85, -0.17]}>
        <RoundedBox args={[2.15, 0.17, 0.70]} radius={0.08} smoothness={8} castShadow>
          <meshStandardMaterial color={colors.button} roughness={0.4} metalness={0.1} />
        </RoundedBox>
      </group>
    </group>
  );
});
ChessClock3D.displayName = 'ChessClock3D';

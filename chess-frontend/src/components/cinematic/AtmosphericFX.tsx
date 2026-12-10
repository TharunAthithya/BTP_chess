import React, { useRef, Component } from 'react';
import type { ReactNode } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { useCinematicStore } from '../../store/cinematicStore';
import { CinematicState } from '../../types/cinematic.types';
import { isStateAfter } from '../../animation/animationStates';

const COUNT = 80;

function buildPositions() {
  const arr = new Float32Array(COUNT * 3);
  for (let i = 0; i < COUNT; i++) {
    arr[i * 3]     = (Math.random() - 0.5) * 30;
    arr[i * 3 + 1] = Math.random() * 7;
    arr[i * 3 + 2] = (Math.random() - 0.5) * 16;
  }
  return arr;
}

const SPEEDS = Array.from({ length: COUNT }, () => 0.003 + Math.random() * 0.005);

function Particles() {
  const geomRef = useRef<THREE.BufferGeometry>(null!);
  const posArr = useRef(buildPositions());
  const state = useCinematicStore((s) => s.state);
  const active = isStateAfter(state, CinematicState.PLAY_CLICKED);

  useFrame(() => {
    if (!active || !geomRef.current) return;
    const p = posArr.current;
    for (let i = 0; i < COUNT; i++) {
      p[i * 3 + 1] += SPEEDS[i];
      if (p[i * 3 + 1] > 7) p[i * 3 + 1] = 0;
    }
    const attr = geomRef.current.getAttribute('position') as THREE.BufferAttribute;
    attr.array = p;
    attr.needsUpdate = true;
  });

  return (
    <points>
      <bufferGeometry ref={geomRef} onUpdate={(self) => self.computeBoundingSphere()}>
        <bufferAttribute
          attach="attributes-position"
          args={[posArr.current, 3]}
        />
      </bufferGeometry>
      <pointsMaterial color="#C4B49A" size={0.05} transparent opacity={0.4} depthWrite={false} sizeAttenuation />
    </points>
  );
}

// Error boundary to catch silent 3D crashes
class FXBoundary extends Component<{ children: ReactNode }, { ok: boolean }> {
  state = { ok: true };
  componentDidCatch() { this.setState({ ok: false }); }
  render() { return this.state.ok ? this.props.children : null; }
}

export const AtmosphericFX: React.FC = () => (
  <FXBoundary>
    <Particles />
  </FXBoundary>
);

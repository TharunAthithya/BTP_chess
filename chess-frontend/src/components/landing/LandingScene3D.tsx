import React, { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

// ── Knight material ───────────────────────────────────────────────────────────
const KNIGHT_MAT = new THREE.MeshStandardMaterial({
  color: '#2C2420',
  roughness: 0.28,
  metalness: 0.18,
});

function LandingKnight() {
  const groupRef = useRef<THREE.Group>(null!);

  useFrame(({ clock }) => {
    if (!groupRef.current) return;
    groupRef.current.rotation.y = Math.sin(clock.elapsedTime * 0.28) * 0.16;
    groupRef.current.position.y = Math.sin(clock.elapsedTime * 0.45) * 0.05;
  });

  return (
    <group ref={groupRef} scale={2.6}>
      {/* Base */}
      <mesh position={[0, 0.1, 0]} material={KNIGHT_MAT} castShadow receiveShadow>
        <cylinderGeometry args={[0.52, 0.58, 0.18, 20]} />
      </mesh>
      {/* Stem */}
      <mesh position={[0, 0.44, 0]} material={KNIGHT_MAT} castShadow>
        <cylinderGeometry args={[0.24, 0.36, 0.6, 14]} />
      </mesh>
      {/* Body */}
      <mesh position={[0.06, 0.88, 0.04]} rotation={[0.35, 0, 0.1]} material={KNIGHT_MAT} castShadow>
        <boxGeometry args={[0.38, 0.52, 0.26]} />
      </mesh>
      {/* Head */}
      <mesh position={[0.05, 1.18, 0.02]} rotation={[0.2, 0, 0.05]} material={KNIGHT_MAT} castShadow>
        <boxGeometry args={[0.28, 0.36, 0.22]} />
      </mesh>
      {/* Snout */}
      <mesh position={[0.05, 1.13, -0.2]} material={KNIGHT_MAT} castShadow>
        <boxGeometry args={[0.16, 0.18, 0.28]} />
      </mesh>
      {/* Mane detail */}
      <mesh position={[-0.08, 1.1, 0.1]} material={KNIGHT_MAT} castShadow>
        <cylinderGeometry args={[0.06, 0.1, 0.4, 8]} />
      </mesh>
    </group>
  );
}

// ── Landing Scene Group ───────────────────────────────────────────────────────
interface LandingScene3DProps {
  groupRef: React.RefObject<THREE.Group | null>;
}

export const LandingScene3D: React.FC<LandingScene3DProps> = ({ groupRef }) => {
  return (
    <group ref={groupRef}>
      <LandingKnight />

      {/* Ground */}
      <mesh position={[0, -0.38, 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[40, 40]} />
        <meshStandardMaterial color="#EDE8DC" roughness={0.9} />
      </mesh>

      {/* Lights for landing world */}
      <pointLight position={[2, 6, 3]} intensity={45} color="#FFF8F0" />
      <pointLight position={[-4, 3, 2]} intensity={22} color="#F0E8D8" />
    </group>
  );
};

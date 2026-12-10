import { forwardRef } from 'react';
import * as THREE from 'three';
import { boardTheme } from '../../theme';

export const ChessMat = forwardRef<THREE.Mesh>((_, ref) => {
  return (
    <mesh
      ref={ref}
      position={[0, -0.03, 0]}
      receiveShadow
    >
      {/* Initially at scale 0 — GSAP unrolls it */}
      <planeGeometry args={[8.6, 8.6]} />
      <meshStandardMaterial
        color={boardTheme.board.darkSquare}
        roughness={0.75}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
});

ChessMat.displayName = 'ChessMat';

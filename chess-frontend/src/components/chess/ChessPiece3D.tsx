import React, { forwardRef, useRef, useMemo, useLayoutEffect } from 'react';
import { useFrame } from '@react-three/fiber';
import { RoundedBox } from '@react-three/drei';
import * as THREE from 'three';
import type { PieceInfo } from '../../types/chess.types';
import { labelTo3D, getClosestSquare } from '../../chess/board';
import { boardTheme } from '../../theme';
import { playIllegalMoveSound } from '../../services/soundEffects';
import { useGameStore } from '../../store/gameStore';
import { usePlaySettings } from '../../store/playSettings';

// ── Material factory ──────────────────────────────────────────
function makeMat(color: string, sel: boolean): THREE.MeshPhysicalMaterial {
  const isWhite = color === boardTheme.pieces.whitePrimary || color === boardTheme.pieces.whiteSecondary;
  return new THREE.MeshPhysicalMaterial({
    color,
    roughness: isWhite ? boardTheme.pieces.whiteRoughness : boardTheme.pieces.blackRoughness,
    metalness: isWhite ? boardTheme.pieces.whiteMetalness : boardTheme.pieces.blackMetalness,
    clearcoat: isWhite ? 0.2 : 0.3,
    clearcoatRoughness: isWhite ? 0.3 : 0.2,
    ...(sel
      ? {
          emissive: new THREE.Color(boardTheme.gameState.selectedSquare),
          emissiveIntensity: boardTheme.gameState.selEmissiveIntensity,
        }
      : {}),
  });
}

// Stable module-level material cache
const matCache = new Map<string, THREE.MeshPhysicalMaterial>();
function getCachedMat(pieceColor: 'w' | 'b', selected: boolean) {
  const key = `${pieceColor}_${selected}`;
  if (!matCache.has(key)) {
    const color = selected
      ? pieceColor === 'w' ? boardTheme.pieces.whiteSecondary : boardTheme.pieces.blackSecondary
      : pieceColor === 'w' ? boardTheme.pieces.whitePrimary : boardTheme.pieces.blackPrimary;
    matCache.set(key, makeMat(color, selected));
  }
  return matCache.get(key)!;
}

// ── Lathe helper ──────────────────────────────────────────────
function lathePoints(pts: [number, number][]): THREE.Vector2[] {
  return pts.map(([r, y]) => new THREE.Vector2(r, y));
}

function generateSmoothProfile(points: [number, number][], resolution = 8): THREE.Vector2[] {
  const vectors = points.map(([r, y]) => new THREE.Vector2(r, y));
  const curve = new THREE.CatmullRomCurve3(
    vectors.map(v => new THREE.Vector3(v.x, v.y, 0)),
    false, 'chordal', 0.5
  );
  return curve.getPoints(points.length * resolution).map(v => new THREE.Vector2(v.x, v.y));
}

function pawnProfile(): THREE.Vector2[] {
  const base: [number, number][] = [
    [0.34, 0], [0.34, 0.08], [0.26, 0.12]
  ];
  const body = generateSmoothProfile([
    [0.26, 0.12], [0.17, 0.25], [0.12, 0.40], [0.16, 0.45]
  ]);
  const collar: [number, number][] = [
    [0.18, 0.48], [0.18, 0.51], [0.11, 0.54]
  ];
  const head = generateSmoothProfile([
    [0.11, 0.54], [0.17, 0.58], [0.22, 0.65], [0.22, 0.72], [0.17, 0.80], [0, 0.88]
  ]);
  return lathePoints(base).concat(body, lathePoints(collar), head);
}

function rookProfile(): THREE.Vector2[] {
  const base: [number, number][] = [
    [0.36, 0], [0.36, 0.10], [0.28, 0.15]
  ];
  const body = generateSmoothProfile([
    [0.28, 0.15], [0.24, 0.40], [0.23, 0.60]
  ]);
  const top: [number, number][] = [
    [0.25, 0.65], [0.32, 0.68], [0.32, 0.85], [0, 0.85]
  ];
  return lathePoints(base).concat(body, lathePoints(top));
}

function bishopProfile(): THREE.Vector2[] {
  const base: [number, number][] = [
    [0.35, 0], [0.35, 0.08], [0.25, 0.12]
  ];
  const body = generateSmoothProfile([
    [0.25, 0.12], [0.15, 0.35], [0.11, 0.50]
  ]);
  const collar: [number, number][] = [
    [0.16, 0.52], [0.16, 0.55], [0.08, 0.57]
  ];
  const mitre = generateSmoothProfile([
    [0.08, 0.57], [0.18, 0.62], [0.20, 0.72], [0.14, 0.85], [0.03, 0.96], [0, 0.98]
  ]);
  return lathePoints(base).concat(body, lathePoints(collar), mitre);
}

function queenProfile(): THREE.Vector2[] {
  const base: [number, number][] = [
    [0.38, 0], [0.38, 0.08], [0.28, 0.12]
  ];
  const body = generateSmoothProfile([
    [0.28, 0.12], [0.15, 0.40], [0.12, 0.60]
  ]);
  const collar: [number, number][] = [
    [0.18, 0.62], [0.18, 0.65], [0.10, 0.68], [0.16, 0.72]
  ];
  const crown = generateSmoothProfile([
    [0.16, 0.72], [0.25, 0.85], [0.24, 0.90], [0, 0.88]
  ]);
  return lathePoints(base).concat(body, lathePoints(collar), crown);
}

function kingProfile(): THREE.Vector2[] {
  const base: [number, number][] = [
    [0.40, 0], [0.40, 0.08], [0.30, 0.12]
  ];
  const body = generateSmoothProfile([
    [0.30, 0.12], [0.18, 0.45], [0.15, 0.70]
  ]);
  const collar: [number, number][] = [
    [0.22, 0.72], [0.22, 0.76], [0.14, 0.78]
  ];
  const crown = generateSmoothProfile([
    [0.14, 0.78], [0.25, 0.85], [0.25, 0.95], [0.20, 1.05], [0, 1.05]
  ]);
  return lathePoints(base).concat(body, lathePoints(collar), crown);
}

function knightProfile(): THREE.Vector2[] {
  const base: [number, number][] = [
    [0.36, 0], [0.36, 0.08], [0.26, 0.12]
  ];
  const body = generateSmoothProfile([
    [0.26, 0.12], [0.18, 0.25], [0.12, 0.35]
  ]);
  const collar: [number, number][] = [
    [0.12, 0.35], [0.10, 0.38], [0.0, 0.38]
  ];
  return lathePoints(base).concat(body, lathePoints(collar));
}

function getKnightShape(): THREE.Shape {
  const shape = new THREE.Shape();
  shape.moveTo(-0.17, 0.35);
  shape.bezierCurveTo(-0.23, 0.56, -0.22, 0.82, -0.08, 0.99);
  shape.lineTo(-0.08, 1.08);
  shape.lineTo(0.02, 1.02);
  shape.lineTo(0.09, 1.07);
  shape.lineTo(0.12, 0.96);
  shape.bezierCurveTo(0.2, 0.91, 0.22, 0.84, 0.33, 0.78);
  shape.lineTo(0.31, 0.68);
  shape.quadraticCurveTo(0.23, 0.65, 0.16, 0.73);
  shape.quadraticCurveTo(0.11, 0.72, 0.08, 0.69);
  shape.bezierCurveTo(0.06, 0.54, 0.21, 0.47, 0.2, 0.35);
  shape.closePath();
  return shape;
}

const SEGS = 64;

function LatheBody({ points, mat }: { points: THREE.Vector2[]; mat: THREE.Material }) {
  const geom = useMemo(() => new THREE.LatheGeometry(points, SEGS), [points]);
  return (
    <mesh geometry={geom} material={mat} castShadow receiveShadow />
  );
}

function Pawn({ mat }: { mat: THREE.Material }) {
  const pts = useMemo(pawnProfile, []);
  return <LatheBody points={pts} mat={mat} />;
}

function Rook({ mat }: { mat: THREE.Material }) {
  const pts = useMemo(rookProfile, []);
  return (
    <>
      <LatheBody points={pts} mat={mat} />
      {Array.from({length:6},(_,i)=>i*Math.PI/3).map((angle, i) => (
        <RoundedBox key={i} args={[.13,.12,.13]} radius={.012} smoothness={3} position={[Math.sin(angle)*.255, .91, Math.cos(angle)*.255]} rotation={[0,angle,0]} material={mat} castShadow receiveShadow />
      ))}
    </>
  );
}

function Bishop({ mat }: { mat: THREE.Material }) {
  const pts = useMemo(bishopProfile, []);
  return (
    <group rotation={[0, Math.PI / 4, 0]}>
      <LatheBody points={pts} mat={mat} />
      <mesh position={[-0.03, 0.75, 0]} rotation={[0, 0, -Math.PI / 6]} castShadow>
        <boxGeometry args={[0.18, 0.015, 0.25]} />
        <meshBasicMaterial color="#0B0B0B" />
      </mesh>
      <mesh position={[0, 1.02, 0]} material={mat} castShadow>
        <sphereGeometry args={[0.065, 16, 16]} />
      </mesh>
    </group>
  );
}

function Queen({ mat }: { mat: THREE.Material }) {
  const pts = useMemo(queenProfile, []);
  return (
    <>
      <LatheBody points={pts} mat={mat} />
      {[0, 72, 144, 216, 288].map((deg, i) => {
        const rad = (deg * Math.PI) / 180;
        return (
          <mesh
            key={i}
            position={[Math.sin(rad) * 0.19, 1.02, Math.cos(rad) * 0.19]}
            material={mat}
            castShadow
          >
            <sphereGeometry args={[0.065, 12, 12]} />
          </mesh>
        );
      })}
    </>
  );
}

function King({ mat }: { mat: THREE.Material }) {
  const pts = useMemo(kingProfile, []);
  return (
    <>
      <LatheBody points={pts} mat={mat} />
      <RoundedBox args={[.065,.25,.065]} radius={.012} smoothness={3} position={[0,1.14,0]} material={mat} castShadow />
      <RoundedBox args={[.2,.065,.065]} radius={.012} smoothness={3} position={[0,1.19,0]} material={mat} castShadow />
    </>
  );
}

function Knight({ mat }: { mat: THREE.Material }) {
  const pts = useMemo(knightProfile, []);
  const extrudeSettings = useMemo(() => ({
    depth: 0.18,
    bevelEnabled: true,
    bevelSegments: 8,
    steps: 2,
    bevelSize: 0.045,
    bevelThickness: 0.045,
    curveSegments: 24,
  }), []);
  const shape = useMemo(getKnightShape, []);

  return (
    <group rotation={[0, -Math.PI / 8, 0]}>
      <LatheBody points={pts} mat={mat} />
      <mesh position={[0, 0, -0.09]} material={mat} castShadow receiveShadow>
        <extrudeGeometry args={[shape, extrudeSettings]} />
      </mesh>
      {[-.139,.139].map(z=><mesh key={z} position={[.105,.88,z]}><sphereGeometry args={[.017,16,16]}/><meshStandardMaterial color="#211910" roughness={.3}/></mesh>)}
      {Array.from({length:7},(_,i)=><mesh key={i} position={[-.17+i*.01,.53+i*.055,0]} material={mat} castShadow><sphereGeometry args={[.048,16,12]}/></mesh>)}
    </group>
  );
}

function PieceBody({ type, mat }: { type: PieceInfo['type']; mat: THREE.Material }) {
  switch (type) {
    case 'p': return <Pawn mat={mat} />;
    case 'r': return <Rook mat={mat} />;
    case 'n': return <Knight mat={mat} />;
    case 'b': return <Bishop mat={mat} />;
    case 'q': return <Queen mat={mat} />;
    case 'k': return <King mat={mat} />;
  }
}

// ── ChessPiece3D ──────────────────────────────────────────────
interface ChessPiece3DProps {
  piece: PieceInfo;
  isSelected?: boolean;
  isLegalTarget?: boolean;
  isLastMove?: boolean;
  onClick?: (square: string) => void;
  interactive?: boolean;
  playerColor?: 'w' | 'b';
  playerTurn?: boolean;
  // Reference to the rotating board group — needed for correct worldToLocal during drag
  boardRotGroupRef?: React.RefObject<THREE.Group | null>;
}

// Reusable intersection target
const _hitPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.05);
const _worldIntersect = new THREE.Vector3();
const _localIntersect = new THREE.Vector3();

export const ChessPiece3D = forwardRef<THREE.Group, ChessPiece3DProps>(
  ({ piece, isSelected = false, onClick, interactive = false, boardRotGroupRef, playerColor, playerTurn }, ref) => {
    const pos = labelTo3D(piece.square, 0);
    const initialPosition = useRef<[number,number,number]>([pos.x,.055,pos.z]);
    const innerRef = useRef<THREE.Group>(null!);
    // R3F reapplies JSX props when keyed siblings are reordered. Position must
    // have one owner: initialize once, then let the cinematic/frame loop own it.
    useLayoutEffect(() => {
      innerRef.current.position.set(...initialPosition.current);
    }, []);
    
    // Drag state
    const [isDragging, setIsDragging] = React.useState(false);
    const dragVisualPos = useRef(new THREE.Vector3(pos.x, 0, pos.z));
    const dropTarget = useRef<string | null>(null);
    const capturedPointerId = useRef<number | null>(null);

    const matchConfig = useGameStore(s => s.matchConfig);
    const currentTurn = useGameStore(s => s.currentTurn);
    const aiThinking = useGameStore(s => s.aiThinking);
    const matchActive = useGameStore(s => s.matchActive);
    const promotionMove = useGameStore(s => s.promotionMove);
    const viewIndex = useGameStore(s => s.viewIndex);
    const premoves = usePlaySettings(s => s.premove);

    // Guard: piece is draggable only iff it is the player's piece AND it is player's turn,
    // or Aura is thinking and the player may choose a pre-move
    const isDraggable = interactive && (playerColor
      ? piece.color === playerColor && !!playerTurn
      : matchActive && !promotionMove && viewIndex === null && !!matchConfig && piece.color === matchConfig.actualPlayerColor
        && (aiThinking ? premoves : currentTurn === matchConfig.actualPlayerColor));

    useFrame(({ clock }, delta) => {
      if (!innerRef.current) return;
      if (!interactive && !playerColor) return;
      const target = labelTo3D(piece.square, 0); // logical position
      if (isDragging) {
        // Float the piece under the cursor
        innerRef.current.position.lerp(
          new THREE.Vector3(dragVisualPos.current.x, 0.6, dragVisualPos.current.z),
          1 - Math.exp(-24 * delta)
        );
      } else {
        // Bob when selected
        const targetY = isSelected
          ? 0.09 + Math.sin(clock.elapsedTime * 2.8) * 0.028
          : .055;
        const distance = Math.hypot(innerRef.current.position.x-target.x, innerRef.current.position.z-target.z);
        innerRef.current.position.x = THREE.MathUtils.damp(innerRef.current.position.x, target.x, 9, delta);
        innerRef.current.position.y = THREE.MathUtils.damp(innerRef.current.position.y, targetY + Math.min(.22,distance*.18), 12, delta);
        innerRef.current.position.z = THREE.MathUtils.damp(innerRef.current.position.z, target.z, 9, delta);
      }
    });

    const mat = getCachedMat(piece.color, isSelected);

    return (
      <group
        ref={(el) => {
          innerRef.current = el!;
          if (typeof ref === 'function') ref(el);
          else if (ref) (ref as React.MutableRefObject<THREE.Group | null>).current = el;
        }}
        name={`piece-${piece.id}`}
        scale={[1, 1.14, 1]}
        onClick={interactive ? (e) => {
          // Selection happens on pointer-down. Do not let the synthetic click hit the board again.
          e.stopPropagation();
          if (!isDraggable) onClick?.(piece.square);
        } : undefined}
        onPointerDown={isDraggable ? (e) => {
          e.stopPropagation();
          if (e.button !== 0) return;
          // Register the piece selection immediately (for click-to-move too)
          if (!isSelected) onClick?.(piece.square);
          setIsDragging(true);
          capturedPointerId.current = e.pointerId;
          (e.target as Element).setPointerCapture(e.pointerId);
          dragVisualPos.current.set(pos.x, 0, pos.z);
          dropTarget.current = piece.square;
        } : undefined}

        onPointerMove={isDragging ? (e) => {
          e.stopPropagation();
          // Intersect with a horizontal plane at board height
          if (e.ray.intersectPlane(_hitPlane, _worldIntersect)) {
            // CRITICAL: Convert world intersection → rotating board's local space
            // boardRotGroupRef is the group that rotates 180° for Black.
            // All square positions are defined in this local space.
            const rotGroup = boardRotGroupRef?.current;
            if (rotGroup) {
              _localIntersect.copy(_worldIntersect);
              rotGroup.worldToLocal(_localIntersect);
            } else {
              _localIntersect.copy(_worldIntersect);
            }
            dragVisualPos.current.set(_localIntersect.x, 0, _localIntersect.z);
            const sq = getClosestSquare({ x: _localIntersect.x, z: _localIntersect.z });
            dropTarget.current = sq;
          }
        } : undefined}

        onPointerUp={isDragging ? (e) => {
          e.stopPropagation();
          setIsDragging(false);
          if (capturedPointerId.current !== null) {
            (e.target as Element).releasePointerCapture(capturedPointerId.current);
            capturedPointerId.current = null;
          }
          const target = dropTarget.current;
          // Commit only legal drops. Every other drop leaves the logical square
          // untouched, so the render loop smoothly returns the piece home.
          if (target && target !== piece.square) {
            const game = useGameStore.getState();
            if (!playerColor && game.aiThinking) {
              // Dropping on one of your own pieces is allowed: it is how you plan to take back.
              game.addPremove(piece.square, target);
            } else if (playerColor || game.engine.legalMovesFrom(piece.square).includes(target)) {
              onClick?.(target);
            } else {
              game.clearSelection();
              playIllegalMoveSound();
            }
          } else if (!target) {
            playIllegalMoveSound();
          }
          dropTarget.current = null;
          document.body.style.cursor = 'default';
        } : undefined}

        onPointerOver={isDraggable
          ? () => { document.body.style.cursor = isDragging ? 'grabbing' : 'grab'; }
          : undefined}
        onPointerCancel={() => {
          setIsDragging(false);
          capturedPointerId.current = null;
          dropTarget.current = null;
          document.body.style.cursor = 'default';
          playIllegalMoveSound();
        }}
        onPointerOut={isDraggable
          ? () => { if (!isDragging) document.body.style.cursor = 'default'; }
          : undefined}
      >
        <group rotation={[0,piece.color === 'b' ? Math.PI : 0,0]} scale={[1,piece.type === 'p' ? .9 : piece.type === 'k' ? 1.16 : piece.type === 'q' ? 1.18 : 1.08,1]}>
          <PieceBody type={piece.type} mat={mat} />
        </group>
        {/* Turned collars and weighted foot give the set a carved Staunton silhouette. */}
        {[.025,.07,.115].map((y,i)=><mesh key={y} position={[0,y,0]} rotation={[Math.PI/2,0,0]} material={mat} castShadow>
          <torusGeometry args={[(piece.type==='k'?.37:piece.type==='q'?.35:.32)-i*.017,.017,10,64]}/>
        </mesh>)}

        {/* Selection ring */}
        {isSelected && (
          <mesh position={[0, 0.015, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[0.32, 0.40, 32]} />
            <meshBasicMaterial
              color={boardTheme.gameState.selectedSquare}
              transparent
              opacity={0.85}
              side={THREE.DoubleSide}
              depthWrite={false}
            />
          </mesh>
        )}
      </group>
    );
  }
);

ChessPiece3D.displayName = 'ChessPiece3D';

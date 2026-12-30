import React from 'react';
import * as THREE from 'three';
import { RoundedBox } from '@react-three/drei';
import { boardTheme } from '../../theme';
import { squareTo3D } from '../../chess/board';
import { useGameStore } from '../../store/gameStore';

// ── Square materials — built from theme ───────────────────────
// Local procedural grain: no network textures, so the playable board works offline.
function woodGrain() {
  const size = 128;
  const pixels = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const grain = Math.sin(x * .19 + Math.sin(y * .018) * 2) * 4 + Math.sin(x * 1.7 + y * .012) * 2;
    const value = Math.round(237 + grain);
    const i = (y * size + x) * 4;
    pixels[i] = pixels[i + 1] = pixels[i + 2] = value; pixels[i + 3] = 255;
  }
  const texture = new THREE.DataTexture(pixels, size, size);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.magFilter = THREE.LinearFilter;
  texture.needsUpdate = true;
  return texture;
}
const GRAIN = woodGrain();
const LIGHT_MAT = new THREE.MeshStandardMaterial({
  color: boardTheme.board.lightSquare,
  map: GRAIN,
  bumpMap: GRAIN,
  bumpScale: .012,
  roughness: 0.40,
  metalness: 0.04,
});
const DARK_MAT = new THREE.MeshStandardMaterial({
  color: boardTheme.board.darkSquare,
  map: GRAIN,
  bumpMap: GRAIN,
  bumpScale: .016,
  roughness: 0.65,
  metalness: 0.02,
});
const SEL_MAT = new THREE.MeshStandardMaterial({
  color: boardTheme.gameState.selectedSquare,
  roughness: 0.3,
  emissive: new THREE.Color(boardTheme.gameState.selectedSquare),
  emissiveIntensity: boardTheme.gameState.selEmissiveIntensity,
});
const LEGAL_MAT = new THREE.MeshStandardMaterial({
  color: boardTheme.gameState.legalMove,
  roughness: 0.5,
  transparent: true,
  opacity: 0.75,
});
const LAST_MAT = new THREE.MeshStandardMaterial({
  color: boardTheme.gameState.lastMove,
  roughness: 0.5,
  transparent: true,
  opacity: 0.6,
});
// Moves chosen in advance; cool blue so it never looks like a played move
const PREMOVE_MAT = new THREE.MeshStandardMaterial({ color: '#4f7f9e', roughness: 0.5 });
// Check highlight — vivid red tint
const CHECK_MAT = new THREE.MeshStandardMaterial({
  color: '#cc2222',
  roughness: 0.3,
  emissive: new THREE.Color('#cc2222'),
  emissiveIntensity: 0.35,
  transparent: true,
  opacity: 0.85,
});
// Frame materials
const FRAME_OUTER_MAT = new THREE.MeshStandardMaterial({
  color: boardTheme.board.border,
  map: GRAIN,
  roughness: 0.45,
  metalness: 0.10,
});
const FRAME_INNER_MAT = new THREE.MeshStandardMaterial({
  color: boardTheme.board.innerFrame,
  roughness: 0.55,
  metalness: 0.08,
});

// Real, single-sided surface ink: obeys depth, lighting and the panel hinges.
function FrameCoordinate({ text, x, z, flipped = false }: { text: string; x: number; z: number; flipped?: boolean }) {
  const texture = React.useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 128;
    const ctx = canvas.getContext('2d')!;
    ctx.fillStyle = '#ddbd83';
    ctx.font = '600 86px Georgia, serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, 64, 67);
    const map = new THREE.CanvasTexture(canvas);
    map.colorSpace = THREE.SRGBColorSpace;
    return map;
  }, [text]);
  React.useEffect(() => () => texture.dispose(), [texture]);
  return <mesh name={`coordinate-${text}`} position={[x, .048, z]}
    rotation={[-Math.PI / 2, 0, flipped ? Math.PI : 0]} raycast={() => {}}>
    <planeGeometry args={[.25, .25]} />
    <meshStandardMaterial map={texture} transparent alphaTest={.08} roughness={.85}
      depthWrite={false} side={THREE.FrontSide} polygonOffset polygonOffsetFactor={-1} />
  </mesh>;
}

interface ChessBoard3DProps {
  folding?: boolean;
  checkSquare?: string | null;
  interactive?: boolean;
  selectedSquare?: string | null;
  legalTargets?: string[];
  lastMove?: { from: string; to: string } | null;
  premoves?: { from: string; to: string }[];
  onSquareClick?: (square: string) => void;
  /** Draw a–h / 1–8 on the frame (Play setting). */
  showCoordinates?: boolean;
}

export const ChessBoard3D: React.FC<ChessBoard3DProps> = ({
  folding = false,
  checkSquare,
  interactive = false,
  selectedSquare,
  legalTargets = [],
  lastMove,
  premoves = [],
  onSquareClick,
  showCoordinates = true,
}) => {
  const [annotatedSquares, setAnnotatedSquares] = React.useState<Set<string>>(new Set());

  // Get engine reference for check detection
  const engine = useGameStore(s => s.engine);
  const status = useGameStore(s => s.status);
  const currentTurn = useGameStore(s => s.currentTurn);
  const viewIndex = useGameStore(s => s.viewIndex);

  // Find the checked king's square when in check/checkmate
  const checkedKingSquare = React.useMemo(() => {
    // While replaying an earlier position the live check marker would be wrong.
    if (viewIndex !== null || (status !== 'check' && status !== 'checkmate')) return null;
    const pieces = engine.getBoardPieces();
    const king = pieces.find(p => p.type === 'k' && p.color === currentTurn);
    return king?.square ?? null;
  }, [status, currentTurn, engine, viewIndex]);

  const squares: React.ReactNode[][] = [[], [], []];
  const edges = [-4.55, -2.275, 2.275, 4.55];
  const SQUARE_H = 0.10;
  const SQUARE_S = 0.995;

  const handleRightClick = (e: any, label: string) => {
    e.stopPropagation();
    setAnnotatedSquares(prev => {
      const newSet = new Set(prev);
      if (newSet.has(label)) newSet.delete(label);
      else newSet.add(label);
      return newSet;
    });
  };

  const handleLeftClick = (e: any, label: string) => {
    e.stopPropagation();
    if (annotatedSquares.size > 0) setAnnotatedSquares(new Set());
    if (interactive && onSquareClick) onSquareClick(label);
  };

  for (let rank = 0; rank < 8; rank++) {
    for (let file = 0; file < 8; file++) {
      const isLight = (file + rank) % 2 === 1;
      const label = `${'abcdefgh'[file]}${rank + 1}`;
      const { x, z } = squareTo3D(file, rank);

      const isSelected  = selectedSquare === label;
      const isLegal     = legalTargets.includes(label);
      const isLastFrom  = lastMove?.from === label;
      const isLastTo    = lastMove?.to === label;
      const isChecked   = (checkSquare === undefined ? checkedKingSquare : checkSquare) === label;

      let mat: THREE.Material = isLight ? LIGHT_MAT : DARK_MAT;
      if (isChecked)                     mat = CHECK_MAT;
      else if (isSelected)               mat = SEL_MAT;
      else if (premoves.some(m => m.from === label || m.to === label)) mat = PREMOVE_MAT;
      else if (isLegal)                  mat = LEGAL_MAT;
      else if (isLastFrom || isLastTo)   mat = LAST_MAT;

      for (let panel = 0; panel < 3; panel++) {
      const left = Math.max(x - SQUARE_S / 2, edges[panel] + .003);
      const right = Math.min(x + SQUARE_S / 2, edges[panel + 1] - .003);
      if (right <= left) continue;
      squares[panel].push(
        <mesh
          key={label}
          position={[(left + right) / 2, 0, z]}
          material={mat}
          receiveShadow castShadow
          onClick={(e) => handleLeftClick(e, label)}
          onContextMenu={(e) => handleRightClick(e, label)}
          onPointerOver={interactive && onSquareClick
            ? () => { document.body.style.cursor = 'pointer'; }
            : undefined}
          onPointerOut={interactive && onSquareClick
            ? () => { document.body.style.cursor = 'default'; }
            : undefined}
        >
          <boxGeometry args={[right - left, SQUARE_H, SQUARE_S]} />
        </mesh>
      );
      }
    }
  }

  const BOARD_W = 8.0;
  const FRAME_THICK = 0.55;
  const OUTER_W = BOARD_W + FRAME_THICK * 2;

  return (
    <group>
      {squares.map((cells, i) => {
        const pivot = i === 0 ? edges[1] : i === 2 ? edges[2] : 0;
        const center = (edges[i] + edges[i + 1]) / 2;
        const width = edges[i + 1] - edges[i] - .006;
        return <group key={i} name={i === 0 ? 'board-wing-left' : i === 2 ? 'board-wing-right' : 'board-center'}
          position={[pivot, .075, 0]} rotation={[0, 0, folding ? (i === 0 ? -Math.PI : i === 2 ? Math.PI : 0) : 0]}>
          <group position={[-pivot, -.075, 0]}>
            <RoundedBox args={[width,.3,OUTER_W]} radius={.025} smoothness={3} position={[center,-.105,0]} material={FRAME_OUTER_MAT} castShadow receiveShadow />
            <mesh position={[center, .025, 0]} material={FRAME_INNER_MAT} castShadow receiveShadow><boxGeometry args={[width, .035, 8.16]} /></mesh>
            {[-4.16, 4.16].map(z => <mesh key={z} position={[center,.052,z]} castShadow><boxGeometry args={[width,.012,.022]} /><meshStandardMaterial color="#b88b47" metalness={.7} roughness={.35}/></mesh>)}
            {cells}
            {showCoordinates && 'abcdefgh'.split('').map((file, index) => {
              const x = index - 3.5;
              return x > edges[i] && x < edges[i + 1] ? <React.Fragment key={`file-${file}`}>
                <FrameCoordinate text={file} x={x} z={4.36} />
                <FrameCoordinate text={file} x={x} z={-4.36} flipped />
              </React.Fragment> : null;
            })}
            {showCoordinates && i !== 1 && Array.from({ length: 8 }, (_, rank) =>
              <FrameCoordinate key={`rank-${rank}`} text={String(rank + 1)}
                x={i === 0 ? -4.36 : 4.36} z={3.5 - rank} flipped={i === 2} />)}
          </group>
        </group>;
      })}
      {[-2.275, 2.275].flatMap(x => [-4.32, 4.32].map(z => <mesh key={`${x}-${z}`} position={[x,.075,z]} rotation={[Math.PI/2,0,0]} castShadow><cylinderGeometry args={[.025,.025,.25,16]}/><meshStandardMaterial color="#ad8247" metalness={.8} roughness={.3}/></mesh>))}

      {/* ── Legal move dots */}
      {interactive && legalTargets.map((label) => {
        const file = 'abcdefgh'.indexOf(label[0]);
        const rank = parseInt(label[1]) - 1;
        const { x, z } = squareTo3D(file, rank);
        return (
          <mesh
            key={`dot-${label}`}
            position={[x, 0.065, z]}
            rotation={[-Math.PI / 2, 0, 0]}
            onClick={onSquareClick
              ? (e) => { e.stopPropagation(); onSquareClick(label); }
              : undefined}
          >
            <circleGeometry args={[0.16, 24]} />
            <meshBasicMaterial
              color={boardTheme.gameState.captureIndicator}
              transparent
              opacity={0.65}
              depthWrite={false}
            />
          </mesh>
        );
      })}

      {/* ── Annotated Squares (right-click) ── */}
      {Array.from(annotatedSquares).map((label) => {
        const file = 'abcdefgh'.indexOf(label[0]);
        const rank = parseInt(label[1]) - 1;
        const { x, z } = squareTo3D(file, rank);
        return (
          <mesh
            key={`anno-${label}`}
            position={[x, 0.055, z]}
            rotation={[-Math.PI / 2, 0, 0]}
          >
            <planeGeometry args={[0.96, 0.96]} />
            <meshBasicMaterial
              color="#d34d4d"
              transparent
              opacity={0.5}
              depthWrite={false}
            />
          </mesh>
        );
      })}
    </group>
  );
};

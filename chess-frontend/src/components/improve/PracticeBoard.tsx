import { useMemo, useRef, useLayoutEffect, type ReactNode } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { OrbitControls, ContactShadows, Line, Html } from '@react-three/drei';
import * as THREE from 'three';
import { GameState } from '../../chess/gameState';
import { ChessBoard3D } from '../chess/ChessBoard3D';
import { ChessPiece3D } from '../chess/ChessPiece3D';
import { labelTo3D } from '../../chess/board';
import { ChessMat } from '../chess/ChessMat';
import { boardTheme } from '../../theme';

interface Props { fen: string; color: 'w' | 'b'; selected: string | null; targets: string[]; disabled?: boolean;
  teachingView?: boolean;
  /** 'studio' stages the board on the same table, mat and lighting as the Play page (no clock). */
  environment?: 'plain' | 'studio';
  rings?: string[]; arrows?: string[][]; marker?: string; previewMove?: { from: string; to: string };
  origins?: Record<string, string>;
  lastMove?: { from: string; to: string }; onSquare: (square: string) => void; }
function Motion({ square, children }: { square: string; children: ReactNode }) {
  const ref = useRef<THREE.Group>(null);
  const previous = useRef(square);
  useLayoutEffect(() => {
    const old = labelTo3D(previous.current), next = labelTo3D(square);
    if (ref.current && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) ref.current.position.set(old.x-next.x, 0, old.z-next.z);
    previous.current = square;
  }, [square]);
  useFrame((_, dt) => { ref.current?.position.multiplyScalar(Math.exp(-8 * dt)); });
  return <group ref={ref}>{children}</group>;
}
function StudioTable() {
  const L = boardTheme.specificLighting;
  return <>
    <mesh position={[0, -0.28, 0]} receiveShadow castShadow><boxGeometry args={[17, 0.4, 12]} /><meshStandardMaterial color={boardTheme.environment.tableColor} roughness={0.7} metalness={0.04} /></mesh>
    <group rotation={[-Math.PI / 2, 0, 0]}><ChessMat /></group>
    <spotLight position={L.BOARD_SPOT_POSITION} intensity={L.BOARD_SPOT_INTENSITY} color={L.BOARD_SPOT_COLOR} angle={Math.PI / 4} penumbra={0.6} castShadow />
    <pointLight position={L.BACKFILL_POS} intensity={L.BACKFILL_INT} color={L.BACKFILL_COL} />
    <spotLight position={L.RIM_POS} intensity={L.RIM_INT} color={L.RIM_COL} angle={Math.PI / 3} penumbra={0.8} distance={25} />
    <pointLight position={L.SUBTLE_FILL_POS} intensity={L.SUBTLE_FILL_INT} color={L.SUBTLE_FILL_COL} />
  </>;
}
function BoardScene({ fen, color, selected, targets, disabled, lastMove, onSquare, rings = [], arrows = [], marker, previewMove, origins = {}, environment = 'plain' }: Props) {
  const board = useMemo(() => new GameState(fen), [fen]);
  const group = useRef<THREE.Group>(null);
  const pieces = board.getBoardPieces();
  const king = board.isCheck ? pieces.find(p => p.type === 'k' && p.color === board.turn)?.square : null;
  return <>
    <ambientLight intensity={environment === 'studio' ? .6 : 1.1} color="#fff7e9" />
    <directionalLight position={[4, 10, 6]} intensity={environment === 'studio' ? 1.8 : 3} castShadow shadow-mapSize={[2048, 2048]} shadow-camera-left={-7} shadow-camera-right={7} shadow-camera-top={7} shadow-camera-bottom={-7} shadow-bias={-.0003} />
    <directionalLight position={[-5, 5, -4]} intensity={1.5} color="#d2dbe7" />
    {environment === 'studio' ? <StudioTable /> : <mesh position={[0, -.26, 0]} receiveShadow><boxGeometry args={[11, .25, 11]} /><meshStandardMaterial color="#5e4633" roughness={.8} /></mesh>}
    <group ref={group} rotation={[0, color === 'b' ? Math.PI : 0, 0]}>
      <ChessBoard3D interactive={!disabled} selectedSquare={selected} legalTargets={targets} lastMove={lastMove} onSquareClick={onSquare} checkSquare={king ?? null} />
      {pieces.map(piece => <Motion key={`${piece.color}${piece.type}_${origins[piece.square] || (previewMove?.to === piece.square ? previewMove.from : piece.square)}`} square={piece.square}><ChessPiece3D piece={piece} isSelected={selected === piece.square} interactive={!disabled}
        playerColor={color} playerTurn={board.turn === color} onClick={onSquare} boardRotGroupRef={group} /></Motion>)}
      {[...new Set([...rings, ...(marker ? [marker] : [])])].map(square => {
        const point = labelTo3D(square, .08);
        return <mesh key={`guide-${square}`} position={[point.x, point.y, point.z]} rotation={[-Math.PI/2, 0, 0]} raycast={() => {}}>
          <ringGeometry args={[.36, .44, 48]} /><meshBasicMaterial color={square === marker ? '#d78b4c' : '#dfba78'} transparent opacity={.9} depthWrite={false} />
        </mesh>;
      })}
      {arrows.map(([from, to], i) => {
        const a = labelTo3D(from, .18), b = labelTo3D(to, .18);
        return <Line key={i} points={[[a.x,a.y,a.z],[b.x,b.y,b.z]]} color="#dfba78" lineWidth={2} dashed dashSize={.15} gapSize={.1} raycast={() => {}} />;
      })}
      {marker && (() => { const p = labelTo3D(marker, 1.4); return <Html position={[p.x,p.y,p.z]} center style={{pointerEvents:'none'}}><span className="coach-square-label">{marker} · reflection →</span></Html>; })()}
    </group>
    <ContactShadows position={[0, -.4, 0]} opacity={.35} scale={15} blur={2.5} far={5} />
    <OrbitControls makeDefault enablePan={false} enableZoom={environment !== 'studio'} enableRotate={environment !== 'studio'} minDistance={10} maxDistance={19} minPolarAngle={.2} maxPolarAngle={1.1} mouseButtons={{ LEFT: -1 as THREE.MOUSE, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.ROTATE }} />
  </>;
}
export function PracticeBoard(props: Props) {
  return <div className="improve-board" aria-label={`Interactive chessboard. Playing ${props.color === 'w' ? 'White' : 'Black'}. Click a piece and a legal square, or drag it.`}>
    <Canvas shadows dpr={[1, 1.5]} camera={{ position: props.environment === 'studio' ? [0, 11.4, 7.6] : props.teachingView ? [0, 13, 8] : [0, 10, 10], fov: props.environment === 'studio' ? 44 : 48 }} gl={{ antialias: true }}><BoardScene {...props} /></Canvas>
  </div>;
}

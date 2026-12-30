import React, { forwardRef, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import { ChessMat } from './ChessMat';
import { ChessBoard3D } from './ChessBoard3D';
import { ChessPiece3D } from './ChessPiece3D';
import { ChessClock3D } from './ChessClock3D';
import { useChessGame } from '../../hooks/useChessGame';
import { useCinematicStore } from '../../store/cinematicStore';
import { CinematicState } from '../../types/cinematic.types';
import { isStateAfter } from '../../animation/animationStates';
import { STARTING_PIECES } from '../../chess/pieces';
import type { PieceInfo } from '../../types/chess.types';
import { boardTheme } from '../../theme';
import { useGameStore } from '../../store/gameStore';
import { usePlaySettings } from '../../store/playSettings';

interface ChessEnvironmentProps {
  matRef: React.RefObject<THREE.Mesh | null>;
  pieceRefsMap: React.MutableRefObject<Map<string, THREE.Group>>;
}

export const ChessEnvironment = forwardRef<THREE.Group, ChessEnvironmentProps>(
  ({ matRef, pieceRefsMap }, ref) => {
    const state = useCinematicStore((s) => s.state);
    const { isInteractive, selectedSquare, legalTargets: rawTargets, lastMove: rawLastMove, handleSquareClick, pieces } = useChessGame();
    const { legalMoves: showLegal, lastMove: showLastMove, coordinates } = usePlaySettings();
    // Settings only change what is drawn; the rules still use the full legal-move list.
    const legalTargets = showLegal ? rawTargets : [];
    const lastMove = showLastMove ? rawLastMove : null;
    
    const matchConfig = useGameStore(s => s.matchConfig);
    const premoves = useGameStore(s => s.premoves);
    const isBlackPerspective = matchConfig?.actualPlayerColor === 'b';

    const boardVisible  = isStateAfter(state, CinematicState.WORLD_TRANSITION);
    const piecesVisible = isStateAfter(state, CinematicState.PIECES_APPEARING);

    const displayPieces: PieceInfo[] = [...(isInteractive ? pieces : STARTING_PIECES)]
      .sort((a, b) => a.id.localeCompare(b.id));

    // This ref is passed down to pieces for coordinate mapping during drag
    const boardRotGroupRef = useRef<THREE.Group>(null);

    useFrame((_state, delta) => {
      if (boardRotGroupRef.current) {
        const targetRot = isBlackPerspective ? Math.PI : 0;
        boardRotGroupRef.current.rotation.y = THREE.MathUtils.lerp(
          boardRotGroupRef.current.rotation.y,
          targetRot,
          delta * 3
        );
      }
    });

    return (
      <group ref={ref} position={[36, 0, 0]}>

        {/* ── Table ── */}
        <mesh position={[0, -0.28, 0]} receiveShadow castShadow>
          <boxGeometry args={[17, 0.40, 12]} />
          <meshStandardMaterial color={boardTheme.environment.tableColor} roughness={0.7} metalness={0.04} />
        </mesh>
        
        {/* Table legs */}
        {([ [-6, -3.0, -5], [6, -3.0, -5], [-6, -3.0, 5], [6, -3.0, 5] ] as [number,number,number][]).map(([x,y,z], i) => (
          <mesh key={i} position={[x, y, z]}>
            <cylinderGeometry args={[0.20, 0.26, 5.5, 14]} />
            <meshStandardMaterial color={boardTheme.environment.tableSecondary} roughness={0.8} />
          </mesh>
        ))}

        {/* ── Chess Mat ── */}
        <group rotation={[-Math.PI / 2, 0, 0]}>
          <ChessMat ref={matRef} />
        </group>

        {/* ── Rotating Board and Pieces Context ── */}
        {/* boardRotGroupRef is passed to pieces so they can convert world→local during drag */}
        <group ref={boardRotGroupRef}>
          {/* ── Board ── */}
          <group visible={boardVisible}>
            <ChessBoard3D
              folding={!isInteractive}
              interactive={isInteractive}
              selectedSquare={selectedSquare}
              legalTargets={legalTargets}
              lastMove={lastMove}
              premoves={premoves}
              onSquareClick={isInteractive ? handleSquareClick : undefined}
              showCoordinates={coordinates}
            />
          </group>

          {/* ── Pieces ── */}
          <group visible={piecesVisible}>
            {displayPieces.map((piece) => (
              <ChessPiece3D
                key={piece.id}
                piece={piece}
                ref={(el) => {
                  if (el) pieceRefsMap.current.set(piece.id, el);
                  else pieceRefsMap.current.delete(piece.id);
                }}
                isSelected={selectedSquare === piece.square}
                isLegalTarget={legalTargets.includes(piece.square)}
                isLastMove={lastMove?.from === piece.square || lastMove?.to === piece.square}
                onClick={handleSquareClick}
                interactive={isInteractive}
                boardRotGroupRef={boardRotGroupRef}
              />
            ))}
          </group>
        </group>

        {/* ── Chess Clock (deliberately NOT inside the rotating group) ── */}
        <group name="clock-reveal" visible={piecesVisible}>
          <ChessClock3D />
        </group>

        {/* ── Lighting ── */}
        <spotLight
          position={boardTheme.specificLighting.BOARD_SPOT_POSITION}
          intensity={boardTheme.specificLighting.BOARD_SPOT_INTENSITY}
          color={boardTheme.specificLighting.BOARD_SPOT_COLOR}
          angle={Math.PI / 4}
          penumbra={0.6}
          castShadow
        />
        <pointLight
          position={boardTheme.specificLighting.BACKFILL_POS}
          intensity={boardTheme.specificLighting.BACKFILL_INT}
          color={boardTheme.specificLighting.BACKFILL_COL}
        />
        <spotLight
          position={boardTheme.specificLighting.RIM_POS}
          intensity={boardTheme.specificLighting.RIM_INT}
          color={boardTheme.specificLighting.RIM_COL}
          angle={Math.PI / 3}
          penumbra={0.8}
          distance={25}
          castShadow 
        />
        <pointLight
          position={boardTheme.specificLighting.SUBTLE_FILL_POS}
          intensity={boardTheme.specificLighting.SUBTLE_FILL_INT}
          color={boardTheme.specificLighting.SUBTLE_FILL_COL}
        />
      </group>
    );
  }
);

ChessEnvironment.displayName = 'ChessEnvironment';

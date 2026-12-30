import { flushSync } from 'react-dom';
import './route-transitions.css';
import React, { useRef, Suspense, Component, useMemo } from 'react';
import type { ReactNode } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';

import { LandingPage } from './components/landing/LandingPage';
import { ChessEnvironment } from './components/chess/ChessEnvironment';
import { GameControls } from './components/ui/GameControls';
import { useCinematicSequence } from './hooks/useCinematicSequence';
import { useCinematicStore } from './store/cinematicStore';
import { CinematicState } from './types/cinematic.types';
import { boardTheme } from './theme';
import { useGameStore } from './store/gameStore';
import { DevLab } from './components/lab/DevLab';
import { ProfilePage } from './components/profile/ProfilePage';
import { usePlaySettings } from './store/playSettings';
import { ImprovePage } from './components/improve/ImprovePage';
import { LearnPage } from './components/learn/LearnPage';
import { AccountGate } from './components/auth/AccountGate';
import { OwnerPage } from './components/owner/OwnerPage';

// ─── Error Boundary ───────────────────────────────────────────
class ErrBound extends Component<{ children: ReactNode }, { err: string | null }> {
  state = { err: null };
  static getDerivedStateFromError(e: Error) { return { err: e.message }; }
  render() {
    if (this.state.err) {
      return (
        <div style={{ padding: '3rem', fontFamily: 'monospace', background: '#0B0B0B', color: '#C56B45' }}>
          <h2 style={{ color: '#C56B45' }}>Render Error — open DevTools console for details</h2>
          <pre style={{ marginTop: '1rem', whiteSpace: 'pre-wrap', fontSize: '0.75rem', color: '#A7A198' }}>
            {this.state.err}
          </pre>
        </div>
      );
    }
    return this.props.children;
  }
}

// ─── Atmospheric dust particles ───────────────────────────────
const PARTICLE_COUNT = 120;
function DustParticles() {
  const posArr = useMemo(() => {
    const arr = new Float32Array(PARTICLE_COUNT * 3);
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      arr[i * 3]     = (Math.random() - 0.5) * 40;
      arr[i * 3 + 1] = Math.random() * 12;
      arr[i * 3 + 2] = (Math.random() - 0.5) * 20;
    }
    return arr;
  }, []);
  const speeds = useMemo(() => Array.from({ length: PARTICLE_COUNT }, () => 0.004 + Math.random() * 0.006), []);
  const gRef = useRef<THREE.BufferGeometry>(null!);

  useFrame(() => {
    if (!gRef.current) return;
    const attr = gRef.current.getAttribute('position') as THREE.BufferAttribute;
    const arr = attr.array as Float32Array;
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      arr[i * 3 + 1] += speeds[i];
      if (arr[i * 3 + 1] > 12) arr[i * 3 + 1] = 0;
    }
    attr.needsUpdate = true;
  });

  return (
    <points>
      <bufferGeometry ref={gRef}>
        <bufferAttribute args={[posArr, 3]} attach="attributes-position" />
      </bufferGeometry>
      <pointsMaterial color="#FFE8C0" size={0.065} transparent opacity={0.45} depthWrite={false} sizeAttenuation />
    </points>
  );
}

// ─── Landing world (empty placeholder to move the scene) ──────
function LandingWorld({ groupRef }: { groupRef: React.MutableRefObject<THREE.Group | null> }) {
  return (
    <group ref={groupRef}>
      <DustParticles />
    </group>
  );
}

// ─── Camera view setting (angled table or top-down) ───────────
/** Eases the seated camera between the intro's angled view and a top-down view, only while playing. */
function PlayCameraView() {
  const view = usePlaySettings(s => s.view);
  const playing = useCinematicStore(s => s.state === CinematicState.PLAYING);
  const camera = useThree(s => s.camera);
  useFrame((_, dt) => {
    if (!playing) return;
    const seated = boardTheme.camera.SEATED_POSITION;
    const target = view === 'top' ? { y: 13, z: 0.6, rx: -1.52 } : { y: seated[1], z: seated[2], rx: boardTheme.camera.SEATED_ROTATION_X };
    const dy = target.y - camera.position.y, dz = target.z - camera.position.z, dr = target.rx - camera.rotation.x;
    if (Math.abs(dy) + Math.abs(dz) + Math.abs(dr) < 1e-3) return;
    const k = 1 - Math.exp(-5 * dt);
    camera.position.y += dy * k; camera.position.z += dz * k; camera.rotation.x += dr * k;
  });
  return null;
}

// ─── Full 3-D scene ───────────────────────────────────────────
interface SceneProps {
  landingRef: React.MutableRefObject<THREE.Group | null>;
  chessRef:   React.MutableRefObject<THREE.Group | null>;
  matRef:     React.MutableRefObject<THREE.Mesh  | null>;
  pieceMap:   React.MutableRefObject<Map<string, THREE.Group>>;
}
function Scene({ landingRef, chessRef, matRef, pieceMap }: SceneProps) {
  const playing = useCinematicStore(s => s.state === CinematicState.PLAYING);
  useFrame(({camera,size}) => {
    // On an upright phone the board fills the width (the table clock moves to the status line)
    // and sits in the top half, so panels fit below it.
    const phone = playing && size.width <= 900 && size.height > size.width;
    const zoom = Math.min(1, (size.width / size.height) / (phone ? 1.05 : 1.55));
    if (camera.zoom !== zoom) { camera.zoom = zoom; camera.updateProjectionMatrix(); }
    const lift = phone ? Math.round(size.height * .13) : 0;
    const perspective = camera as THREE.PerspectiveCamera, view = perspective.view;
    if (lift && !(view?.enabled && view.offsetY === lift && view.fullWidth === size.width)) perspective.setViewOffset(size.width, size.height, -Math.round(size.width * .09), lift, size.width, size.height);
    else if (!lift && view?.enabled) perspective.clearViewOffset();
  });
  return (
    <>
      <PlayCameraView />
      {/* Global ambient */}
      <ambientLight intensity={boardTheme.environment.ambientIntensity} color={boardTheme.environment.ambientLight} />
      {/* Global key */}
      <directionalLight
        position={boardTheme.specificLighting.KEY_LIGHT_POSITION}
        intensity={boardTheme.environment.keyLightIntensity}
        color={boardTheme.environment.keyLight}
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-camera-near={0.5}
        shadow-camera-far={80}
        shadow-camera-left={-14}
        shadow-camera-right={14}
        shadow-camera-top={14}
        shadow-camera-bottom={-14}
        shadow-bias={-.00015}
        shadow-normalBias={.025}
        shadow-radius={3}
      />
      <LandingWorld groupRef={landingRef} />
      <ChessEnvironment ref={chessRef} matRef={matRef} pieceRefsMap={pieceMap} />
    </>
  );
}

// ─── App ──────────────────────────────────────────────────────
function PlayExperience() {
  const landingRef = useRef<THREE.Group>(null);
  const chessRef   = useRef<THREE.Group>(null);
  const camRef     = useRef<THREE.PerspectiveCamera>(null);
  const matRef     = useRef<THREE.Mesh>(null);
  const pieceMap   = useRef<Map<string, THREE.Group>>(new Map());

  const state   = useCinematicStore((s) => s.state);
  const playing = state === CinematicState.PLAYING;

  React.useEffect(() => {
    // Expiration is independent of WebGL rendering; moves also check before committing.
    const timer = window.setInterval(() => useGameStore.getState().handleTimeout(), 100);
    return () => window.clearInterval(timer);
  }, [playing]);

  const { startSequence, isInCinematic } = useCinematicSequence({
    landingGroupRef: landingRef,
    chessGroupRef:   chessRef,
    cameraRef:       camRef,
    pieceRefsMap:    pieceMap,
    matRef,
  });

  return (
    <ErrBound>
      <div className={`app-container${isInCinematic ? ' cinematic-locked' : ''}`}>

        {/* ── Background layer ──────────────────────────────── */}
        <div 
          className="landing-background" 
          style={{
            transform: state === CinematicState.LANDING ? 'translateX(0)' : 'translateX(-100vw)',
            transition: 'transform 1.8s cubic-bezier(0.45, 0, 0.55, 1)'
          }}
        />

        {/* ── 3-D layer ─────────────────────────────────────── */}
        <div className="canvas-container">
          <Canvas
            shadows
            dpr={[1, 1.5]}
            gl={{ antialias: true, alpha: true, toneMapping: THREE.ACESFilmicToneMapping }}
            camera={{
              position: boardTheme.camera.INITIAL_POSITION,
              fov: boardTheme.camera.INITIAL_FOV,
              near: 0.1,
              far: 300,
            }}
            onCreated={({ camera, gl }) => {
              camRef.current = camera as THREE.PerspectiveCamera;
              gl.setClearColor(0x000000, 0);   // Important: Transparent to show background image
            }}
          >
            <Suspense fallback={null}>
              <Scene
                landingRef={landingRef}
                chessRef={chessRef}
                matRef={matRef}
                pieceMap={pieceMap}
              />
            </Suspense>
          </Canvas>
        </div>

        {/* ── HTML UI layer ─────────────────────────────────── */}
        <div className="ui-layer">
          <LandingPage onPlay={startSequence} />
          {playing && <GameControls />}
        </div>

      </div>
    </ErrBound>
  );
}

export default function App() {
  const [route, setRoute] = React.useState(window.location.hash);
  React.useEffect(() => {
    let transition: ViewTransition | undefined;
    const update = () => {
      const nextRoute = window.location.hash;
      transition?.skipTransition();
      if (!document.startViewTransition || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        setRoute(nextRoute);
        return;
      }
      transition = document.startViewTransition(() => {
        flushSync(() => setRoute(nextRoute));
      });
      void transition.ready.catch(() => {});
      void transition.finished.catch(() => {});
    };
    window.addEventListener('hashchange', update);
    return () => { window.removeEventListener('hashchange', update); transition?.skipTransition(); };
  }, []);
  return <AccountGate><ErrBound>
    {route === '#owner' ? <OwnerPage /> : route === '#learn' ? <LearnPage /> : route === '#lab' || route === '#mentor' ? <DevLab /> : route === '#profile' ? <ProfilePage /> : route === '#improve' ? <ImprovePage /> : <PlayExperience />}
  </ErrBound></AccountGate>;
}

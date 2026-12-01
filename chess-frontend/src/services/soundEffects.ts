import type { GameStatus } from '../types/chess.types';
import { usePlaySettings } from '../store/playSettings';

const soundOn = () => usePlaySettings.getState().sound;
const moveSoundsOn = () => soundOn() && usePlaySettings.getState().moveSounds;

let audioContext: AudioContext | null = null;

function context() {
  if (typeof window === 'undefined') return null;
  const Audio = window.AudioContext || (window as typeof window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Audio) return null;
  try { audioContext ??= new Audio(); } catch { return null; }
  if (audioContext.state === 'suspended') void audioContext.resume().catch(() => {});
  return audioContext;
}

function tone(frequency: number, duration: number, volume: number, type: OscillatorType = 'sine', delay = 0) {
  if (!soundOn()) return;
  const ctx = context();
  if (!ctx) return;
  const start = ctx.currentTime + delay;
  const oscillator = ctx.createOscillator();
  const gain = ctx.createGain();
  oscillator.type = type;
  oscillator.frequency.setValueAtTime(frequency, start);
  gain.gain.setValueAtTime(0.001, start);
  gain.gain.exponentialRampToValueAtTime(volume, start + 0.012);
  gain.gain.exponentialRampToValueAtTime(0.001, start + duration);
  oscillator.connect(gain);
  gain.connect(ctx.destination);
  oscillator.start(start);
  oscillator.stop(start + duration + 0.02);
}

export function primeAudio() {
  void context()?.resume().catch(() => {});
}

let unfolding: AudioBufferSourceNode | null = null;
export function stopBoardUnfoldSound() {
  unfolding?.stop();
  unfolding = null;
}

export function playBoardUnfoldSound(duration = 2.1) {
  if (!soundOn()) return;
  const ctx = context();
  if (!ctx) return;
  stopBoardUnfoldSound();
  // Low-level friction follows hinge speed; short, inharmonic resonances model
  // the two wooden panels settling. No sustained note or electronic sweep.
  const buffer = ctx.createBuffer(2, Math.ceil(ctx.sampleRate * (duration + .28)), ctx.sampleRate);
  let seed = 7813;
  for (let channel = 0; channel < 2; channel++) {
    const samples = buffer.getChannelData(channel);
    let low = 0;
    let softer = 0;
    for (let i = 0; i < samples.length; i++) {
      const t = i / ctx.sampleRate;
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      const noise = seed / 2147483648 - 1;
      low += .09 * (noise - low);
      softer += .018 * (low - softer);
      const progress = Math.min(1, t / duration);
      const friction = Math.sin(Math.PI * progress) ** 2 * (low - softer) * .10;
      const contactTime = t - (duration - .025 + channel * .018);
      let contact = 0;
      if (contactTime >= 0) {
        const attack = Math.min(1, contactTime / .003);
        contact = attack * (
          Math.sin(2 * Math.PI * 123 * contactTime) * Math.exp(-contactTime * 34) * .12 +
          Math.sin(2 * Math.PI * 287 * contactTime) * Math.exp(-contactTime * 53) * .04 +
          low * Math.exp(-contactTime * 85) * .18);
      }
      samples[i] = friction + contact;
    }
  }
  const source = ctx.createBufferSource();
  source.buffer = buffer;
  source.connect(ctx.destination);
  source.onended = () => { source.disconnect(); if (unfolding === source) unfolding = null; };
  unfolding = source;
  source.start();
}

export function playMoveSound() {
  if (!moveSoundsOn()) return;
  tone(175, 0.075, 0.14, 'triangle');
}

export function playCaptureSound() {
  if (!moveSoundsOn()) return;
  tone(105, 0.14, 0.22, 'sine');
  tone(62, 0.16, 0.13, 'triangle', 0.015);
}

export function playCheckSound() {
  if (!moveSoundsOn()) return;
  tone(523.25, 0.28, 0.12, 'sine');
  tone(659.25, 0.28, 0.10, 'sine', 0.035);
}

export function playGameEndSound() {
  tone(392, 0.7, 0.11, 'sine');
  tone(493.88, 0.7, 0.10, 'sine', 0.06);
  tone(587.33, 0.75, 0.10, 'sine', 0.12);
}

export function playIllegalMoveSound() {
  tone(130, 0.12, 0.09, 'sawtooth');
  tone(98, 0.12, 0.07, 'sawtooth', 0.07);
}

export function playMoveOutcome(move: { captured?: string }, status: GameStatus) {
  if (status === 'checkmate' || status === 'stalemate' || status === 'draw' || status === 'timeout' || status === 'resigned') playGameEndSound();
  else if (status === 'check') playCheckSound();
  else if (move.captured) playCaptureSound();
  else playMoveSound();
}

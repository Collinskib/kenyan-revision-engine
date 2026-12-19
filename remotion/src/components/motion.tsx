import type React from "react";
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/**
 * Spring entrance progress (0..1) starting at `delaySec` — use for key definitions,
 * answer cards, characters, diagrams. Not for every element: that creates visual noise.
 */
export const useSpringIn = (delaySec = 0, config?: { damping?: number; stiffness?: number; mass?: number }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({
    frame: frame - Math.round(delaySec * fps),
    fps,
    config: { damping: config?.damping ?? 14, stiffness: config?.stiffness ?? 120, mass: config?.mass ?? 0.8 },
  });
};

/** Entrance style: fade + rise. Pair with useSpringIn. */
export const riseIn = (progress: number, distance = 70): React.CSSProperties => ({
  opacity: progress,
  transform: `translateY(${(1 - progress) * distance}px)`,
});

/** Entrance style: fade + scale pop. */
export const popIn = (progress: number, fromScale = 0.82): React.CSSProperties => ({
  opacity: progress,
  transform: `scale(${fromScale + progress * (1 - fromScale)})`,
});

/**
 * Slow camera push toward content over a scene — a static diagram with a carefully
 * controlled camera beats the same diagram frozen. zoom from `from` to `to` over durationSec.
 */
export const cameraPush = (
  frame: number,
  fps: number,
  startSec: number,
  durationSec: number,
  from = 1,
  to = 1.06,
): number => {
  return interpolate(frame, [startSec * fps, (startSec + durationSec) * fps], [from, to], {
    ...clamp,
    easing: Easing.bezier(0.25, 0.1, 0.25, 1),
  });
};

/** Gentle continuous drift so static compositions never feel frozen. */
export const slowDrift = (frame: number, amplitude = 6, periodFrames = 240): number => {
  return Math.sin((frame / periodFrames) * Math.PI * 2) * amplitude;
};

/** Pulsing highlight opacity for drawing the eye to a term the narration just mentioned. */
export const highlightPulse = (frame: number, fps: number, speed = 1.6): number => {
  return 0.55 + 0.45 * Math.sin((frame / fps) * Math.PI * speed);
};

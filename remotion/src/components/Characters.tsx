import type React from "react";
import { Img, staticFile, useCurrentFrame } from "remotion";

export const speakerColors: Record<string, string> = {
  mama_soil: "#d89a53",
  professor_worm: "#ef7d94",
  kuku: "#f5d35b",
  beka: "#5ccf85",
  turtle: "#8bc34a",
  lion: "#f0a030",
  goat: "#c9a86a",
  rabbit: "#b8b0a8",
  owl: "#a084ca",
  chick: "#f7d354",
};

export const speakerLabels: Record<string, string> = {
  mama_soil: "MAMA SOIL",
  professor_worm: "PROFESSOR WORM",
  kuku: "KUKU",
  beka: "BEKA",
  turtle: "MWALIMU TURTLE",
  lion: "MWALIMU SIMBA",
  goat: "MBUZI",
  rabbit: "SUNGURA",
  owl: "MWALIMU BUNDI",
  chick: "KIFARANGA",
};

type TimedLine = { speaker: string; start: number; end: number };

export const isTalking = (speaker: string, seconds: number, lines: readonly TimedLine[]) =>
  lines.some((line) => line.speaker === speaker && seconds >= line.start && seconds <= line.end);

/**
 * Character sprite with mouth-flap while its lines play, occasional blink otherwise.
 * Expects sprite files in public/characters following the validation naming:
 * `<name>-<variant>.png`, kuku uses `kuku-body-<variant>.png` plus kuku-wing.png overlay.
 */
export const CharacterSprite: React.FC<{
  readonly character: string;
  readonly seconds: number;
  readonly lines: readonly TimedLine[];
  readonly x: number;
  readonly y: number;
  readonly scale?: number;
  readonly width?: number;
  readonly height?: number;
  readonly flip?: boolean;
  readonly opacity?: number;
  readonly zIndex?: number;
}> = ({ character, seconds, lines, x, y, scale = 1, width = 300, height = 300, flip = false, opacity = 1, zIndex = 10 }) => {
  const frame = useCurrentFrame();
  const talking = isTalking(character, seconds, lines);
  const mouthOpen = talking && frame % 9 < 5;
  const blink = !talking && (frame + character.length * 7) % 112 < 5;
  const variant = mouthOpen ? "talk" : blink ? "blink" : "neutral";
  const imageName = character === "kuku" ? `kuku-body-${variant}` : `${character}-${variant}`;
  // idle motion so characters never feel frozen — three independent layers, each
  // phase-offset per character so the cast doesn't move in lockstep:
  // bob scales with character size (a fixed 3px is imperceptible on a shrunk sprite),
  // breathing scale and a gentle rotation sway read at ANY size, which is what keeps
  // a small edge-parked listener visibly alive
  const phase = character.length * 11;
  const bob = Math.sin((frame + phase) / 16) * (4 + scale * 5);
  const breathe = 1 + Math.sin((frame + phase) / 26) * 0.012;
  const sway = Math.sin((frame + phase) / 34) * 1.4;
  // talking pulse — visible speech animation for EVERY character, including the
  // SVG-forged ones whose small faces make mouth overlays subtle at render size
  const talkPulse = talking ? 1 + Math.abs(Math.sin(frame / 4.5)) * 0.045 : 1;

  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        top: 0,
        width,
        height,
        translate: `${x}px ${y + bob}px`,
        scale: `${scale * talkPulse * breathe} ${scale * talkPulse * breathe}`,
        rotate: `${sway}deg`,
        transformOrigin: "50% 100%",
        opacity,
        zIndex,
      }}
    >
      <div
        style={{
          position: "absolute",
          left: width * 0.18,
          bottom: -4,
          width: width * 0.64,
          height: 24,
          borderRadius: "50%",
          background: "rgba(0,0,0,0.28)",
          filter: "blur(3px)",
        }}
      />
      {character === "kuku" ? (
        <Img
          src={staticFile("characters/kuku-wing.png")}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "contain",
            position: "absolute",
            inset: 0,
            zIndex: 3,
            rotate: `${talking ? Math.sin(frame / 5) * 8 : 0}deg`,
            transformOrigin: "148px 145px",
          }}
        />
      ) : null}
      <Img
        src={staticFile(`characters/${imageName}.png`)}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "contain",
          transform: flip ? "scaleX(-1)" : undefined,
          position: "relative",
          zIndex: 2,
        }}
      />
    </div>
  );
};

/** Which character speaks in this scene — used to decide who is emphasized. */
export const activeSpeakers = (sceneLines: readonly { speaker: string }[]): string[] => {
  const seen: string[] = [];
  for (const l of sceneLines) {
    if (!seen.includes(l.speaker)) seen.push(l.speaker);
  }
  return seen;
};

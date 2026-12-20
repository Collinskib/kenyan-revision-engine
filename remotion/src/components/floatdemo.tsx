import type React from "react";
import { Img, staticFile } from "remotion";

/**
 * Show-don't-tell demo tank: objects drop into water and behave as narrated —
 * sinkers plunge to the bottom dimming into the deep, floaters bob at the surface.
 * Timed to narration: each actor enters when its cue line starts speaking.
 */

export type DemoActor = {
  readonly prop: string; // sprite in public/props/<prop>.png
  readonly cue_step: number; // 0-based index into the solution steps — entry timed to that step's line
  readonly behavior: "sink" | "float";
  readonly x: number; // horizontal position as fraction of tank width
  readonly size?: number;
};

type ActorRuntime = DemoActor & { enterAt: number };

const WATER_TOP = 0.42; // fraction of tank height where the surface sits

const Splash: React.FC<{ x: number; y: number; t: number }> = ({ x, y, t }) => {
  if (t < 0 || t > 0.7) return null;
  const r = 12 + t * 110;
  const opacity = Math.max(0, 0.85 - t * 1.3);
  return (
    <>
      <div
        style={{
          position: "absolute",
          left: x - r / 2,
          top: y - r / 8,
          width: r,
          height: r / 4,
          borderRadius: "50%",
          border: "3px solid rgba(255,255,255,0.9)",
          opacity,
          zIndex: 6,
        }}
      />
      {[...Array(5)].map((_, i) => {
        const a = (i / 5) * Math.PI - Math.PI / 2;
        const dist = t * 60;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: x + Math.cos(a) * dist - 3,
              top: y - Math.abs(Math.sin(a)) * dist * 0.9 - 4 + t * t * 50,
              width: 6,
              height: 6,
              borderRadius: "50%",
              background: "rgba(230,245,255,0.95)",
              opacity,
              zIndex: 6,
            }}
          />
        );
      })}
    </>
  );
};

const Actor: React.FC<{ spec: ActorRuntime; now: number; tankW: number; tankH: number }> = ({ spec, now, tankW, tankH }) => {
  const size = spec.size ?? 100;
  const surfaceY = tankH * WATER_TOP;
  const bottomY = tankH - size * 0.55;
  const x = spec.x * tankW - size / 2;
  const t = now - spec.enterAt;
  if (t < 0) return null;

  // entry: accelerate from above the tank to the water surface over ~0.55s
  const dropT = Math.min(1, t / 0.55);
  const dropEase = dropT * dropT;
  const entryY = -size + (surfaceY - size * 0.42 - -size) * dropEase;

  let y = entryY;
  let rotate = 0;
  let opacity = 1;
  let sinking = false;
  const splashT = t - 0.55;

  if (dropT >= 1) {
    if (spec.behavior === "float") {
      // settle into the surface then bob gently forever
      const bt = t - 0.55;
      const settle = Math.min(1, bt / 0.5);
      const bobAmp = 7 * settle;
      y = surfaceY - size * 0.42 + Math.sin(bt * 2.6) * bobAmp - Math.sin(Math.min(bt, 1.2) * Math.PI) * 10;
      rotate = Math.sin(bt * 2.2) * 2.4 * settle;
    } else {
      // plunge: fast at first, slowing with depth; dim + cool as it goes down
      const st = t - 0.55;
      const depth = Math.min(1, st / 1.6);
      const easeDepth = 1 - Math.pow(1 - depth, 1.6);
      y = surfaceY - size * 0.42 + (bottomY - (surfaceY - size * 0.42)) * easeDepth;
      opacity = 1 - easeDepth * 0.45;
      sinking = true;
      rotate = Math.sin(st * 3) * 3 * (1 - depth);
    }
  }

  return (
    <>
      <Splash x={spec.x * tankW} y={surfaceY + 4} t={splashT} />
      {sinking && splashT > 0.4 ? (
        // bubbles trail off a sinking object
        <>
          {[...Array(3)].map((_, i) => {
            const bt = ((splashT * 1.4 + i * 0.33) % 1.2) / 1.2;
            return (
              <div
                key={i}
                style={{
                  position: "absolute",
                  left: x + size * (0.3 + i * 0.2) - 3,
                  top: y + size * 0.3 - bt * (y - surfaceY + size * 0.3) * 0.7,
                  width: 5 + i * 2,
                  height: 5 + i * 2,
                  borderRadius: "50%",
                  background: "rgba(220,240,255,0.5)",
                  opacity: (1 - bt) * 0.8,
                  zIndex: 5,
                }}
              />
            );
          })}
        </>
      ) : null}
      <Img
        src={staticFile(`props/${spec.prop}.png`)}
        style={{
          position: "absolute",
          left: x,
          top: y,
          width: size,
          height: size,
          objectFit: "contain",
          rotate: `${rotate}deg`,
          opacity,
          filter: sinking && y > surfaceY ? "brightness(0.82) hue-rotate(15deg)" : "none",
          zIndex: 4,
        }}
      />
    </>
  );
};

export const FloatDemo: React.FC<{
  readonly actors: readonly ActorRuntime[];
  readonly now: number; // absolute seconds
  readonly width?: number;
  readonly height?: number;
}> = ({ actors, now, width = 560, height = 420 }) => {
  const surfaceY = height * WATER_TOP;
  return (
    <div
      style={{
        position: "relative",
        width,
        height,
        borderRadius: 22,
        overflow: "hidden",
        border: "4px solid rgba(20,40,60,0.55)",
        boxShadow: "0 10px 34px rgba(0,0,0,0.35)",
        background: "linear-gradient(180deg, #bfe6f7 0%, #bfe6f7 41%, #2f7fc4 42%, #1b4f8a 78%, #123a68 100%)",
      }}
    >
      {/* animated surface wave line */}
      <div
        style={{
          position: "absolute",
          left: 0,
          top: surfaceY - 5,
          width: "200%",
          height: 12,
          background:
            "repeating-linear-gradient(90deg, rgba(255,255,255,0.55) 0 14px, transparent 14px 34px)",
          borderRadius: 8,
          opacity: 0.6,
          zIndex: 3,
          transform: `translateX(${-((now * 30) % 34)}px)`,
        }}
      />
      {actors.map((a, i) => (
        <Actor key={i} spec={a} now={now} tankW={width} tankH={height} />
      ))}
      {/* depth label */}
      <div
        style={{
          position: "absolute",
          right: 10,
          bottom: 8,
          fontSize: 15,
          color: "rgba(255,255,255,0.55)",
          fontFamily: "sans-serif",
          zIndex: 3,
        }}
      >
        river bottom
      </div>
    </div>
  );
};

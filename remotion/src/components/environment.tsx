import React from "react";
import { Img, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

/**
 * Illustrated flat-vector environments — the anti-void. Each environment is a
 * place (market kiosk, outdoor field) with sky/ground/props, a foreground
 * depth layer, and palette variants so different scenes feel like different
 * times of day. Style reference: flat vector cartoon (Dr. Binocs et al) —
 * geometric shapes, saturated color, no gradients-within-shapes.
 */

export type Palette = {
  sky: [string, string]; // top, horizon
  sun: string;
  cloud: string;
  ground: string;
  grass: string;
  tint: string; // ambient overlay tint (rgba)
  tintOpacity: number;
};

export const PALETTES: Record<string, Palette> = {
  day: {
    sky: ["#4fb2e5", "#a8ddf0"],
    sun: "#ffd94a",
    cloud: "rgba(255,255,255,0.92)",
    ground: "#58b368",
    grass: "#3d9950",
    tint: "transparent",
    tintOpacity: 0,
  },
  morning: {
    sky: ["#6fc3e8", "#cfeef7"],
    sun: "#ffe98a",
    cloud: "rgba(255,255,255,0.95)",
    ground: "#63bd70",
    grass: "#46a457",
    tint: "rgba(255,240,200,0.08)",
    tintOpacity: 1,
  },
  dusk: {
    sky: ["#e88b4f", "#f7c96b"],
    sun: "#ffb347",
    cloud: "rgba(255,220,180,0.85)",
    ground: "#4c9e58",
    grass: "#388047",
    tint: "rgba(255,150,60,0.14)",
    tintOpacity: 1,
  },
  evening: {
    sky: ["#3d5a99", "#7e9bc9"],
    sun: "#f0e6c8",
    cloud: "rgba(200,210,235,0.7)",
    ground: "#3f8f4e",
    grass: "#2f7040",
    tint: "rgba(40,60,140,0.16)",
    tintOpacity: 1,
  },
  alert: {
    sky: ["#c96a5a", "#e8a37f"],
    sun: "#ffd94a",
    cloud: "rgba(255,210,190,0.8)",
    ground: "#4c9e58",
    grass: "#388047",
    tint: "rgba(200,60,40,0.13)",
    tintOpacity: 1,
  },
  gold: {
    sky: ["#e8a84f", "#f7e0a0"],
    sun: "#fff0b0",
    cloud: "rgba(255,245,220,0.9)",
    ground: "#58b368",
    grass: "#3d9950",
    tint: "rgba(255,200,80,0.12)",
    tintOpacity: 1,
  },
};

const Cloud: React.FC<{ x: number; y: number; s: number; color: string; drift: number }> = ({ x, y, s, color, drift }) => (
  <g transform={`translate(${x + drift},${y}) scale(${s})`} opacity={0.95}>
    <ellipse cx="0" cy="0" rx="52" ry="24" fill={color} />
    <ellipse cx="-32" cy="8" rx="34" ry="18" fill={color} />
    <ellipse cx="34" cy="9" rx="36" ry="17" fill={color} />
    <ellipse cx="4" cy="-14" rx="32" ry="18" fill={color} />
  </g>
);

const TreeFlat: React.FC<{ x: number; y: number; s: number; leaf: string; trunk: string }> = ({ x, y, s, leaf, trunk }) => (
  <g transform={`translate(${x},${y}) scale(${s})`}>
    <rect x="-9" y="-52" width="18" height="56" rx="6" fill={trunk} />
    <circle cx="0" cy="-84" r="46" fill={leaf} />
    <circle cx="-34" cy="-62" r="30" fill={leaf} />
    <circle cx="34" cy="-62" r="30" fill={leaf} />
  </g>
);

/** Kenyan market kiosk — wooden posts, striped awning, counter with produce crates. */
const MarketKiosk: React.FC<{ x: number; y: number; s: number }> = ({ x, y, s }) => (
  <g transform={`translate(${x},${y}) scale(${s})`}>
    {/* posts */}
    <rect x="-150" y="-190" width="16" height="190" fill="#8a5a30" />
    <rect x="134" y="-190" width="16" height="190" fill="#8a5a30" />
    {/* awning stripes */}
    <g>
      {Array.from({ length: 8 }, (_, i) => (
        <rect
          key={i}
          x={-166 + i * 42}
          y={-236}
          width={42}
          height={48}
          fill={i % 2 === 0 ? "#e8452c" : "#f7f0e0"}
        />
      ))}
      {/* scalloped bottom edge */}
      {Array.from({ length: 8 }, (_, i) => (
        <circle key={'c'+i} cx={-145 + i * 42} cy={-188} r={21} fill={i % 2 === 0 ? "#e8452c" : "#f7f0e0"} />
      ))}
      <rect x="-172" y="-242" width="344" height="10" rx="4" fill="#c93a24" />
    </g>
    {/* counter */}
    <rect x="-160" y="-78" width="320" height="26" rx="6" fill="#a86a38" />
    <rect x="-160" y="-58" width="320" height="58" fill="#8a5a30" />
    {/* crates with produce */}
    <g transform="translate(-118,-104)">
      <rect x="0" y="0" width="72" height="30" rx="4" fill="#c98d4e" />
      {Array.from({ length: 5 }, (_, i) => (
        <circle key={i} cx={12 + i * 13} cy={-4} r={8} fill="#e86a2c" />
      ))}
    </g>
    <g transform="translate(-20,-104)">
      <rect x="0" y="0" width="72" height="30" rx="4" fill="#c98d4e" />
      {Array.from({ length: 5 }, (_, i) => (
        <circle key={i} cx={12 + i * 13} cy={-4} r={8} fill="#5fbf4f" />
      ))}
    </g>
    <g transform="translate(78,-104)">
      <rect x="0" y="0" width="72" height="30" rx="4" fill="#c98d4e" />
      {Array.from({ length: 4 }, (_, i) => (
        <ellipse key={i} cx={14 + i * 16} cy={-5} rx={9} ry={7} fill="#f5d23c" />
      ))}
    </g>
  </g>
);

export const Environment: React.FC<{
  env: string; // "market" | "outdoor" | "void"
  palette?: string; // key into PALETTES
  foreground?: boolean; // render only foreground depth layer
  shopkeeper?: string | null; // character name — stands behind the market counter
  shopkeeperLines?: readonly { start: number; end: number }[]; // composition-seconds for talk sync
  sceneStart?: number;
}> = ({ env, palette = "day", foreground = false, shopkeeper = null, shopkeeperLines = [], sceneStart = 0 }) => {
  const frame = useCurrentFrame();
  const p = PALETTES[palette] ?? PALETTES.day;
  const drift = Math.sin(frame / 90) * 14;
  const bob = Math.sin(frame / 18) * 2.5;
  const { fps } = useVideoConfig();
  const nowSec = sceneStart + frame / fps;
  const skTalking = shopkeeperLines.some((l) => nowSec >= l.start && nowSec <= l.end);
  const skPulse = skTalking ? 1 + Math.abs(Math.sin(frame / 4.5)) * 0.05 : 1;

  // foreground depth layer — rendered separately above characters
  if (foreground) {
    return (
      <svg width="1280" height="720" viewBox="0 0 1280 720" style={{ position: "absolute", inset: 0, zIndex: 38, pointerEvents: "none" }}>
        {/* corner grass tufts framing the shot */}
        {[
          { x: 30, s: 1.5 }, { x: 120, s: 1.1 }, { x: 1140, s: 1.3 }, { x: 1230, s: 1.6 },
        ].map(({ x, s }) => (
          <g key={x} transform={`translate(${x},722) scale(${s})`}>
            {[-24, -8, 8, 24].map((dx, i) => (
              <path
                key={i}
                d={`M ${dx} 0 Q ${dx - 6 + i * 3} -34 ${dx + (i % 2 ? 8 : -8)} -52`}
                stroke={i % 2 ? "#2c6e38" : "#358344"}
                strokeWidth="9"
                fill="none"
                strokeLinecap="round"
              />
            ))}
          </g>
        ))}
        {/* soft vignette for cinematic depth */}
        <rect x="0" y="0" width="1280" height="720" fill="url(#vig)" opacity={0.35} />
        <defs>
          <radialGradient id="vig" cx="0.5" cy="0.45" r="0.75">
            <stop offset="0.62" stopColor="rgba(0,0,0,0)" />
            <stop offset="1" stopColor="rgba(8,14,8,0.55)" />
          </radialGradient>
        </defs>
      </svg>
    );
  }

  if (env === "void") return null;

  return (
    <AbsoluteFill>
      <svg width="1280" height="720" viewBox="0 0 1280 720" style={{ position: "absolute", inset: 0 }}>
        {/* sky */}
        <defs>
          <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor={p.sky[0]} />
            <stop offset="1" stopColor={p.sky[1]} />
          </linearGradient>
        </defs>
        <rect x="0" y="0" width="1280" height="720" fill="url(#sky)" />
        {/* sun */}
        <circle cx="1090" cy="105" r="52" fill={p.sun} opacity={0.95} />
        <circle cx="1090" cy="105" r="72" fill={p.sun} opacity={0.22} />
        {/* clouds drifting */}
        <Cloud x={180} y={95} s={1.1} color={p.cloud} drift={drift} />
        <Cloud x={620} y={70} s={0.8} color={p.cloud} drift={-drift * 0.7} />
        <Cloud x={940} y={150} s={0.9} color={p.cloud} drift={drift * 0.5} />
        {/* distant hills */}
        <ellipse cx="240" cy="600" rx="520" ry="150" fill={p.ground} opacity={0.55} />
        <ellipse cx="1060" cy="615" rx="480" ry="140" fill={p.ground} opacity={0.45} />
        {/* flat trees on the horizon */}
        <TreeFlat x={120} y={590} s={1.15} leaf="#2f7a40" trunk="#6e4520" />
        <TreeFlat x={1180} y={600} s={0.9} leaf="#2f7a40" trunk="#6e4520" />
        {/* ground */}
        <rect x="0" y="560" width="1280" height="160" fill={p.ground} />
        <rect x="0" y="560" width="1280" height="14" fill={p.grass} />
        {/* dirt path */}
        <ellipse cx="640" cy="700" rx="500" ry="66" fill="#c9a36a" opacity={0.55} />
        {/* the market kiosk, left-of-center stage anchor */}
        {env === "market" ? <MarketKiosk x={400} y={600} s={1.05} /> : null}
        {/* extra outdoor props */}
        {env === "outdoor" ? (
          <>
            <TreeFlat x={520} y={610} s={1.3} leaf="#358344" trunk="#6e4520" />
            <g transform="translate(960,610)">
              {/* fence */}
              {Array.from({ length: 5 }, (_, i) => (
                <rect key={i} x={i * 52} y={-34} width="10" height="40" fill="#8a5a30" />
              ))}
              <rect x="-6" y="-26" width="230" height="8" fill="#a86a38" />
            </g>
          </>
        ) : null}
        {/* ambient palette tint */}
        {p.tintOpacity > 0 ? <rect x="0" y="0" width="1280" height="720" fill={p.tint} /> : null}
      </svg>
      {/* shopkeeper behind the counter: the kiosk's open band (between awning bottom
          and counter top) is an overflow-hidden window — the counter edge clips the
          sprite for free, so they genuinely read as standing inside the stall */}
      {env === "market" && shopkeeper ? (
        <div
          style={{
            position: "absolute",
            left: 320,
            top: 404,
            width: 170,
            height: 114,
            overflow: "hidden",
            zIndex: 4,
          }}
        >
          <Img
            src={staticFile(`characters/${shopkeeper}-${skTalking ? "talk" : "neutral"}.png`)}
            style={{
              position: "absolute",
              left: -12,
              top: -6 + bob,
              width: 190,
              height: 190,
              objectFit: "cover",
              transform: `scale(${skPulse})`,
              transformOrigin: "50% 100%",
            }}
          />
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

const AbsoluteFill: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ position: "absolute", inset: 0 }}>{children}</div>
);

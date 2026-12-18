import type React from "react";
import { Audio } from "@remotion/media";
import {
  AbsoluteFill,
  Easing,
  Img,
  interpolate,
  staticFile,
  Track,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { validationAudio } from "./generated/validation-audio";

const clamp = {
  extrapolateLeft: "clamp",
  extrapolateRight: "clamp",
} as const;

const FONT_CSS = `
@font-face {
  font-family: 'RevisionDisplay';
  src: url(${staticFile("fonts/Anton-Regular.ttf")}) format('truetype');
}
@font-face {
  font-family: 'RevisionBody';
  src: url(${staticFile("fonts/Oswald-Bold.ttf")}) format('truetype');
}
`;

const speakerColors = {
  mama_soil: "#d89a53",
  professor_worm: "#ef7d94",
  kuku: "#f5d35b",
  beka: "#5ccf85",
} as const;

const speakerLabels = {
  mama_soil: "MAMA SOIL",
  professor_worm: "PROFESSOR WORM",
  kuku: "KUKU",
  beka: "BEKA",
} as const;

type Speaker = keyof typeof speakerColors;
type CharacterName = Speaker;

const secondsTalking = (speaker: Speaker, seconds: number) =>
  validationAudio.lines.some(
    (line) => line.speaker === speaker && seconds >= line.start && seconds <= line.end,
  );

const spriteVariant = (
  character: CharacterName,
  frame: number,
  seconds: number,
  emotion: "neutral" | "worried" | "shocked",
) => {
  const talking = secondsTalking(character, seconds);
  const mouthOpen = talking && frame % 9 < 5;
  const blink = !talking && emotion === "neutral" && (frame + character.length * 7) % 112 < 5;

  if (emotion === "worried") {
    return mouthOpen ? "worried-talk" : "worried";
  }
  if (emotion === "shocked" && character === "kuku") {
    return talking && mouthOpen ? "talk" : "shocked";
  }
  if (mouthOpen) {
    return "talk";
  }
  return blink ? "blink" : "neutral";
};

const CharacterSprite: React.FC<{
  readonly character: CharacterName;
  readonly variant: string;
  readonly x: number;
  readonly y: number;
  readonly scale: number;
  readonly rotate?: number;
  readonly opacity?: number;
  readonly width: number;
  readonly height: number;
  readonly flip?: boolean;
  readonly zIndex?: number;
  readonly wingRotate?: number;
}> = ({ character, variant, x, y, scale, rotate = 0, opacity = 1, width, height, flip = false, zIndex = 10, wingRotate = 0 }) => {
  const imageName = character === "kuku" ? `kuku-body-${variant}` : `${character}-${variant}`;
  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        top: 0,
        width,
        height,
        translate: `${x}px ${y}px`,
        scale: `${scale} ${scale}`,
        rotate: `${rotate}deg`,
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
            rotate: `${wingRotate}deg`,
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

const FontFaces = () => <style>{FONT_CSS}</style>;

const FarmBackdrop: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const storm = interpolate(frame, [5.2 * fps, 6.6 * fps], [0, 1], clamp);
  const cloudDrift = frame * 0.11;

  return (
    <AbsoluteFill>
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: "linear-gradient(180deg,#78c4ef 0%,#c7e9f8 52%,#7fb46a 53%,#5f934d 100%)",
        }}
      />
      <svg width="1280" height="720" viewBox="0 0 1280 720" style={{ position: "absolute", inset: 0 }}>
        <circle cx="1094" cy="100" r="54" fill="#ffda5f" opacity={1 - storm * 0.78} />
        <g opacity={0.92} transform={`translate(${-cloudDrift} 0)`}>
          {[145, 386, 875, 1285].map((x, index) => (
            <g key={x} transform={`translate(${x + index * 17},${92 + (index % 2) * 34}) scale(${index % 2 ? 0.82 : 1})`}>
              <ellipse cx="0" cy="20" rx="72" ry="30" fill="#ffffff" opacity="0.92" />
              <ellipse cx="48" cy="0" rx="64" ry="40" fill="#ffffff" opacity="0.94" />
              <ellipse cx="104" cy="24" rx="74" ry="30" fill="#ffffff" opacity="0.9" />
            </g>
          ))}
        </g>
        <g opacity={storm * 0.88} transform={`translate(${-cloudDrift * 0.5} 0)`}>
          {[260, 720, 1120].map((x) => (
            <g key={x} transform={`translate(${x},40)`}>
              <ellipse cx="0" cy="52" rx="132" ry="48" fill="#263f58" />
              <ellipse cx="96" cy="35" rx="118" ry="58" fill="#304b65" />
              <ellipse cx="196" cy="58" rx="130" ry="46" fill="#243b52" />
            </g>
          ))}
        </g>
        <path d="M0 360 L260 315 L520 348 L790 300 L1280 355 L1280 720 L0 720 Z" fill="#4e974e" />
        <path d="M0 440 L300 385 L650 425 L965 370 L1280 420 L1280 720 L0 720 Z" fill="#65a64d" />
        <path d="M0 535 L360 470 L810 515 L1280 485 L1280 720 L0 720 Z" fill="#7e5c35" />
        {Array.from({ length: 13 }, (_, i) => {
          const x0 = -100 + i * 125;
          return (
            <g key={i} opacity="0.85">
              <path d={`M${x0} 720 L${x0 + 420} 493`} stroke="#4e7e37" strokeWidth="9" />
              <path d={`M${x0 + 14} 720 L${x0 + 434} 496`} stroke="#8e663d" strokeWidth="3" />
            </g>
          );
        })}
        {Array.from({ length: 10 }, (_, i) => {
          const x = 90 + i * 115;
          const y = 520 + (i % 3) * 13;
          return (
            <g key={i} stroke="#2f8a3e" strokeLinecap="round">
              <path d={`M${x} ${y} L${x + 13} ${y - 48}`} strokeWidth="5" />
              <path d={`M${x + 4} ${y - 20} L${x - 18} ${y - 38}`} strokeWidth="4" />
              <path d={`M${x + 8} ${y - 20} L${x + 30} ${y - 42}`} strokeWidth="4" />
            </g>
          );
        })}
        <path d="M1045 720 C1105 657 1160 608 1210 559 L1280 520 L1280 720 Z" fill="#3e9dcf" opacity="0.94" />
        <path d="M1105 657 C1160 608 1210 559 1280 520" fill="none" stroke="#a9e0f4" strokeWidth="5" opacity="0.8" />
      </svg>
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: "linear-gradient(180deg,rgba(17,38,57,0.38),rgba(7,21,34,0.12))",
          opacity: storm * 0.58,
        }}
      />
    </AbsoluteFill>
  );
};

const RainOverlay: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const intensity = interpolate(frame, [5.35 * fps, 6.15 * fps], [0, 1], clamp);
  if (intensity <= 0.01) {
    return null;
  }

  return (
    <svg
      width="1280"
      height="720"
      viewBox="0 0 1280 720"
      style={{ position: "absolute", inset: 0, zIndex: 24, pointerEvents: "none" }}
    >
      {Array.from({ length: 86 }, (_, i) => {
        const speed = 12 + (i % 5) * 2;
        const x = (i * 47 + frame * 2.2 + (i % 7) * 19) % 1320 - 20;
        const y = (i * 83 + frame * speed) % 790 - 70;
        const len = 24 + (i % 4) * 7;
        return (
          <line
            key={i}
            x1={x}
            y1={y}
            x2={x - 10}
            y2={y + len}
            stroke="#d5efff"
            strokeWidth={i % 3 === 0 ? 2.4 : 1.5}
            strokeLinecap="round"
            opacity={(0.28 + (i % 5) * 0.08) * intensity}
          />
        );
      })}
    </svg>
  );
};

const ErosionDemo: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const appear = interpolate(frame, [6.8 * fps, 7.7 * fps], [0, 1], {
    ...clamp,
    easing: Easing.bezier(0.23, 1, 0.32, 1),
  });
  const erosion = interpolate(frame, [7.2 * fps, 12.7 * fps], [0, 1], clamp);
  const rainFrame = Math.max(0, frame - 6.8 * fps);

  if (appear <= 0.01) {
    return null;
  }

  return (
    <div
      style={{
        position: "absolute",
        left: 610,
        top: 132,
        width: 596,
        height: 326,
        zIndex: 18,
        opacity: appear,
        scale: 0.93 + appear * 0.07,
        transformOrigin: "58% 60%",
      }}
    >
      <div
        style={{
          position: "absolute",
          inset: 0,
          borderRadius: 30,
          background: "rgba(8,31,52,0.9)",
          border: "4px solid rgba(245,177,57,0.96)",
          boxShadow: "0 22px 60px rgba(0,0,0,0.32)",
        }}
      />
      <div
        style={{
          position: "absolute",
          left: 28,
          top: 18,
          fontFamily: "RevisionDisplay, Impact, sans-serif",
          fontSize: 31,
          letterSpacing: 1,
          color: "#f5d35b",
        }}
      >
        LIVE DEMO: RUNOFF
      </div>
      <div
        style={{
          position: "absolute",
          right: 28,
          top: 25,
          fontFamily: "RevisionBody, Arial, sans-serif",
          fontSize: 18,
          color: "#bde8ff",
        }}
      >
        topsoil under attack
      </div>
      <svg
        width="540"
        height="236"
        viewBox="0 0 540 236"
        style={{ position: "absolute", left: 28, top: 66, borderRadius: 20, background: "linear-gradient(180deg,#9bd7f4,#d7eef8 48%,#8a613b 49%)" }}
      >
        <path d="M20 100 L510 166 L510 225 L20 225 Z" fill="#80522f" />
        <path d="M20 100 L510 166" stroke="#50301f" strokeWidth="10" strokeLinecap="round" />
        <path
          d="M42 109 C165 124 317 143 500 169"
          fill="none"
          stroke="#41a7df"
          strokeWidth={4 + erosion * 13}
          strokeLinecap="round"
          strokeDasharray="24 20"
          strokeDashoffset={-frame * 4}
          opacity={0.28 + erosion * 0.66}
        />
        {[110, 220, 330].map((x, index) => (
          <path
            key={x}
            d={`M${x} ${112 + index * 11} C${x + 32} ${132 + index * 8} ${x + 65} ${145 + index * 9} ${x + 112} ${166 + index * 8}`}
            fill="none"
            stroke="#422416"
            strokeWidth={2 + erosion * (5 + index)}
            strokeLinecap="round"
            opacity={0.18 + erosion * 0.72}
          />
        ))}
        {Array.from({ length: 18 }, (_, i) => {
          const cycle = 72;
          const raw = rainFrame - i * 5;
          const progress = (((raw % cycle) + cycle) % cycle) / cycle;
          const startX = 58 + (i % 6) * 69 + Math.floor(i / 6) * 18;
          const x = startX + progress * (132 + (i % 4) * 22);
          const y = 103 + startX * 0.125 + progress * 38 + progress * progress * 34;
          return (
            <circle
              key={i}
              cx={x}
              cy={y}
              r={5 + (i % 3)}
              fill={i % 2 === 0 ? "#3f2115" : "#9a6537"}
              stroke="#d7a15c"
              strokeWidth="1.4"
              opacity={erosion * (1 - progress * 0.58)}
            />
          );
        })}
        {Array.from({ length: 22 }, (_, i) => {
          const x = (i * 41 + rainFrame * 2.1) % 540;
          const y = (i * 29 + rainFrame * 9) % 104 - 18;
          return (
            <line
              key={i}
              x1={x}
              y1={y}
              x2={x - 7}
              y2={y + 20}
              stroke="#dff3ff"
              strokeWidth="2"
              strokeLinecap="round"
              opacity="0.72"
            />
          );
        })}
        <g fontFamily="RevisionBody, Arial" fontSize="17" fontWeight="700">
          <rect x="28" y="184" width="112" height="28" rx="14" fill="#14324f" opacity="0.86" />
          <text x="46" y="203" fill="#ffffff">1 LOOSEN</text>
          <rect x="200" y="190" width="132" height="28" rx="14" fill="#14324f" opacity="0.86" />
          <text x="216" y="209" fill="#ffffff">2 TRANSPORT</text>
          <rect x="394" y="184" width="112" height="28" rx="14" fill="#14324f" opacity="0.86" />
          <text x="414" y="203" fill="#ffffff">3 DEPOSIT</text>
        </g>
      </svg>
    </div>
  );
};

const Kuku: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const seconds = frame / fps;
  const enterX = interpolate(frame, [0, 1.85 * fps], [-230, 118], {
    ...clamp,
    easing: Easing.bezier(0.23, 1, 0.32, 1),
  });
  const panic = interpolate(frame, [5.35 * fps, 5.7 * fps, 6.35 * fps], [0, 1, 0], clamp);
  const punchline = interpolate(frame, [19.25 * fps, 19.58 * fps, 20.15 * fps], [0, 1, 0], clamp);
  const enteringHop = frame < 1.85 * fps ? Math.abs(Math.sin(frame / 5.2)) * 22 : 0;
  const idle = Math.sin(frame / 15) * 2.4;
  const x = enterX + panic * 96 + punchline * 34;
  const y = 356 - enteringHop - panic * 72 - punchline * 43 + idle;
  const rotate =
    (frame < 1.85 * fps ? Math.sin(frame / 5.2) * 8 : panic * -11 + Math.sin(frame / 31) * 1.5) + punchline * 8;
  const wingRotate =
    frame < 1.85 * fps
      ? -10 + Math.sin(frame / 3.1) * 28
      : panic * (-34 + Math.sin(frame / 2.7) * 15) + punchline * (-27 + Math.sin(frame / 2.4) * 9) + Math.sin(frame / 18) * 5 - 4;
  const emotion: "neutral" | "shocked" =
    (seconds > 5.35 && seconds < 6.65) || (seconds > 13.2 && seconds < 15.65) || (seconds > 19.25 && seconds < 20.15)
      ? "shocked"
      : "neutral";
  const variant = spriteVariant("kuku", frame, seconds, emotion);

  return (
    <CharacterSprite
      character="kuku"
      variant={variant}
      x={x}
      y={y}
      scale={0.78}
      rotate={rotate}
      width={280}
      height={300}
      zIndex={32}
      wingRotate={wingRotate}
    />
  );
};

const MamaSoil: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const seconds = frame / fps;
  const entrance = interpolate(frame, [1.1 * fps, 2.0 * fps], [150, 0], {
    ...clamp,
    easing: Easing.bezier(0.23, 1, 0.32, 1),
  });
  const slide = interpolate(frame, [5.8 * fps, 8.6 * fps], [0, 25], clamp);
  const talking = secondsTalking("mama_soil", seconds);
  const wobble = talking ? Math.sin(frame / 4.7) * 2.5 : Math.sin(frame / 27) * 0.8;
  const variant = spriteVariant("mama_soil", frame, seconds, "worried");

  return (
    <CharacterSprite
      character="mama_soil"
      variant={variant}
      x={414 + slide}
      y={306 + entrance + Math.sin(frame / 18) * 1.7}
      scale={0.84}
      rotate={wobble}
      width={360}
      height={350}
      zIndex={28}
    />
  );
};

const ProfessorWorm: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const seconds = frame / fps;
  const enterX = interpolate(frame, [7.75 * fps, 9.05 * fps], [1325, 835], {
    ...clamp,
    easing: Easing.bezier(0.23, 1, 0.32, 1),
  });
  const talking = secondsTalking("professor_worm", seconds);
  const inch = frame < 9.05 * fps ? Math.sin(frame / 3.8) * 5 : 0;
  const point = interpolate(frame, [9.2 * fps, 10 * fps], [0, 1], clamp);
  const variant = spriteVariant("professor_worm", frame, seconds, "neutral");

  return (
    <CharacterSprite
      character="professor_worm"
      variant={variant}
      x={enterX + inch}
      y={374 + Math.sin(frame / 16) * 1.4}
      scale={0.8 + point * 0.04}
      rotate={-point * 5 + (talking ? Math.sin(frame / 5) * 1.2 : 0)}
      width={390}
      height={290}
      zIndex={31}
    />
  );
};

const CaptionBar: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const seconds = frame / fps;
  const line = validationAudio.lines.find((item) => seconds >= item.start && seconds <= item.end + 0.22);
  if (!line) {
    return null;
  }

  const appear = interpolate(seconds, [line.start, line.start + 0.18], [0, 1], {
    ...clamp,
    easing: Easing.bezier(0.23, 1, 0.32, 1),
  });
  const disappear = interpolate(seconds, [line.end, line.end + 0.22], [1, 0], clamp);
  const opacity = Math.min(appear, disappear);
  const speaker = line.speaker as Speaker;

  return (
    <div
      style={{
        position: "absolute",
        left: 70,
        right: 70,
        bottom: 16,
        height: 92,
        zIndex: 60,
        opacity,
        translate: `0px ${(1 - appear) * 18}px`,
      }}
    >
      <div
        style={{
          position: "absolute",
          inset: 0,
          borderRadius: 27,
          background: "rgba(5,16,30,0.9)",
          boxShadow: "0 14px 45px rgba(0,0,0,0.28)",
        }}
      />
      <div
        style={{
          position: "absolute",
          left: 24,
          top: 12,
          padding: "7px 14px 6px",
          borderRadius: 15,
          background: speakerColors[speaker],
          color: "#0a1e2a",
          fontFamily: "RevisionDisplay, Impact, sans-serif",
          fontSize: 20,
          letterSpacing: 0.7,
        }}
      >
        {speakerLabels[speaker]}
      </div>
      <div
        style={{
          position: "absolute",
          left: 34,
          right: 34,
          top: 45,
          textAlign: "center",
          color: "white",
          fontFamily: "RevisionBody, Arial, sans-serif",
          fontSize: 29,
          lineHeight: 1.1,
          textShadow: "0 2px 5px rgba(0,0,0,0.45)",
        }}
      >
        {line.text}
      </div>
    </div>
  );
};

const OpeningTitle: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const opacity = interpolate(frame, [0, 0.25 * fps, 1.45 * fps, 1.85 * fps], [0, 1, 1, 0], clamp);
  const scale = interpolate(frame, [0, 0.35 * fps], [0.94, 1], {
    ...clamp,
    easing: Easing.bezier(0.23, 1, 0.32, 1),
  });
  if (opacity <= 0.01) {
    return null;
  }
  return (
    <div
      style={{
        position: "absolute",
        left: 150,
        right: 150,
        top: 164,
        zIndex: 70,
        opacity,
        scale,
        textAlign: "center",
        padding: "30px 32px 28px",
        borderRadius: 34,
        background: "rgba(5,20,38,0.82)",
        border: "3px solid rgba(245,177,57,0.7)",
      }}
    >
      <div
        style={{
          fontFamily: "RevisionDisplay, Impact, sans-serif",
          fontSize: 86,
          lineHeight: 0.95,
          color: "#ffdf5c",
          textShadow: "0 5px 0 rgba(0,0,0,0.28)",
          letterSpacing: 1.4,
        }}
      >
        THE GREAT SOIL ESCAPE
      </div>
      <div
        style={{
          marginTop: 13,
          fontFamily: "RevisionBody, Arial, sans-serif",
          fontSize: 31,
          color: "white",
        }}
      >
        a funny soil erosion revision play
      </div>
    </div>
  );
};

const BrandBadge: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const opacity = interpolate(frame, [1.55 * fps, 2 * fps], [0, 1], clamp);
  return (
    <div
      style={{
        position: "absolute",
        left: 26,
        top: 22,
        zIndex: 55,
        opacity,
        padding: "10px 18px",
        borderRadius: 19,
        background: "rgba(8,28,48,0.86)",
        color: "#f5d35b",
        fontFamily: "RevisionDisplay, Impact, sans-serif",
        fontSize: 23,
        letterSpacing: 1,
      }}
    >
      SOIL DETECTIVES
    </div>
  );
};

const DialogueAudio: React.FC = () => {
  const { fps } = useVideoConfig();
  return (
    <>
      {validationAudio.lines.map((line) => (
        <Audio key={line.id} name={line.id} from={Math.round(line.start * fps)} src={staticFile(line.file)} />
      ))}
      {[0.24, 0.69, 1.14].map((start, index) => (
        <Audio
          key={start}
          name={`kuku entrance hop ${index + 1}`}
          from={Math.round(start * fps)}
          src={staticFile("audio/validation/kuku-hop.wav")}
          volume={0.22}
        />
      ))}
      <Audio name="rain bed" from={Math.round(5.35 * fps)} src={staticFile("audio/validation/rain-bed.wav")} volume={0.44} />
      <Audio name="kuku panic hop" from={Math.round(5.39 * fps)} src={staticFile("audio/validation/kuku-hop.wav")} volume={0.3} />
      <Audio name="kuku punchline hop" from={Math.round(19.28 * fps)} src={staticFile("audio/validation/kuku-hop.wav")} volume={0.34} />
    </>
  );
};

const CameraRig: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const zoom = interpolate(
    frame,
    [0, 6.8 * fps, 8.6 * fps, 14.8 * fps, 17.2 * fps],
    [1, 1, 1.18, 1.18, 1.07],
    { ...clamp, easing: Easing.bezier(0.77, 0, 0.175, 1) },
  );
  const drift = interpolate(frame, [0, 21 * fps], [0, -12], clamp);

  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        scale: zoom,
        translate: `${drift}px 0px`,
        transformOrigin: "70% 57%",
      }}
    >
      <FarmBackdrop />
      <ErosionDemo />
      <MamaSoil />
      <ProfessorWorm />
      <Kuku />
      <RainOverlay />
    </div>
  );
};

export const SoilErosionValidation: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#10243a", overflow: "hidden" }}>
      <FontFaces />
      <Track name="Animated farm scene">
        <CameraRig />
      </Track>
      <Track name="Dialogue and sound">
        <DialogueAudio />
      </Track>
      <BrandBadge />
      <OpeningTitle />
      <CaptionBar />
    </AbsoluteFill>
  );
};

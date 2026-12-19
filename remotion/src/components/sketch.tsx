import type React from "react";
import { Img, interpolate, staticFile, useCurrentFrame } from "remotion";
import { BODY } from "./cards";

/**
 * Whiteboard/sketch visual: steps are "written" by a hand holding a pen.
 * Each step's text is revealed by a horizontal wipe (overflow mask) whose frontier
 * the hand rides, synced to the narration line for that step — the classic
 * whiteboard-animation illusion without needing per-letter SVG paths.
 */

const BOARD_BG = "#f6f1e3";
const INK = "#1d2b4f";
const ACCENT = "#c0392b";

export const SketchSteps: React.FC<{
  readonly steps: readonly { title: string; body: string; note?: string }[];
  readonly answer?: string;
  readonly lineTimes: readonly { start: number; end: number }[]; // composition-absolute seconds
  readonly now: number; // composition-absolute seconds
  readonly sceneStart: number;
}> = ({ steps, answer, lineTimes, now, sceneStart }) => {
  const frame = useCurrentFrame();

  // which step is currently being written, and how far along
  let activeIndex = -1;
  let activeFrac = 0;
  const states = steps.map((step, i) => {
    const line = lineTimes[i];
    if (!line) return { state: "hidden" as const, frac: 0 };
    const writeStart = line.start + 0.15;
    const writeDur = Math.min((line.end - line.start) * 0.8, 2.8);
    if (now < writeStart) return { state: "hidden" as const, frac: 0 };
    if (now >= writeStart + writeDur) return { state: "done" as const, frac: 1 };
    const frac = (now - writeStart) / writeDur;
    activeIndex = i;
    activeFrac = frac;
    return { state: "writing" as const, frac };
  });

  const lineHeight = 88;
  const boardPadTop = 34;
  const textX = 56;
  const textWidth = 820;

  // hand position: rides the wipe frontier of the active step
  const handX = activeIndex >= 0 ? textX + activeFrac * textWidth : -300;
  const handY = activeIndex >= 0 ? boardPadTop + activeIndex * lineHeight + 6 : 0;
  // tiny scribble wiggle so the hand feels alive while writing
  const wiggle = activeIndex >= 0 ? Math.sin(frame / 2.2) * 3 : 0;

  return (
    <div
      style={{
        position: "absolute",
        left: "50%",
        top: "44%",
        transform: "translate(-50%,-50%)",
        width: 960,
        zIndex: 30,
      }}
    >
      <div
        style={{
          position: "relative",
          background: BOARD_BG,
          borderRadius: 14,
          border: "10px solid #8a6d3b",
          boxShadow: "0 10px 40px rgba(0,0,0,0.45), inset 0 0 60px rgba(120,100,60,0.12)",
          padding: `${boardPadTop}px 40px 30px`,
          minHeight: steps.length * lineHeight + 60,
        }}
      >
        {steps.map((step, i) => {
          const st = states[i];
          if (st.state === "hidden") return <div key={step.title} style={{ height: lineHeight }} />;
          const width = st.frac * textWidth;
          return (
            <div key={step.title} style={{ height: lineHeight, position: "relative" }}>
              {/* step number chip — stamped, not written */}
              <div
                style={{
                  position: "absolute",
                  left: 0,
                  top: 12,
                  fontFamily: BODY,
                  fontWeight: 800,
                  fontSize: 24,
                  color: "#ffffff",
                  background: ACCENT,
                  borderRadius: 8,
                  padding: "3px 12px",
                  opacity: st.frac > 0.02 ? 1 : 0,
                }}
              >
                {i + 1}
              </div>
              {/* handwriting reveal: mask wipes left-to-right */}
              <div
                style={{
                  position: "absolute",
                  left: textX,
                  top: 0,
                  width,
                  overflow: "hidden",
                  height: lineHeight,
                }}
              >
                <div
                  style={{
                    width: textWidth,
                    fontFamily: "'RevisionHand', cursive",
                    fontSize: 46,
                    fontWeight: 700,
                    color: INK,
                    whiteSpace: "nowrap",
                    lineHeight: `${lineHeight}px`,
                  }}
                >
                  {step.body}
                  {step.note ? (
                    <span style={{ fontSize: 30, color: "#5a6b8c", marginLeft: 22 }}>{step.note}</span>
                  ) : null}
                </div>
              </div>
            </div>
          );
        })}
        {answer && states.every((s) => s.state === "done") ? (
          <div
            style={{
              marginTop: 14,
              textAlign: "center",
              fontFamily: "'RevisionHand', cursive",
              fontSize: 52,
              fontWeight: 700,
              color: ACCENT,
              opacity: interpolate(now, [lineTimes[lineTimes.length - 1]?.end ?? 0, (lineTimes[lineTimes.length - 1]?.end ?? 0) + 0.5], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
            }}
          >
            = {answer} ✓
          </div>
        ) : null}
        {/* the writing hand — visible only while a step is being written */}
        {activeIndex >= 0 ? (
          <Img
            src={staticFile("characters/hand-pen.png")}
            style={{
              position: "absolute",
              left: handX - 14,
              top: handY + wiggle,
              width: 110,
              zIndex: 5,
              transform: "rotate(-4deg)",
              filter: "drop-shadow(2px 3px 3px rgba(0,0,0,0.3))",
            }}
          />
        ) : null}
      </div>
    </div>
  );
};

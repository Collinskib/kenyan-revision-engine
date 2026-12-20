import type React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { highlightPulse, popIn, riseIn, useSpringIn } from "./motion";

export const FONT_CSS = (staticFile: (p: string) => string) => `
@font-face {
  font-family: 'RevisionDisplay';
  src: url(${staticFile("fonts/Anton-Regular.ttf")}) format('truetype');
}
@font-face {
  font-family: 'RevisionBody';
  src: url(${staticFile("fonts/Oswald-Bold.ttf")}) format('truetype');
}
@font-face {
  font-family: 'RevisionHand';
  src: url(${staticFile("fonts/ShadowsIntoLight.woff2")}) format('woff2');
}
`;

export const DISPLAY = "'RevisionDisplay', 'Arial Black', sans-serif";
export const BODY = "'RevisionBody', 'Trebuchet MS', sans-serif";

/** Big centered question card for hooks — the curiosity driver. */
export const BigQuestionCard: React.FC<{ readonly question: string; readonly delay?: number }> = ({ question, delay = 0.1 }) => {
  const progress = useSpringIn(delay);
  return (
    <div
      style={{
        position: "absolute",
        left: "50%",
        top: "34%",
        transform: "translate(-50%,-50%)",
        zIndex: 30,
        ...popIn(progress, 0.86),
      }}
    >
      <div
        style={{
          background: "linear-gradient(160deg,#0d2b4d,#081c33)",
          border: "5px solid #f5b139",
          borderRadius: 28,
          padding: "40px 54px",
          boxShadow: "0 24px 70px rgba(0,0,0,0.45)",
          maxWidth: 880,
        }}
      >
        <div style={{ fontFamily: BODY, color: "#f5b139", fontSize: 22, letterSpacing: 4, marginBottom: 14 }}>
          TODAY'S QUESTION
        </div>
        <div style={{ fontFamily: DISPLAY, color: "#ffffff", fontSize: 54, lineHeight: 1.12 }}>{question}</div>
      </div>
    </div>
  );
};

/** Shopping/problem context card. */
export const ProblemCard: React.FC<{
  readonly problem: string;
  readonly context?: string;
  readonly delay?: number;
  readonly compact?: boolean;
  readonly tag?: boolean;
}> = ({ problem, context, delay = 0.1, compact = false, tag = false }) => {
  const progress = useSpringIn(delay);
  return (
    <div
      style={{
        position: "absolute",
        left: "50%",
        top: compact ? "30%" : "36%",
        transform: "translate(-50%,-50%)",
        zIndex: 30,
        ...riseIn(progress),
      }}
    >
      {tag ? (
        /* in-world price tag: hangs from a string, swings gently — prop, not panel */
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", transformOrigin: "top center" }}>
          <div style={{ width: 4, height: 90, background: "#8a5a30", marginBottom: -4 }} />
          <div
            style={{
              position: "relative",
              background: "#fdf6e3",
              border: "4px solid #c96a1d",
              borderRadius: 18,
              padding: compact ? "24px 40px" : "34px 48px",
              boxShadow: "0 18px 55px rgba(0,0,0,0.35)",
              maxWidth: 920,
            }}
          >
            {/* punched hole where the string threads */}
            <div
              style={{
                position: "absolute",
                top: 12,
                left: "50%",
                transform: "translateX(-50%)",
                width: 20,
                height: 20,
                borderRadius: "50%",
                background: "#7ab5d6",
                border: "3px solid #c96a1d",
              }}
            />
            <div style={{ height: 22 }} />
            {context ? (
              <div style={{ fontFamily: BODY, color: "#8a6d1d", fontSize: 19, letterSpacing: 3, marginBottom: 10, textAlign: "center" }}>
                {context.toUpperCase()}
              </div>
            ) : null}
            <div style={{ fontFamily: BODY, color: "#12263f", fontSize: compact ? 30 : 38, lineHeight: 1.28, textAlign: "center" }}>{problem}</div>
          </div>
        </div>
      ) : (
      <div
        style={{
          background: "#fdf6e3",
          border: "4px solid #1f4e79",
          borderRadius: 24,
          padding: compact ? "24px 40px" : "36px 50px",
          boxShadow: "0 18px 55px rgba(0,0,0,0.35)",
          maxWidth: 920,
        }}
      >
        {context ? (
          <div style={{ fontFamily: BODY, color: "#8a6d1d", fontSize: 19, letterSpacing: 3, marginBottom: 10 }}>
            {context.toUpperCase()}
          </div>
        ) : null}
        <div style={{ fontFamily: BODY, color: "#12263f", fontSize: compact ? 30 : 38, lineHeight: 1.28 }}>{problem}</div>
      </div>
      )}
    </div>
  );
};

/**
 * Visible countdown ring with number — mandatory "PAUSE IF YOU NEED MORE TIME" notice.
 * The countdown is an active-recall prompt, not a hard constraint.
 */
export const CountdownRing: React.FC<{
  readonly secondsTotal: number;
  readonly startSec: number; // composition-time when countdown begins
  readonly size?: number;
}> = ({ secondsTotal, startSec, size = 280 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const now = frame / fps;
  const elapsed = now - startSec;
  if (elapsed < 0) return null;
  const remaining = Math.max(0, secondsTotal - elapsed);
  const displayNumber = Math.ceil(remaining);
  const frac = remaining / secondsTotal;
  const r = size / 2 - 18;
  const circumference = 2 * Math.PI * r;
  return (
    <div style={{ position: "relative", zIndex: 32 }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="rgba(7,25,44,0.82)" stroke="#234a75" strokeWidth={10} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={remaining <= 1.5 ? "#e8533f" : "#f5b139"}
          strokeWidth={12}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - frac)}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
        <text
          x="50%"
          y="52%"
          dominantBaseline="middle"
          textAnchor="middle"
          fontFamily={DISPLAY}
          fontSize={Math.round(size * 0.39)}
          fill="#ffffff"
        >
          {displayNumber > 0 ? displayNumber : "GO"}
        </text>
      </svg>
      <div
        style={{
          marginTop: 14,
          textAlign: "center",
          fontFamily: BODY,
          color: "#ffe9ad",
          fontSize: Math.max(15, Math.round(size * 0.075)),
          letterSpacing: 2.5,
          background: "rgba(7,25,44,0.75)",
          borderRadius: 12,
          padding: "8px 18px",
        }}
      >
        PAUSE IF YOU NEED MORE TIME
      </div>
    </div>
  );
};

/** One worked-example step card; appears in sync with its narration line. */
export const StepCard: React.FC<{
  readonly title: string;
  readonly body: string;
  readonly note?: string;
  readonly index: number;
  readonly delay?: number;
  readonly compact?: boolean;
}> = ({ title, body, note, index, delay = 0, compact = false }) => {
  const progress = useSpringIn(delay);
  return (
    <div
      style={{
        ...riseIn(progress, 46),
        background: "rgba(8,31,52,0.94)",
        border: "3px solid #3f7fc4",
        borderRadius: compact ? 14 : 20,
        padding: compact ? "10px 18px" : "20px 30px",
        marginBottom: compact ? 10 : 18,
        boxShadow: "0 14px 40px rgba(0,0,0,0.35)",
        fontSize: compact ? 15 : undefined,
      }}
    >
      <div style={{ display: "flex", alignItems: "baseline", gap: 18 }}>
        <div
          style={{
            fontFamily: DISPLAY,
            color: "#0b1c30",
            background: "#f5b139",
            borderRadius: 10,
            fontSize: 21,
            padding: "4px 14px",
          }}
        >
          {title}
        </div>
        <div style={{ fontFamily: DISPLAY, color: "#ffffff", fontSize: compact ? 27 : 44 }}>{body}</div>
      </div>
      {note ? <div style={{ fontFamily: BODY, color: "#9fc7ef", fontSize: compact ? 15 : 23, marginTop: 4 }}>{note}</div> : null}
    </div>
  );
};

/** Green answer reveal badge — the payoff moment. */
export const AnswerBadge: React.FC<{ readonly answer: string; readonly delay?: number }> = ({ answer, delay = 0 }) => {
  const progress = useSpringIn(delay, { damping: 11, stiffness: 140 });
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pulse = highlightPulse(frame, fps, 1.1);
  return (
    <div
      style={{
        ...popIn(progress, 0.7),
        display: "inline-block",
        background: `linear-gradient(160deg,#1e9e5a,#157347)`,
        border: `4px solid rgba(255,255,255,${0.55 + pulse * 0.4})`,
        borderRadius: 20,
        padding: "16px 38px",
        fontFamily: DISPLAY,
        color: "#ffffff",
        fontSize: 46,
        boxShadow: "0 16px 46px rgba(0,0,0,0.4)",
      }}
    >
      {answer}
    </div>
  );
};

/** Amber examiner tip card. */
export const TipCard: React.FC<{ readonly tip: string; readonly delay?: number }> = ({ tip, delay = 0.2 }) => {
  const progress = useSpringIn(delay);
  return (
    <div
      style={{
        position: "absolute",
        left: "50%",
        top: "38%",
        transform: "translate(-50%,-50%)",
        zIndex: 30,
        ...riseIn(progress),
      }}
    >
      <div
        style={{
          background: "linear-gradient(160deg,#f5b139,#e89b1c)",
          borderRadius: 24,
          padding: "34px 46px",
          maxWidth: 900,
          boxShadow: "0 20px 60px rgba(0,0,0,0.4)",
        }}
      >
        <div style={{ fontFamily: DISPLAY, color: "#4a2f04", fontSize: 26, letterSpacing: 3, marginBottom: 12 }}>
          EXAMINER'S TIP
        </div>
        <div style={{ fontFamily: BODY, color: "#221300", fontSize: 30, lineHeight: 1.32 }}>{tip}</div>
      </div>
    </div>
  );
};

/** Recap checklist — points tick in one after another. */
export const RecapPoints: React.FC<{ readonly points: readonly string[]; readonly stagger?: number }> = ({ points, stagger = 0.55 }) => {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {points.map((point, i) => {
        return <RecapPoint key={point} point={point} delay={0.25 + i * stagger} />;
      })}
    </div>
  );
};

const RecapPoint: React.FC<{ readonly point: string; readonly delay: number }> = ({ point, delay }) => {
  const progress = useSpringIn(delay);
  return (
    <div style={{ ...riseIn(progress, 34), display: "flex", alignItems: "center", gap: 16 }}>
      <div
        style={{
          width: 40,
          height: 40,
          borderRadius: 20,
          background: "#1e9e5a",
          color: "#fff",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontFamily: DISPLAY,
          fontSize: 24,
        }}
      >
        ✓
      </div>
      <div style={{ fontFamily: BODY, color: "#ffffff", fontSize: 31 }}>{point}</div>
    </div>
  );
};

/**
 * Lesson progress tracker — gives viewers direction and a sense of completion.
 * items: labels; currentIndex: which is active (done before it, upcoming after).
 */
export const ProgressTracker: React.FC<{
  readonly items: readonly string[];
  readonly currentIndex: number;
}> = ({ items, currentIndex }) => {
  return (
    <div
      style={{
        position: "absolute",
        left: 34,
        top: 30,
        zIndex: 40,
        background: "rgba(6,20,36,0.78)",
        borderRadius: 16,
        padding: "14px 20px",
        border: "2px solid rgba(120,180,240,0.35)",
      }}
    >
      <div style={{ fontFamily: BODY, color: "#8fb8e2", fontSize: 14, letterSpacing: 3, marginBottom: 8 }}>
        TODAY'S LESSON
      </div>
      {items.map((item, i) => {
        const state = i < currentIndex ? "done" : i === currentIndex ? "current" : "next";
        return (
          <div key={item} style={{ display: "flex", alignItems: "center", gap: 10, marginTop: 4 }}>
            <div
              style={{
                width: 15,
                height: 15,
                borderRadius: 8,
                background: state === "done" ? "#1e9e5a" : state === "current" ? "#f5b139" : "transparent",
                border: state === "next" ? "2px solid #47678c" : "none",
              }}
            />
            <div
              style={{
                fontFamily: BODY,
                fontSize: 16.5,
                color: state === "done" ? "#7ea87f" : state === "current" ? "#ffffff" : "#5d7a99",
              }}
            >
              {item}
            </div>
          </div>
        );
      })}
    </div>
  );
};

/** Quiz options grid for knowledge checks — answer highlights after the countdown. */
export const QuizCard: React.FC<{
  readonly question: string;
  readonly options: readonly string[];
  readonly answer: string;
  readonly reveal: boolean;
  readonly delay?: number;
}> = ({ question, options, answer, reveal, delay = 0.15 }) => {
  const progress = useSpringIn(delay);
  return (
    <div style={{ ...riseIn(progress), width: 880 }}>
      <div
        style={{
          background: "rgba(8,31,52,0.94)",
          border: "4px solid #f5b139",
          borderRadius: 22,
          padding: "26px 36px",
          marginBottom: 22,
        }}
      >
        <div style={{ fontFamily: BODY, color: "#ffffff", fontSize: 32, lineHeight: 1.25 }}>{question}</div>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
        {options.map((opt, i) => {
          const letter = "ABCD"[i];
          const isAnswer = reveal && opt === answer;
          return (
            <div
              key={opt}
              style={{
                fontFamily: DISPLAY,
                fontSize: 30,
                padding: "16px 24px",
                borderRadius: 16,
                background: isAnswer ? "#1e9e5a" : "rgba(20,48,80,0.9)",
                border: isAnswer ? "3px solid #ffffff" : "3px solid #33598a",
                color: "#ffffff",
              }}
            >
              {letter}. {opt}
            </div>
          );
        })}
      </div>
    </div>
  );
};

/** Burned-in caption for the active narration line, bottom-safe. */
export const Caption: React.FC<{
  readonly text: string;
  readonly speaker: string;
  readonly color: string;
  readonly label: string;
}> = ({ text, speaker, color, label }) => {
  return (
    <div
      style={{
        position: "absolute",
        left: "50%",
        bottom: 34,
        transform: "translateX(-50%)",
        zIndex: 50,
        maxWidth: 700,
        background: "rgba(4,14,26,0.86)",
        borderRadius: 14,
        padding: "10px 22px",
      }}
    >
      <span style={{ fontFamily: DISPLAY, color, fontSize: 21, marginRight: 12 }}>{label}</span>
      <span style={{ fontFamily: BODY, color: "#ffffff", fontSize: 24 }}>{text}</span>
    </div>
  );
};

/** Misconception trap visual: the wrong approach in red (struck through once corrected)
 * beside the correct approach in green, which enters when the correction is spoken. */
export const MisconceptionCard: React.FC<{
  readonly wrong: { title: string; body: string; note?: string };
  readonly right: { title: string; body: string; note?: string };
  readonly corrected: boolean;
}> = ({ wrong, right, corrected }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const strike = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 16, stiffness: 140 } });
  const rightIn = spring({ frame: Math.max(0, frame - 14), fps, config: { damping: 18, stiffness: 120 } });
  const cardStyle = (border: string, bg: string): React.CSSProperties => ({
    width: 400,
    borderRadius: 18,
    border: `4px solid ${border}`,
    background: bg,
    padding: "22px 26px",
    position: "relative",
  });
  return (
    <div style={{ display: "flex", gap: 44, alignItems: "center" }}>
      <div style={{ ...cardStyle("#e8533f", "rgba(90,18,12,0.55)"), opacity: corrected ? 0.92 : 1 }}>
        <div style={{ fontFamily: DISPLAY, color: "#ff8a76", fontSize: 34, letterSpacing: 2, marginBottom: 12 }}>{wrong.title}</div>
        <div style={{ fontFamily: BODY, color: "#ffffff", fontSize: 30, fontWeight: 700, position: "relative" }}>
          {wrong.body}
          {corrected ? (
            <div
              style={{
                position: "absolute",
                left: -8,
                right: -8,
                top: "50%",
                height: 7,
                borderRadius: 4,
                background: "#e8533f",
                transform: `scaleX(${strike}) rotate(-2deg)`,
                transformOrigin: "left center",
              }}
            />
          ) : null}
        </div>
        {wrong.note && corrected ? <div style={{ fontFamily: BODY, color: "#ffb3a6", fontSize: 22, marginTop: 12 }}>{wrong.note}</div> : null}
        {corrected ? (
          <div
            style={{
              position: "absolute",
              top: -26,
              right: -26,
              width: 64,
              height: 64,
              borderRadius: 32,
              background: "#e8533f",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontFamily: DISPLAY,
              color: "#fff",
              fontSize: 40,
              transform: `scale(${strike})`,
              boxShadow: "0 4px 18px rgba(0,0,0,0.5)",
            }}
          >
            X
          </div>
        ) : null}
      </div>
      {corrected ? (
        <div style={{ ...cardStyle("#16a34a", "rgba(10,60,28,0.6)"), transform: `translateX(${(1 - rightIn) * 120}px) scale(${0.85 + 0.15 * rightIn})`, opacity: rightIn }}>
          <div style={{ fontFamily: DISPLAY, color: "#4ade80", fontSize: 34, letterSpacing: 2, marginBottom: 12 }}>{right.title}</div>
          <div style={{ fontFamily: BODY, color: "#ffffff", fontSize: 30, fontWeight: 700 }}>{right.body}</div>
          {right.note ? <div style={{ fontFamily: BODY, color: "#a7f3c7", fontSize: 22, marginTop: 12 }}>{right.note}</div> : null}
        </div>
      ) : null}
    </div>
  );
};

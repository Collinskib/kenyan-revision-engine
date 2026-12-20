import React from "react";
import { Audio } from "@remotion/media";
import { AbsoluteFill, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { scriptData } from "./generated/format-script";
import { CharacterSprite, speakerColors, speakerLabels } from "./components/Characters";
import {
  AnswerBadge,
  BigQuestionCard,
  BODY,
  Caption,
  CountdownRing,
  MisconceptionCard,
  DISPLAY,
  FONT_CSS,
  ProblemCard,
  ProgressTracker,
  QuizCard,
  RecapPoints,
  StepCard,
  TipCard,
} from "./components/cards";
import { SketchSteps } from "./components/sketch";
import { Environment } from "./components/environment";
import { FloatDemo } from "./components/floatdemo";
import { cameraPush, riseIn, slowDrift, useSpringIn } from "./components/motion";

const FontFaces = () => <style>{FONT_CSS(staticFile)}</style>;

type SceneTiming = {
  index: number;
  type: string;
  start: number;
  end: number;
  countdown_start: number | null;
  countdown_seconds: number;
};

// cast is dynamic per production (forged roster) — widen past the generated literals
const teacher: string = scriptData.characters.teacher;
const learner: string = scriptData.characters.learner;
const allLines = scriptData.timing.lines;

/** Warm classroom-style gradient backdrop that never sits fully still. */
const Backdrop: React.FC<{ readonly variant?: string }> = ({ variant = "default" }) => {
  const frame = useCurrentFrame();
  const drift = slowDrift(frame, 10, 300);
  const palettes: Record<string, [string, string, string]> = {
    default: ["#123e66", "#0c2a49", "#081c33"],
    challenge: ["#1a3d2b", "#0f2c1e", "#0a2015"],
    countdown: ["#3a2350", "#291839", "#1b1027"],
    solution: ["#123e66", "#0e3255", "#0a2440"],
    tip: ["#4a3a10", "#332908", "#241c05"],
    recap: ["#14424c", "#0e3138", "#0a2429"],
  };
  const [c1, c2, c3] = palettes[variant] ?? palettes.default;
  return (
    <AbsoluteFill>
      <div
        style={{
          position: "absolute",
          inset: -40,
          background: `linear-gradient(160deg,${c1} 0%,${c2} 55%,${c3} 100%)`,
          transform: `translate(${drift * 0.4}px,${drift * 0.25}px)`,
        }}
      />
      <svg width="1320" height="760" viewBox="0 0 1280 720" style={{ position: "absolute", inset: 0, opacity: 0.5 }}>
        {Array.from({ length: 7 }, (_, i) => (
          <circle
            key={i}
            cx={140 + i * 190 + slowDrift(frame + i * 40, 14, 340)}
            cy={90 + (i % 3) * 240}
            r={60 + (i % 3) * 40}
            fill="rgba(255,255,255,0.045)"
          />
        ))}
      </svg>
      {/* floor shadow strip grounding the characters */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          bottom: 0,
          height: 150,
          background: "linear-gradient(180deg,transparent,rgba(0,0,0,0.34))",
        }}
      />
    </AbsoluteFill>
  );
};

const backdropFor = (type: string): string => {
  if (type === "challenge") return "challenge";
  if (type === "thinking_pause") return "countdown";
  if (type === "progressive_solution") return "solution";
  if (type === "exam_tip") return "tip";
  if (type === "recap") return "recap";
  return "default";
};

/** Per-scene visual content, driven by scene.visual.kind. */
const SceneVisual: React.FC<{
  readonly scene: (typeof scriptData.scenes)[number];
  readonly timing: SceneTiming;
}> = ({ scene, timing }) => {
  const frame = useCurrentFrame(); // scene-local inside the Sequence
  const { fps } = useVideoConfig();
  const nowAbs = timing.start + frame / fps;
  const v = scene.visual as {
    kind: string;
    question?: string;
    problem?: string;
    context?: string;
    steps?: readonly { title: string; body: string; note?: string }[];
    answer?: string;
    tip?: string;
    points?: readonly string[];
    options?: readonly string[];
    cards?: readonly { title?: string; body: string; note?: string }[];
    text?: string;
    wrong?: { title: string; body: string; note?: string };
    right?: { title: string; body: string; note?: string };
    header?: string;
    demo?: { type: string; actors: readonly { prop: string; cue_step: number; behavior: "sink" | "float"; x: number; size?: number }[] };
  };

  if (v.kind === "big_question" && v.question) {
    return <BigQuestionCard question={v.question} />;
  }

  if (v.kind === "problem_card" && v.problem) {
    return <ProblemCard problem={v.problem} context={v.context} tag={direction?.environment === "market"} />;
  }

  if (v.kind === "countdown" && v.problem) {
    return (
      <>
        <ProblemCard problem={v.problem} compact />
        {timing.countdown_start != null ? (
          <div style={{ position: "absolute", left: "50%", top: "56%", transform: "translate(-50%,-50%)", zIndex: 32 }}>
            <CountdownRing secondsTotal={timing.countdown_seconds} startSec={(timing.countdown_start ?? 0) - timing.start} />
          </div>
        ) : null}
      </>
    );
  }

  if (v.kind === "sketch_steps" && v.steps) {
    // whiteboard style: a hand scribbles each step synced to its narration line
    const sceneLines = allLines.filter((l) => l.scene === timing.index);
    const overlay = direction?.scenes?.[timing.index]?.math_overlay;
    const first = sceneLines[0];
    return (
      <>
        <SketchSteps
          steps={v.steps}
          answer={v.answer}
          lineTimes={sceneLines}
          now={nowAbs}
          sceneStart={timing.start}
        />
        {overlay?.visual === "percentage_grid" && first ? (
          <PercentGrid percent={overlay.percent} now={nowAbs} windowStart={first.start} windowEnd={first.end} />
        ) : null}
      </>
    );
  }

  if (v.kind === "solution_steps" && v.steps) {
    // step i appears when its narration line starts; answer badge after the last line ends
    const sceneLines = allLines.filter((l) => l.scene === timing.index);
    const now = nowAbs;
    const zoom = cameraPush(frame, fps, 0, timing.end - timing.start, 1, 1.05);
    const overlay = direction?.scenes?.[timing.index]?.math_overlay;
    const firstLine = sceneLines[0];
    const gridEl = overlay?.visual === "percentage_grid" && firstLine ? (
      <PercentGrid percent={overlay.percent} now={nowAbs} windowStart={firstLine.start} windowEnd={firstLine.end} />
    ) : null;
    // show-don't-tell: curriculum demo spec animates the actual objects into a
    // water tank beside compressed step cards — the narration acts out visually
    const demoActors = (v.demo?.type === "float_sink" ? v.demo.actors : []).map((a) => {
      const line = sceneLines[a.cue_step];
      return { ...a, enterAt: line ? line.start : 9999 };
    });
    if (demoActors.length > 0) {
      return (
        <>
          {gridEl}
          <div style={{ position: "absolute", left: 36, top: 168, width: 430, zIndex: 30, transform: `scale(${zoom})`, transformOrigin: "0 0" }}>
            {v.steps.map((step, i) => {
              const line = sceneLines[i];
              const visible = line ? now >= line.start - 0.15 : false;
              if (!visible) return null;
              return <StepCard key={step.title} title={step.title} body={step.body} note={step.note} index={i} compact />;
            })}
          </div>
          <div style={{ position: "absolute", right: 36, top: 96, zIndex: 29 }}>
            <FloatDemo actors={demoActors} now={now} width={560} height={430} />
          </div>
          {v.answer && sceneLines.length > 0 && now >= sceneLines[sceneLines.length - 1].end + 0.15 ? (
            <div style={{ position: "absolute", left: 36, bottom: 150, zIndex: 31 }}>
              <div style={{ display: "inline-block", background: "#1d7a4f", color: "#fff", fontWeight: 800, fontSize: 26, padding: "10px 26px", borderRadius: 14, fontFamily: "Oswald, sans-serif", boxShadow: "0 6px 18px rgba(0,0,0,0.4)" }}>
                {v.answer}
              </div>
            </div>
          ) : null}
        </>
      );
    }
    return (
      <>
      {gridEl}
      <div
        style={{
          position: "absolute",
          left: "50%",
          top: "44%",
          transform: `translate(-50%,-50%) scale(${zoom})`,
          width: 920,
          zIndex: 30,
        }}
      >
        {v.steps.map((step, i) => {
          const line = sceneLines[i];
          const visible = line ? now >= line.start - 0.15 : false;
          if (!visible) return null;
          return <StepCard key={step.title} title={step.title} body={step.body} note={step.note} index={i} />;
        })}
        {v.answer && sceneLines.length > 0 && now >= sceneLines[sceneLines.length - 1].end + 0.15 ? (
          <div style={{ textAlign: "center", marginTop: 10 }}>
            <AnswerBadge answer={`YOU PAY ${v.answer}`} />
          </div>
        ) : null}
      </div>
      </>
    );
  }

  if (v.kind === "misconception_card" && v.wrong && v.right) {
    // correction line (last of setup/trap/correction) triggers strike + right-card entry
    const sceneLines = allLines.filter((l) => l.scene === timing.index);
    const correction = sceneLines[sceneLines.length - 1];
    const corrected = correction ? nowAbs >= correction.start - 0.1 : false;
    return (
      <div style={{ position: "absolute", left: "50%", top: "42%", transform: "translate(-50%,-50%)", zIndex: 30 }}>
        <MisconceptionCard wrong={v.wrong} right={v.right} corrected={corrected} />
      </div>
    );
  }

  if (v.kind === "tip_card" && v.tip) {
    return <TipCard tip={v.tip} />;
  }

  if (v.kind === "recap_points" && v.points) {
    return (
      <div style={{ position: "absolute", left: "50%", top: "42%", transform: "translate(-50%,-50%)", zIndex: 30 }}>
        <div style={{ fontFamily: DISPLAY, color: "#f5b139", fontSize: 40, marginBottom: 22, letterSpacing: 2 }}>
          {v.header ?? "REMEMBER THIS"}
        </div>
        <RecapPoints points={v.points} />
      </div>
    );
  }

  if (v.kind === "quiz_card" && v.question) {
    const now = nowAbs;
    const reveal = timing.countdown_start != null && now >= timing.countdown_start + timing.countdown_seconds + 0.4;
    return (
      <>
        <div style={{ position: "absolute", left: "44%", top: "42%", transform: "translate(-50%,-50%)", zIndex: 30 }}>
          <QuizCard question={v.question} options={v.options ?? []} answer={v.answer ?? ""} reveal={reveal} />
        </div>
        {timing.countdown_start != null ? (
          <div style={{ position: "absolute", right: 90, top: "30%", transform: "translateY(-50%)", zIndex: 34, width: 190 }}>
            <CountdownRing secondsTotal={timing.countdown_seconds} startSec={(timing.countdown_start ?? 0) - timing.start} size={190} />
          </div>
        ) : null}
      </>
    );
  }

  if (v.kind === "concept_cards" && v.cards) {
    return (
      <div
        style={{
          position: "absolute",
          left: "50%",
          top: "42%",
          transform: "translate(-50%,-50%)",
          zIndex: 30,
          display: "flex",
          flexDirection: "column",
          gap: 18,
          width: 880,
        }}
      >
        {v.cards.map((card, i) => (
          <ConceptCard key={card.body} title={card.title} body={card.body} note={card.note} delay={0.2 + i * 0.7} />
        ))}
      </div>
    );
  }

  if (v.kind === "scenario_card" && v.text) {
    return <ProblemCard problem={v.text} context="real life" />;
  }

  return null;
};

const ConceptCard: React.FC<{ readonly title?: string; readonly body: string; readonly note?: string; readonly delay: number }> = ({
  title,
  body,
  note,
  delay,
}) => {
  const progress = useSpringIn(delay);
  return (
    <div
      style={{
        ...riseIn(progress, 40),
        background: "rgba(8,31,52,0.94)",
        border: "3px solid #3f7fc4",
        borderRadius: 18,
        padding: "18px 28px",
      }}
    >
      {title ? <div style={{ fontFamily: DISPLAY, color: "#f5b139", fontSize: 22, marginBottom: 6 }}>{title}</div> : null}
      <div style={{ fontFamily: BODY, color: "#ffffff", fontSize: 30 }}>{body}</div>
      {note ? <div style={{ fontFamily: BODY, color: "#9fc7ef", fontSize: 22, marginTop: 4 }}>{note}</div> : null}
    </div>
  );
};

type Pose = { x: number; y: number; scale: number };

/**
 * Stage directions per scene type — characters must not freeze in one place all video.
 * Positions are for 1280x720 with ~300px sprites; scale adds depth. Transitions between
 * poses are eased over the first 0.8s of each scene, so movement reads as intentional
 * blocking rather than jump cuts.
 */
const STAGE_DIRECTIONS: Record<string, { teacher: Pose; learner: Pose }> = {
  hook: {
    teacher: { x: 120, y: 390, scale: 1.0 },
    learner: { x: 830, y: 400, scale: 1.0 },
  },
  challenge: {
    teacher: { x: 40, y: 395, scale: 0.94 },
    learner: { x: 950, y: 405, scale: 1.0 },
  },
  thinking_pause: {
    // learner's moment — spotlight center stage, teacher steps back
    teacher: { x: -40, y: 430, scale: 0.78 },
    learner: { x: 880, y: 395, scale: 1.08 },
  },
  progressive_solution: {
    // teacher presents the steps front-left, learner watches from right
    teacher: { x: 60, y: 385, scale: 1.04 },
    learner: { x: 965, y: 425, scale: 0.88 },
  },
  exam_tip: {
    teacher: { x: 100, y: 395, scale: 0.96 },
    learner: { x: 900, y: 420, scale: 0.9 },
  },
  knowledge_check: {
    // learner faces the quiz, teacher retreats to the side
    teacher: { x: -30, y: 420, scale: 0.82 },
    learner: { x: 940, y: 395, scale: 1.04 },
  },
  recap: {
    teacher: { x: 130, y: 390, scale: 0.98 },
    learner: { x: 850, y: 400, scale: 0.98 },
  },
  disagreement: {
    teacher: { x: 100, y: 395, scale: 1.0 },
    learner: { x: 850, y: 395, scale: 1.0 },
  },
  rapid_recap: {
    // energy beat — teacher front and big, rapid-fire delivery
    teacher: { x: 90, y: 380, scale: 1.1 },
    learner: { x: 950, y: 425, scale: 0.82 },
  },
  misconception_trap: {
    // learner steps forward into the trap; teacher watches from the side
    teacher: { x: -20, y: 415, scale: 0.86 },
    learner: { x: 870, y: 390, scale: 1.06 },
  },
  learner_explains: {
    // the learner's classroom takeover — center-front, teacher retreats small
    teacher: { x: -50, y: 430, scale: 0.72 },
    learner: { x: 820, y: 385, scale: 1.12 },
  },
  default: {
    teacher: { x: 80, y: 395, scale: 1.0 },
    learner: { x: 900, y: 400, scale: 1.0 },
  },
};

const TRANSITION_SEC = 0.8;

const ease = (t: number) => 1 - Math.pow(1 - t, 3);

const lerpPose = (a: Pose, b: Pose, t: number): Pose => ({
  x: a.x + (b.x - a.x) * t,
  y: a.y + (b.y - a.y) * t,
  scale: a.scale + (b.scale - a.scale) * t,
});

/** Characters move to per-scene positions with eased transitions; dimmed when silent all scene. */
const Stage: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const now = frame / fps;
  const scenes = scriptData.timing.scenes;
  const idx = scenes.findIndex((s) => now >= s.start && now < s.end);
  const scene = idx >= 0 ? scenes[idx] : null;
  if (!scene) return null;
  // widened to string: the generated module types scene types as literals of whatever
  // happens to be in THIS video, so literal comparisons break typecheck for other layouts
  const type: string = scriptData.scenes[scene.index].type;
  const baseTarget = STAGE_DIRECTIONS[type] ?? STAGE_DIRECTIONS.default;
  // viewer-experience adjustments nudge poses clear of captions — applied as deltas
  const ov = layoutOverrides[type] ?? {};
  const target = {
    teacher: { ...baseTarget.teacher, x: baseTarget.teacher.x + (ov.teacher?.dx ?? 0), y: baseTarget.teacher.y + (ov.teacher?.dy ?? 0) },
    learner: { ...baseTarget.learner, x: baseTarget.learner.x + (ov.learner?.dx ?? 0), y: baseTarget.learner.y + (ov.learner?.dy ?? 0) },
  };
  // pose of the previous scene (or initial) to glide from
  const prevType = idx > 0 ? scriptData.scenes[scenes[idx - 1].index].type : "default";
  const prevBase = STAGE_DIRECTIONS[prevType] ?? STAGE_DIRECTIONS.default;
  const ovPrev = layoutOverrides[prevType] ?? {};
  const prev = {
    teacher: { ...prevBase.teacher, x: prevBase.teacher.x + (ovPrev.teacher?.dx ?? 0), y: prevBase.teacher.y + (ovPrev.teacher?.dy ?? 0) },
    learner: { ...prevBase.learner, x: prevBase.learner.x + (ovPrev.learner?.dx ?? 0), y: prevBase.learner.y + (ovPrev.learner?.dy ?? 0) },
  };
  const intoScene = now - scene.start;
  const t = ease(Math.min(1, intoScene / TRANSITION_SEC));
  // crop clamp — a character may sink at most ~30px below the frame bottom (reads as
  // grounded); anything deeper reads as accidentally decapitated-at-the-knees. Lift
  // the pose just enough. Sprite heights: teacher 360, learner 350.
  const clampCrop = (p: Pose, spriteH: number): Pose => {
    const bottom = p.y + spriteH * p.scale;
    const overflow = bottom - 720;
    return overflow > 30 ? { ...p, y: p.y - (overflow - 30) } : p;
  };
  const teacherPose = clampCrop(lerpPose(prev.teacher, target.teacher, t), 360);
  const learnerPose = clampCrop(lerpPose(prev.learner, target.learner, t), 350);
  const sceneSpeakers: string[] = scriptData.scenes[scene.index].lines.map((l) => l.speaker);
  const teacherInScene = sceneSpeakers.includes(teacher);
  const learnerInScene = sceneSpeakers.includes(learner);
  // dimming non-speakers helps focus, but never dim the character the scene is
  // staged around: thinking_pause spotlights the learner's silent struggle and
  // learner_explains IS the learner — dimming them there reads as a rendering bug.
  // Base dim raised to 0.55 so silent listeners stay present rather than ghosting.
  const focusLearner = type === "thinking_pause" || type === "learner_explains" || type === "misconception_trap" || type === "knowledge_check";
  const teacherOpacity = teacherInScene ? 1 : 0.55;
  const learnerOpacity = learnerInScene || focusLearner ? 1 : 0.55;

  // celebration hop — the directed reaction when an answer lands or a quiz is revealed:
  // quick squash-stretch jump on the learner for ~0.9s. Transform-only, works on any sprite.
  let hop = 0;
  const celebrateWindows: number[] = [];
  for (const s of scriptData.timing.scenes) {
    const stype = scriptData.scenes[s.index].type;
    if (stype === "knowledge_check" && s.countdown_start != null) {
      celebrateWindows.push((s.countdown_start ?? 0) + s.countdown_seconds + 0.3);
    }
    if (stype === "progressive_solution") {
      const sl = allLines.filter((l) => l.scene === s.index);
      if (sl.length) celebrateWindows.push(sl[sl.length - 1].end - 0.2);
    }
  }
  for (const start of celebrateWindows) {
    const t = now - start;
    if (t >= 0 && t < 0.9) {
      hop = Math.abs(Math.sin(t * Math.PI * 2.2)) * 46 * (1 - t / 0.9);
      break;
    }
  }
  return (
    <>
      <CharacterSprite character={teacher} seconds={now} lines={allLines} x={teacherPose.x} y={teacherPose.y} scale={teacherPose.scale} width={360} height={360} opacity={teacherOpacity} />
      <CharacterSprite character={learner} seconds={now} lines={allLines} x={learnerPose.x} y={learnerPose.y - hop} scale={learnerPose.scale} width={350} height={350} flip opacity={learnerOpacity} />
    </>
  );
};

const Captions: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const now = frame / fps;
  const active = allLines.find((l) => now >= l.start && now <= l.end + 0.25);
  if (!active) return null;
  return (
    <Caption
      text={active.text}
      speaker={active.speaker}
      color={speakerColors[active.speaker] ?? "#ffffff"}
      label={speakerLabels[active.speaker] ?? active.speaker.toUpperCase()}
    />
  );
};

/** Progress index derived from distinct scene progress labels in order. */
const progressIndexAt = (now: number): number => {
  const labels: string[] = [];
  for (const s of scriptData.scenes) {
    const label = s.progress_label;
    if (label && !labels.includes(label)) labels.push(label);
  }
  const scene = scriptData.timing.scenes.find((s) => now >= s.start && now < s.end);
  if (!scene) return 0;
  const label = scriptData.scenes[scene.index].progress_label;
  const idx = labels.indexOf(label ?? "");
  const items = scriptData.progress_items.length;
  return Math.min(items - 1, Math.max(0, Math.round((idx / Math.max(1, labels.length - 1)) * (items - 1))));
};

const ProgressHud: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const now = frame / fps;
  // hide during the hook so the opening frame is clean
  if (now < scriptData.timing.scenes[0].end - 0.5) return null;
  return <ProgressTracker items={scriptData.progress_items} currentIndex={progressIndexAt(now)} />;
};

export const FormatVideo: React.FC = () => {
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ background: "#081c33" }}>
      <CameraRig>
      <FontFaces />
      {scriptData.timing.scenes.map((timing) => {
        const scene = scriptData.scenes[timing.index];
        const from = Math.round(timing.start * fps);
        const duration = Math.max(1, Math.round((timing.end - timing.start) * fps));
        const sd = direction?.scenes?.[timing.index];
        const env = direction?.environment;
        const inner = (
          <>
            {env && env !== "void" ? (
              <Environment
                env={env}
                palette={sd?.palette ?? "day"}
                shopkeeper={
                  direction?.shopkeeper && direction.shopkeeper.scenes.includes(scriptData.scenes[timing.index].type)
                    ? direction.shopkeeper.character
                    : null
                }
                shopkeeperLines={
                  direction?.shopkeeper
                    ? allLines
                        .filter((l) => l.scene === timing.index && l.speaker === direction.shopkeeper!.character)
                        .map((l) => ({ start: l.start, end: l.end }))
                    : []
                }
                sceneStart={timing.start}
              />
            ) : (
              <Backdrop variant={backdropFor(timing.type)} />
            )}
            {sd?.transition_in === "page_turn" ? (
              <PageTurnWrap>
                <SceneVisual scene={scene} timing={timing} />
              </PageTurnWrap>
            ) : (
              <SceneVisual scene={scene} timing={timing} />
            )}
            {sd?.transition_in === "pop_burst" ? <PopBurst /> : null}
            {sd?.transition_in === "spotlight" ? <Spotlight /> : null}
            {env && env !== "void" ? <Environment env={env} foreground /> : null}
            {sd?.transition_in === "environment_transform" ? <EnvironmentFlash /> : null}
            {sd?.transition_in === "character_wipe" ? <CharacterWipe /> : null}
          </>
        );
        return (
          <Sequence key={timing.index} from={from} durationInFrames={duration}>
            {inner}
          </Sequence>
        );
      })}
      <Stage />
      <ProgressHud />
      <Captions />
      {allLines.map((line) => (
        <Sequence key={line.id} from={Math.round(line.start * fps)} durationInFrames={Math.max(1, Math.ceil(line.duration * fps))}>
          <Audio src={staticFile(line.file)} />
        </Sequence>
      ))}
      <CountdownAudio />
      <DirectionalAudio />
      </CameraRig>
    </AbsoluteFill>
  );
};

/** Global camera: zooms the ENTIRE stage toward the reacting character at directed
 *  emotional beats — quiz reveals, answer moments — like a real camera push-in. */
const CameraRig: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const now = frame / fps;

  type Win = { start: number; ox: number; oy: number };
  const windows: Win[] = [];
  if (direction?.closeups) {
    for (const c of direction.closeups) {
      for (const s of scriptData.timing.scenes) {
        const stype = scriptData.scenes[s.index].type;
        if (stype !== c.scene_type) continue;
        let start: number | null = null;
        if (stype === "knowledge_check" && s.countdown_start != null) {
          // zoom AFTER the viewer has read the revealed answer, not during the reveal
          start = (s.countdown_start ?? 0) + s.countdown_seconds + 2.0;
        } else {
          const sl = allLines.filter((l) => l.scene === s.index);
          if (sl.length) start = sl[sl.length - 1].end - 0.4;
        }
        if (start != null) {
          const pose = (STAGE_DIRECTIONS[stype as keyof typeof STAGE_DIRECTIONS] ?? STAGE_DIRECTIONS.default).learner;
          // pull the zoom origin toward center stage — raw character positions sit too
          // close to frame edges, and a full zoom there crops the character out
          const ox = pose.x + 170;
          windows.push({ start, ox: ox * 0.72 + 640 * 0.28, oy: (pose.y + 140) * 0.8 + 360 * 0.2 });
        }
      }
    }
  }

  let scale = 1;
  let ox = 640;
  let oy = 500;
  for (const w of windows) {
    const t = now - w.start;
    let z = 0;
    if (t >= 0 && t < 0.45) z = t / 0.45;
    else if (t >= 0.45 && t < 2.2) z = 1;
    else if (t >= 2.2 && t < 2.8) z = 1 - (t - 2.2) / 0.6;
    if (z > 0) {
      const eased = z * z * (3 - 2 * z);
      scale = 1 + eased * 0.26;
      ox = w.ox;
      oy = w.oy;
      break;
    }
  }
  return (
    <div style={{ position: "absolute", inset: 0, transform: `scale(${scale})`, transformOrigin: `${ox}px ${oy}px` }}>
      {children}
    </div>
  );
};




// --- animation-direction consumption -------------------------------------------------
// The direction brief is embedded by generate_format_audio when direction.json exists.
// Older modules lack it — every consumer must tolerate undefined.

type LayoutOverrides = Record<string, Record<string, { dx?: number; dy?: number; reason?: string }>>;

type Direction = {
  environment?: string;
  scenes?: {
    scene_index: number;
    type: string;
    transition_in: string | null;
    sfx: { event: string; at: string }[];
    math_overlay?: { visual: string; percent: number; window: string };
    palette?: string;
  }[];
  reactions?: { scene_type: string; character: string; action: string }[];
  closeups?: { scene_type: string; focus: string; when: string }[];
  shopkeeper?: { character: string; scenes: string[] } | null;
};

const direction: Direction | undefined = (scriptData as unknown as { direction?: Direction }).direction;
// pose adjustments written by the viewer-experience agent — embedded at audio-gen time
const layoutOverrides: LayoutOverrides = (scriptData as unknown as { layout_overrides?: LayoutOverrides }).layout_overrides ?? {};

/** 10x10 percentage grid — math made physical: squares fill one-by-one during the
 *  conceptual step line, counter tracks "N out of 100". Per the direction brief's
 *  math_overlay on progressive_solution scenes. */
const PercentGrid: React.FC<{ percent: number; now: number; windowStart: number; windowEnd: number }> = ({ percent, now, windowStart, windowEnd }) => {
  const t = now - windowStart;
  if (t < -0.2 || now > windowEnd + 1.6) return null;
  const fillDuration = Math.min((windowEnd - windowStart) * 0.85, 3.2);
  const per = fillDuration / percent;
  const filled = Math.max(0, Math.min(percent, Math.floor((t - 0.3) / per)));
  const enter = t < 0.3 ? t / 0.3 : 1;
  const exit = now > windowEnd + 1.0 ? Math.max(0, 1 - (now - windowEnd - 1.0) / 0.6) : 1;
  const squares = [];
  for (let i = 0; i < 100; i++) {
    const isFilled = i < filled;
    // newest square pops slightly larger
    const isNewest = i === filled - 1;
    squares.push(
      <div
        key={i}
        style={{
          width: 24,
          height: 24,
          borderRadius: 4,
          background: isFilled ? "#f5b139" : "rgba(255,255,255,0.09)",
          border: isFilled ? "1.5px solid #ffd97a" : "1.5px solid rgba(255,255,255,0.18)",
          transform: isNewest ? "scale(1.25)" : "scale(1)",
          transition: "none",
        }}
      />,
    );
  }
  return (
    <div
      style={{
        position: "absolute",
        left: 30,
        top: 185,
        zIndex: 40,
        background: "rgba(8,15,26,0.92)",
        borderRadius: 18,
        border: "2px solid rgba(245,177,57,0.5)",
        padding: "18px 20px 14px",
        opacity: enter * exit,
        transform: `translateY(${(1 - enter) * 30}px) scale(${0.9 + enter * 0.1})`,
        width: 300,
      }}
    >
      <div style={{ fontFamily: "'Oswald',sans-serif", fontSize: 15, letterSpacing: 2, color: "#9db4c8", marginBottom: 10 }}>
        WHAT {percent}% MEANS
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(10, 24px)", gap: 3 }}>{squares}</div>
      <div style={{ fontFamily: "'Anton',sans-serif", fontSize: 30, color: "#ffffff", marginTop: 10 }}>
        {filled} <span style={{ color: "#9db4c8", fontSize: 22 }}>out of 100</span>
      </div>
    </div>
  );
};

/** Pop-burst: geometric burst when a question/concept enters — 400ms, consistent language. */
const PopBurst: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  if (t > 0.45) return null;
  const rays = 10;
  const items = [];
  for (let i = 0; i < rays; i++) {
    const angle = (i / rays) * Math.PI * 2;
    const dist = 40 + t * 560;
    const size = Math.max(0, 26 - t * 55);
    items.push(
      <div
        key={i}
        style={{
          position: "absolute",
          left: `calc(50% + ${Math.cos(angle) * dist}px)`,
          top: `calc(50% + ${Math.sin(angle) * dist}px)`,
          width: size,
          height: size,
          borderRadius: i % 2 ? size / 2 : 3,
          background: i % 3 === 0 ? "#f5b139" : i % 3 === 1 ? "#4ade80" : "#ffffff",
          opacity: Math.max(0, 1 - t * 2.4),
          transform: `translate(-50%,-50%) rotate(${angle}rad)`,
        }}
      />,
    );
  }
  return <div style={{ position: "absolute", inset: 0, zIndex: 45, pointerEvents: "none" }}>{items}</div>;
};

/** Spotlight: darken everything but the center when a critical moment starts. */
const Spotlight: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  if (t > 0.8) return null;
  const opacity = t < 0.25 ? t * 1.6 : Math.max(0, 0.4 - (t - 0.25) * 1.2);
  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        zIndex: 24,
        pointerEvents: "none",
        background: `radial-gradient(circle at 50% 42%, transparent 26%, rgba(3,10,20,${opacity}) 60%)`,
      }}
    />
  );
};

/** Page-turn: scene content swings in from the right like a turned page. */
const PageTurnWrap: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const dur = 0.45;
  const p = Math.min(1, t / dur);
  const eased = 1 - Math.pow(1 - p, 3);
  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        transform: `translateX(${(1 - eased) * 100}%) perspective(1200px) rotateY(${(1 - eased) * -18}deg)`,
        transformOrigin: "right center",
        opacity: 0.3 + eased * 0.7,
      }}
    >
      {children}
    </div>
  );
};

/** Environment transform: the world flashes and re-palettes — a warm flash that
 *  fades as the new scene's environment asserts itself. */
const EnvironmentFlash: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  if (t > 0.55) return null;
  const opacity = t < 0.12 ? t / 0.12 : Math.max(0, 1 - (t - 0.12) / 0.43);
  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        zIndex: 44,
        pointerEvents: "none",
        background: `linear-gradient(135deg, rgba(245,177,57,${0.85 * opacity}), rgba(74,222,128,${0.5 * opacity}))`,
      }}
    />
  );
};

/** Character-led wipe: a dark panel sweeps across the screen once, as if a
 *  character crossed the stage pulling the new scene behind them. */
const CharacterWipe: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const dur = 0.5;
  if (t > dur) return null;
  const p = t / dur;
  const eased = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
  const x = -30 + eased * 160; // percent across
  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        zIndex: 44,
        pointerEvents: "none",
        overflow: "hidden",
      }}
    >
      <div
        style={{
          position: "absolute",
          top: 0,
          bottom: 0,
          left: `${x - 60}%`,
          width: "60%",
          background: "linear-gradient(90deg, transparent, rgba(6,12,22,0.96) 35%, rgba(6,12,22,0.96) 65%, transparent)",
          transform: "skewX(-8deg)",
        }}
      />
    </div>
  );
};

/** Sound events directed per scene — positioned audio, layered under narration. */
const DirectionalAudio: React.FC = () => {
  const { fps } = useVideoConfig();
  if (!direction?.scenes) return null;
  const events: React.ReactNode[] = [];
  for (const sd of direction.scenes) {
    const timing = scriptData.timing.scenes[sd.scene_index];
    if (!timing) continue;
    for (const sfx of sd.sfx) {
      if (sfx.at === "scene_start") {
        events.push(
          <Sequence key={`sfx-${sd.scene_index}-${sfx.event}`} from={Math.round((timing.start + 0.05) * fps)} durationInFrames={Math.round(0.5 * fps)}>
            <Audio src={staticFile("audio/format/pop.wav")} volume={0.45} />
          </Sequence>,
        );
      }
      if (sfx.event === "correct_answer" && timing.countdown_start != null) {
        const reveal = (timing.countdown_start ?? 0) + timing.countdown_seconds + 0.3;
        events.push(
          <Sequence key={`sfx-reveal-${sd.scene_index}`} from={Math.round(reveal * fps)} durationInFrames={Math.round(0.9 * fps)}>
            <Audio src={staticFile("audio/format/success.wav")} volume={0.55} />
          </Sequence>,
        );
      }
      if (sfx.event === "celebration_boing" && sfx.at === "scene_start") {
        events.push(
          <Sequence key={`sfx-boing-${sd.scene_index}`} from={Math.round((timing.start + 0.1) * fps)} durationInFrames={Math.round(0.5 * fps)}>
            <Audio src={staticFile("audio/format/boing.wav")} volume={0.4} />
          </Sequence>,
        );
      }
      if (sfx.event === "discovery_chime") {
        // chime when the scene's final line ends — the answer/correction moment
        const sceneLines = allLines.filter((l) => l.scene === sd.scene_index);
        const lastLine = sceneLines[sceneLines.length - 1];
        if (lastLine) {
          events.push(
            <Sequence key={`sfx-chime-${sd.scene_index}`} from={Math.round((lastLine.end - 0.4) * fps)} durationInFrames={Math.round(0.8 * fps)}>
              <Audio src={staticFile("audio/format/chime.wav")} volume={0.45} />
            </Sequence>,
          );
        }
      }
      if (sfx.event === "pencil_writing") {
        // loop pencil sound over each step's writing window (mirrors SketchSteps timing)
        const sceneLines = allLines.filter((l) => l.scene === sd.scene_index);
        sceneLines.forEach((line, li) => {
          const writeStart = line.start + 0.15;
          const writeDur = Math.min((line.end - line.start) * 0.8, 2.8);
          if (writeDur > 0.4) {
            events.push(
              <Sequence key={`sfx-pencil-${sd.scene_index}-${li}`} from={Math.round(writeStart * fps)} durationInFrames={Math.round(writeDur * fps)}>
                <Audio src={staticFile("audio/format/pencil-loop.wav")} volume={0.35} loop />
              </Sequence>,
            );
          }
        });
      }
    }
  }
  return <>{events}</>;
};

const CountdownAudio: React.FC = () => {
  const { fps } = useVideoConfig();
  return (
    <>
      {scriptData.timing.scenes
        .filter((s) => s.countdown_start != null)
        .map((s) => {
          const start = s.countdown_start ?? 0;
          return (
            <React.Fragment key={`cd-${s.index}`}>
              {Array.from({ length: s.countdown_seconds }, (_, i) => (
                <Sequence key={i} from={Math.round((start + i) * fps)} durationInFrames={Math.round(0.2 * fps)}>
                  <Audio src={staticFile("audio/format/tick.wav")} volume={0.7} />
                </Sequence>
              ))}
              <Sequence from={Math.round((start + s.countdown_seconds) * fps)} durationInFrames={Math.round(0.6 * fps)}>
                <Audio src={staticFile("audio/format/ding.wav")} volume={0.8} />
              </Sequence>
            </React.Fragment>
          );
        })}
    </>
  );
};

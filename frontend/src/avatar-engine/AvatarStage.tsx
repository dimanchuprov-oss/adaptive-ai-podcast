"use client";

import { useEffect, useState } from "react";

type AvatarPose =
  | "neutral"
  | "speaking"
  | "explaining"
  | "greeting"
  | "smile"
  | "listening"
  | "thinking"
  | "pause"
  | "serious"
  | "surprised";

type AvatarCharacter = "ekaterina" | "alexander";

const ALL_POSES: AvatarPose[] = [
  "neutral",
  "speaking",
  "explaining",
  "greeting",
  "smile",
  "listening",
  "thinking",
  "pause",
  "serious",
  "surprised",
];

const SPEAKING_POSES = new Set<AvatarPose>([
  "speaking",
  "explaining",
  "smile",
  "serious",
  "surprised",
  "greeting",
]);

const LISTENING_POSES: Record<AvatarCharacter, AvatarPose[]> = {
  ekaterina: ["listening", "neutral", "thinking", "pause", "serious"],
  alexander: ["listening", "neutral", "thinking", "pause", "serious"],
};

function resolveInitialSpeakingPose(emotion: string): AvatarPose {
  if (SPEAKING_POSES.has(emotion as AvatarPose)) {
    return emotion as AvatarPose;
  }
  return "speaking";
}

export function AvatarStage({
  speakerId,
  speaking = false,
  emotion = "neutral",
  sessionState = "connected",
  isActiveSpeaker = false,
}: {
  speakerId: string;
  speaking?: boolean;
  emotion?: string;
  sessionState?: string;
  isActiveSpeaker?: boolean;
}) {
  const character: AvatarCharacter = speakerId === "ekaterina" ? "ekaterina" : "alexander";
  const isModerator = character === "ekaterina";
  const [pose, setPose] = useState<AvatarPose>("neutral");

  useEffect(() => {
    for (const candidate of ALL_POSES) {
      const preload = new window.Image();
      preload.src = `/avatars/reactions/${character}-${candidate}.webp`;
    }
  }, [character]);

  useEffect(() => {
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (speaking) {
      const startPose = resolveInitialSpeakingPose(emotion);
      const cycle = Array.from(
        new Set<AvatarPose>([startPose, "explaining", "speaking", "smile"]),
      );
      setPose(startPose);

      if (reducedMotion || cycle.length <= 1) return;
      let index = 0;
      const interval = window.setInterval(() => {
        index = (index + 1) % cycle.length;
        setPose(cycle[index]);
      }, 2600);
      return () => window.clearInterval(interval);
    }

    if (sessionState === "paused" || sessionState === "interrupted") {
      setPose("pause");
      return;
    }

    if (sessionState === "listening") {
      setPose("listening");
      return;
    }

    if (sessionState === "thinking") {
      setPose(isActiveSpeaker ? "thinking" : "listening");
      return;
    }

    const idlePoses: AvatarPose[] =
      sessionState === "connected"
        ? ["greeting", ...LISTENING_POSES[character]]
        : LISTENING_POSES[character];

    setPose(idlePoses[0]);
    if (reducedMotion) return;

    let poseIndex = 0;
    const interval = window.setInterval(() => {
      poseIndex = (poseIndex + 1) % idlePoses.length;
      setPose(idlePoses[poseIndex]);
    }, 5500);

    return () => window.clearInterval(interval);
  }, [character, emotion, isActiveSpeaker, sessionState, speaking]);

  const image = `/avatars/reactions/${character}-${pose}.webp`;
  const speakerState = speaking
    ? "speaking"
    : sessionState === "thinking" && isActiveSpeaker
      ? "thinking"
      : sessionState === "paused"
        ? "paused"
        : "listening";

  return (
    <div
      className={`avatar-placeholder${speaking ? " speaking" : ""}${isActiveSpeaker ? " active-speaker" : ""}`}
      aria-label={`Ведущий: ${isModerator ? "Екатерина" : "Александр"}${speaking ? " говорит" : " слушает"}`}
      data-pose={pose}
      data-character={character}
      data-speaker-state={speakerState}
      data-mouth-state={speaking ? "open" : "closed"}
      data-session-state={sessionState}
      data-emotion={emotion}
    >
      <img
        className={`avatar-figure${speaking ? " is-speaking" : " is-listening"}`}
        src={image}
        alt={isModerator ? "Екатерина — модератор" : "Александр — эксперт"}
      />
    </div>
  );
}

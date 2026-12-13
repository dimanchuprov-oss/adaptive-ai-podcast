import { useEffect, useState } from "react";

type AvatarPose =
  | "neutral"
  | "speaking"
  | "explaining"
  | "smile"
  | "listening"
  | "thinking"
  | "pause"
  | "serious";

type AvatarCharacter = "ekaterina" | "alexander";

const speakingPose: Record<AvatarCharacter, AvatarPose> = {
  ekaterina: "speaking",
  alexander: "speaking",
};

const listeningPoses: Record<AvatarCharacter, AvatarPose[]> = {
  ekaterina: ["neutral", "listening", "thinking", "pause", "serious"],
  alexander: ["neutral", "listening", "thinking", "pause", "serious"],
};

export function AvatarStage({
  speakerId,
  speaking = false,
}: {
  speakerId: string;
  speaking?: boolean;
}) {
  const character: AvatarCharacter = speakerId === "ekaterina" ? "ekaterina" : "alexander";
  const isModerator = character === "ekaterina";
  const [pose, setPose] = useState<AvatarPose>("neutral");

  useEffect(() => {
    const poses = listeningPoses[character];
    setPose(speaking ? speakingPose[character] : poses[0]);

    if (speaking) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }

    let poseIndex = 0;
    const interval = window.setInterval(() => {
      poseIndex = (poseIndex + 1) % poses.length;
      setPose(poses[poseIndex]);
    }, 6500);

    return () => window.clearInterval(interval);
  }, [character, speaking]);

  const image = `/avatars/reactions/${character}-${pose}.webp`;

  return (
    <div
      className={`avatar-placeholder${speaking ? " speaking" : ""}`}
      aria-label={`Ведущий: ${speakerId}${speaking ? " говорит" : " слушает"}`}
      data-pose={pose}
      data-character={character}
      data-speaker-state={speaking ? "speaking" : "listening"}
      data-mouth-state={speaking ? "open" : "closed"}
    >
      <img
        key={image}
        className={`avatar-figure${speaking ? " is-speaking" : " is-listening"}`}
        src={image}
        alt={isModerator ? "Екатерина — модератор" : "Александр — эксперт"}
      />
    </div>
  );
}

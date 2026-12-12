import { useEffect, useState } from "react";

type AvatarPose =
  | "greeting"
  | "neutral"
  | "speaking"
  | "explaining"
  | "smile"
  | "listening"
  | "thinking"
  | "pause"
  | "serious";

const speakingPoses: AvatarPose[] = ["speaking", "explaining", "speaking", "smile"];
const listeningPoses: AvatarPose[] = ["neutral", "listening", "neutral", "thinking", "pause", "serious"];

export function AvatarStage({
  speakerId,
  speaking = false,
}: {
  speakerId: string;
  speaking?: boolean;
}) {
  const isModerator = speakerId === "ekaterina";
  const character = isModerator ? "ekaterina" : "alexander";
  const [pose, setPose] = useState<AvatarPose>("greeting");

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setPose(speaking ? "speaking" : "neutral");
      return;
    }

    const poses = speaking ? speakingPoses : listeningPoses;
    let poseIndex = 0;
    setPose(speaking ? poses[0] : "greeting");

    const interval = window.setInterval(() => {
      poseIndex = (poseIndex + 1) % poses.length;
      setPose(poses[poseIndex]);
    }, speaking ? 1450 : 2800);

    return () => window.clearInterval(interval);
  }, [speakerId, speaking]);

  const image = `/avatars/reactions/${character}-${pose}.webp`;

  return (
    <div
      className={`avatar-placeholder${speaking ? " speaking" : ""}`}
      aria-label={`Ведущий: ${speakerId}${speaking ? " говорит" : " слушает"}`}
      data-pose={pose}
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

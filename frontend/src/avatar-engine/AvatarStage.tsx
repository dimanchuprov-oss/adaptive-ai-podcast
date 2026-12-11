export function AvatarStage({ speakerId, speaking = false, amplitude = 0 }: { speakerId: string; speaking?: boolean; amplitude?: number }) {
  const isModerator = speakerId === "ekaterina";
  const image = isModerator ? "/avatars/ekaterina-base.png" : "/avatars/alexander-base.png";
  return (
    <div
      className={`avatar-placeholder${speaking ? " speaking" : ""}`}
      aria-label={`Ведущий: ${speakerId}${speaking ? " говорит" : " слушает"}`}
      style={{ "--lip-amplitude": String(Math.max(0.08, amplitude)) } as React.CSSProperties}
    >
      <img src={image} alt={isModerator ? "Екатерина — модератор" : "Александр — эксперт"} />
      {speaking && <span className="lip-sync-bar" aria-hidden="true" />}
    </div>
  );
}

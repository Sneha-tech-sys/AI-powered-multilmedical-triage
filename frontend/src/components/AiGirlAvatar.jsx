// AI assistant avatar: an animated waving assistant (Pixabay GIF, free licence, see README).
// `wave` plays the animation; small inline avatars use a still frame so long chats stay calm.
export default function AiGirlAvatar({ className = "w-14 h-14", wave = true }) {
  return (
    <span
      aria-hidden="true"
      className={`${className} relative inline-block shrink-0 rounded-full overflow-hidden bg-gradient-to-br from-brand-50 to-mint-100 ring-2 ring-white shadow-md select-none`}
    >
      <img
        src={wave ? "/images/ai-assistant-face.webp" : "/images/ai-assistant-face-still.webp"}
        alt=""
        draggable="false"
        className="absolute inset-0 w-full h-full object-cover"
      />
    </span>
  );
}

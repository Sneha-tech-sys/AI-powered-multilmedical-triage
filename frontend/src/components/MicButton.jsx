import { Mic, MicOff, Square } from "lucide-react";

/** Large, accessible tap-to-talk button. size: "md" (inline in input bars) or "xl" (hero mic). */
export default function MicButton({ listening, supported = true, onClick, size = "md", label, disabled }) {
  const base =
    "relative shrink-0 inline-flex items-center justify-center rounded-full font-semibold transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed";
  const sizes = {
    md: "w-11 h-11 sm:w-12 sm:h-12",
    xl: "w-24 h-24 sm:w-28 sm:h-28",
  };
  const icon = size === "xl" ? "w-10 h-10 sm:w-12 sm:h-12" : "w-5 h-5";
  const colors = listening
    ? "bg-red-600 text-white mic-listening"
    : "bg-brand-600 text-white hover:bg-brand-700 shadow-sm";

  const aria = label || (listening ? "Stop listening" : "Tap and speak");

  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled || !supported}
      aria-label={aria}
      aria-pressed={listening}
      title={supported ? aria : "Voice input needs Chrome or Edge"}
      className={`${base} ${sizes[size]} ${colors}`}
    >
      {!supported ? (
        <MicOff className={icon} />
      ) : listening ? (
        <Square className={size === "xl" ? "w-9 h-9" : "w-4 h-4"} fill="currentColor" />
      ) : (
        <Mic className={icon} />
      )}
    </button>
  );
}

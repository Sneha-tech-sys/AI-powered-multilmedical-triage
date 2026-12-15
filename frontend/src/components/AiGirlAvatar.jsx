export default function AiGirlAvatar({ className = "w-14 h-14", wave = true }) {
  return (
    <svg
      viewBox="0 0 120 120"
      className={`${className} select-none overflow-visible`}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="aiBgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#EFF8F9" />
          <stop offset="100%" stopColor="#D6EEF1" />
        </linearGradient>
        <linearGradient id="aiCoatGrad" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#FFFFFF" />
          <stop offset="100%" stopColor="#F8FAFC" />
        </linearGradient>
        <linearGradient id="aiHairGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#3B232E" />
          <stop offset="100%" stopColor="#1F1219" />
        </linearGradient>
      </defs>

      {/* Soft circular backdrop */}
      <circle cx="60" cy="60" r="54" fill="url(#aiBgGrad)" stroke="#76C3CD" strokeWidth="2.5" />

      {/* Back hair */}
      <path
        d="M31 58 C29 33, 43 20, 60 20 C77 20, 91 33, 89 58 L87 82 C80 86, 72 86, 60 86 C48 86, 40 86, 33 82 Z"
        fill="url(#aiHairGrad)"
      />

      {/* Medical lab coat & rose inner top */}
      <path
        d="M27 104 C29 84, 42 76, 60 76 C78 76, 91 84, 93 104 Z"
        fill="url(#aiCoatGrad)"
        stroke="#AEDDE3"
        strokeWidth="1.5"
      />
      <path d="M51 77 L60 95 L69 77 Z" fill="#0B6E7C" />
      {/* Coat lapels */}
      <path d="M47 77 L56 95 L48 92 Z" fill="#FFFFFF" stroke="#E2E8F0" strokeWidth="1" />
      <path d="M73 77 L64 95 L72 92 Z" fill="#FFFFFF" stroke="#E2E8F0" strokeWidth="1" />

      {/* Stethoscope around neck */}
      <path
        d="M44 78 C44 90, 52 95, 60 95 C68 95, 76 90, 76 78"
        fill="none"
        stroke="#0A5865"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
      <circle cx="60" cy="98" r="3.5" fill="#0B6E7C" stroke="#FFFFFF" strokeWidth="1.2" />

      {/* Neck */}
      <rect x="54" y="67" width="12" height="12" rx="5" fill="#F6C8B6" />

      {/* Face */}
      <ellipse cx="60" cy="51" rx="20" ry="22" fill="#FCD7C7" />

      {/* Soft rosy cheeks */}
      <ellipse cx="47" cy="56" rx="4" ry="2.2" fill="#76C3CD" opacity="0.55" />
      <ellipse cx="73" cy="56" rx="4" ry="2.2" fill="#76C3CD" opacity="0.55" />

      {/* Front hair bangs & side strands */}
      <path
        d="M39 46 C40 28, 52 22, 62 22 C73 22, 81 30, 81 46 C75 37, 68 34, 60 35 C52 34, 44 38, 39 46 Z"
        fill="url(#aiHairGrad)"
      />
      {/* Cute rose medical headband with tiny heart */}
      <path
        d="M39 40 C46 27, 74 27, 81 40"
        fill="none"
        stroke="#0B6E7C"
        strokeWidth="3.5"
        strokeLinecap="round"
      />
      <circle cx="75" cy="31" r="4.5" fill="#0B6E7C" stroke="#FFFFFF" strokeWidth="1.2" />

      {/* Blinking eyes */}
      <g className="animate-ai-blink">
        <ellipse cx="52" cy="51" rx="2.6" ry="3.2" fill="#1E293B" />
        <ellipse cx="68" cy="51" rx="2.6" ry="3.2" fill="#1E293B" />
        <circle cx="52.8" cy="49.8" r="0.9" fill="#FFFFFF" />
        <circle cx="68.8" cy="49.8" r="0.9" fill="#FFFFFF" />
      </g>

      {/* Warm friendly smile */}
      <path
        d="M54 60 Q60 65.5 66 60"
        fill="none"
        stroke="#0C4752"
        strokeWidth="2.2"
        strokeLinecap="round"
      />

      {/* Left resting arm */}
      <path
        d="M34 86 C29 91, 28 97, 31 102"
        fill="none"
        stroke="#FFFFFF"
        strokeWidth="7"
        strokeLinecap="round"
      />

      {/* Right waving / shaking hand ("Hey!") */}
      <g className={wave ? "animate-ai-wave" : ""}>
        {/* Sleeve */}
        <path
          d="M84 85 L97 70"
          fill="none"
          stroke="#FFFFFF"
          strokeWidth="8.5"
          strokeLinecap="round"
        />
        <path
          d="M84 85 L97 70"
          fill="none"
          stroke="#AEDDE3"
          strokeWidth="1.2"
          strokeLinecap="round"
        />
        {/* Hand & fingers */}
        <circle cx="101" cy="64" r="6" fill="#FCD7C7" />
        <path
          d="M97 60 L95 54 M100 58 L100 51.5 M103.5 59 L105 53 M106 62 L109 58"
          stroke="#FCD7C7"
          strokeWidth="2.5"
          strokeLinecap="round"
        />
        {/* Tiny motion wave arcs */}
        {wave && (
          <path
            d="M110 50 Q114 55 111 61"
            fill="none"
            stroke="#0B6E7C"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        )}
      </g>
    </svg>
  );
}

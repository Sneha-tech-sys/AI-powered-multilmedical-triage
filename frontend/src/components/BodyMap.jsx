import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Info } from "lucide-react";
import { useChat } from "../context/ChatContext";

const BODY_PARTS = [
  {
    id: "head",
    name: "Head",
    conditions: "Migraine, Tension headache, Sinusitis",
    prompt: "I have pain in my head",
    tooltipPos: { top: "4%", left: "66%" },
  },
  {
    id: "eyes",
    name: "Eyes",
    conditions: "Eye strain, Conjunctivitis, Blurred vision",
    prompt: "I have discomfort in my eyes",
    tooltipPos: { top: "10%", left: "66%" },
  },
  {
    id: "throat",
    name: "Throat",
    conditions: "Tonsillitis, Sore throat, Pharyngitis",
    prompt: "I have pain in my throat",
    tooltipPos: { top: "17%", left: "66%" },
  },
  {
    id: "chest",
    name: "Chest",
    conditions: "Asthma, Bronchitis, Chest pain",
    prompt: "I have pain in my chest",
    tooltipPos: { top: "26%", left: "68%" },
  },
  {
    id: "heart",
    name: "Heart",
    conditions: "Hypertension, Arrhythmia, Angina",
    prompt: "I am experiencing chest tightness or heart palpitations",
    tooltipPos: { top: "29%", left: "68%" },
  },
  {
    id: "stomach",
    name: "Stomach",
    conditions: "Gastritis, Acid reflux, Abdominal pain",
    prompt: "I have pain in my stomach",
    tooltipPos: { top: "41%", left: "68%" },
  },
  {
    id: "back",
    name: "Back",
    conditions: "Lumbar strain, Herniated disc, Posture pain",
    prompt: "I have pain in my back",
    tooltipPos: { top: "36%", left: "6%" },
  },
  {
    id: "right_arm",
    name: "Right Arm",
    conditions: "Shoulder strain, Tendinitis, Carpal tunnel",
    prompt: "I have pain in my right arm",
    tooltipPos: { top: "33%", left: "4%" },
  },
  {
    id: "left_arm",
    name: "Left Arm",
    conditions: "Muscle strain, Joint pain, Nerve tingling",
    prompt: "I have pain in my left arm",
    tooltipPos: { top: "33%", left: "72%" },
  },
  {
    id: "right_leg",
    name: "Right Leg",
    conditions: "Knee arthritis, Ligament sprain, Muscle cramp",
    prompt: "I have pain in my right leg",
    tooltipPos: { top: "66%", left: "8%" },
  },
  {
    id: "left_leg",
    name: "Left Leg",
    conditions: "Sciatica, Joint stiffness, Varicose veins",
    prompt: "I have pain in my left leg",
    tooltipPos: { top: "66%", left: "66%" },
  },
];

const PART_MAP = Object.fromEntries(BODY_PARTS.map((p) => [p.id, p]));

export default function BodyMap() {
  const [activeId, setActiveId] = useState(null);
  const navigate = useNavigate();
  const { setPrefilledPrompt, setWidgetOpen } = useChat();

  const activePart = activeId ? PART_MAP[activeId] : null;

  const handleSelect = (partId) => {
    const part = PART_MAP[partId];
    if (!part) return;
    setPrefilledPrompt(part.prompt);
    setWidgetOpen(false);
    navigate("/chat", { state: { prefilledPrompt: part.prompt } });
  };

  const handleKeyDown = (e, partId) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      handleSelect(partId);
    }
  };

  const regionProps = (partId) => {
    const isActive = activeId === partId;
    const part = PART_MAP[partId];
    return {
      role: "button",
      tabIndex: 0,
      "aria-label": `${part.name}: ${part.conditions}. Click to consult AI`,
      onMouseEnter: () => setActiveId(partId),
      onMouseLeave: () => setActiveId((curr) => (curr === partId ? null : curr)),
      onFocus: () => setActiveId(partId),
      onBlur: () => setActiveId((curr) => (curr === partId ? null : curr)),
      onClick: () => handleSelect(partId),
      onKeyDown: (e) => handleKeyDown(e, partId),
      className: "cursor-pointer outline-none transition-all duration-200",
      stroke: isActive ? "#E11D6C" : "#475569",
      strokeWidth: isActive ? 2.6 : 1.5,
      fill: isActive ? "#FCE7F3" : "#FFFFFF",
    };
  };

  return (
    <div className="bg-white border border-rose-100 rounded-2xl shadow-sm p-5 sm:p-6">
      <div className="flex items-center justify-between mb-3">
        <div>
          <h3 className="font-heading font-semibold text-base text-slate-800">
            Interactive Symptom Body Map
          </h3>
          <p className="text-xs text-slate-500">
            Hover any area to preview conditions &bull; Click to start AI triage
          </p>
        </div>
        <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#E11D6C] bg-[#FDF2F6] px-2.5 py-1 rounded-full border border-rose-200">
          <Info className="w-3.5 h-3.5" />
          11 Regions
        </span>
      </div>

      {/* Relative SVG Container + Smooth 200ms Tooltip */}
      <div className="relative flex justify-center items-center py-2">
        {/* Tooltip */}
        <div
          role="tooltip"
          style={
            activePart
              ? { top: activePart.tooltipPos.top, left: activePart.tooltipPos.left }
              : { top: "4%", left: "50%" }
          }
          className={`pointer-events-none absolute z-20 w-48 sm:w-52 bg-white border border-rose-200 rounded-xl shadow-md p-2.5 transition-opacity duration-200 ${
            activePart ? "opacity-100" : "opacity-0"
          }`}
        >
          {activePart && (
            <>
              <div className="flex items-center justify-between gap-2">
                <span className="font-heading font-semibold text-xs text-[#E11D6C]">
                  {activePart.name}
                </span>
                <span className="text-[10px] text-slate-400">Click to ask AI</span>
              </div>
              <p className="text-[11px] text-slate-600 mt-1 leading-snug">
                {activePart.conditions}
              </p>
            </>
          )}
        </div>

        <svg
          viewBox="0 0 320 470"
          className="w-full max-w-[290px] h-auto select-none"
          aria-label="Interactive front-facing human body illustration"
        >
          {/* Subtle medical grid background circle */}
          <circle cx="160" cy="235" r="145" fill="#F8FAFC" stroke="#E2E8F0" strokeWidth="1" />

          {/* Back / Spine Callout Region (Dorsal indicator) */}
          <g {...regionProps("back")}>
            <rect x="24" y="132" width="52" height="58" rx="8" />
            <line x1="76" y1="161" x2="112" y2="161" strokeDasharray="3 3" strokeWidth="1.4" />
            <path d="M50 143 v36 M43 150 h14 M43 161 h14 M43 172 h14" fill="none" strokeWidth="1.4" />
            <text
              x="50"
              y="204"
              textAnchor="middle"
              fill={activeId === "back" ? "#E11D6C" : "#475569"}
              stroke="none"
              fontSize="10"
              fontWeight="600"
            >
              Back / Spine
            </text>
          </g>

          {/* Head */}
          <path
            d="M160 20 C140 20, 128 36, 128 56 C128 76, 141 90, 160 90 C179 90, 192 76, 192 56 C192 36, 180 20, 160 20 Z"
            {...regionProps("head")}
          />

          {/* Eyes */}
          <g {...regionProps("eyes")}>
            <ellipse cx="147" cy="53" rx="7" ry="4.2" />
            <ellipse cx="173" cy="53" rx="7" ry="4.2" />
            <circle cx="147" cy="53" r="1.8" fill={activeId === "eyes" ? "#E11D6C" : "#475569"} stroke="none" />
            <circle cx="173" cy="53" r="1.8" fill={activeId === "eyes" ? "#E11D6C" : "#475569"} stroke="none" />
          </g>

          {/* Throat / Neck */}
          <path
            d="M147 89 L147 109 L173 109 L173 89 Q160 94 147 89 Z"
            {...regionProps("throat")}
          />

          {/* Right Arm (Viewer's Left) */}
          <path
            d="M114 114 C100 116, 94 128, 90 152 L82 214 C80 226, 84 242, 91 245 C98 247, 102 234, 104 220 L113 158 L116 128 Z"
            {...regionProps("right_arm")}
          />

          {/* Left Arm (Viewer's Right) */}
          <path
            d="M206 114 C220 116, 226 128, 230 152 L238 214 C240 226, 236 242, 229 245 C222 247, 218 234, 216 220 L207 158 L204 128 Z"
            {...regionProps("left_arm")}
          />

          {/* Chest (Upper Torso) */}
          <path
            d="M147 109 L116 114 L114 186 L206 186 L204 114 L173 109 Z"
            {...regionProps("chest")}
          />

          {/* Heart (Anatomical left-chest zone inside Chest) */}
          <path
            d="M174 134 C170 128, 161 130, 161 138 C161 146, 174 156, 174 156 C174 156, 187 146, 187 138 C187 130, 178 128, 174 134 Z"
            {...regionProps("heart")}
            fill={activeId === "heart" ? "#FCE7F3" : "#FEF2F2"}
            stroke={activeId === "heart" ? "#E11D6C" : "#DC2626"}
          />

          {/* Stomach / Abdomen */}
          <path
            d="M114 186 L206 186 L202 252 C200 264, 186 270, 160 270 C134 270, 120 264, 118 252 Z"
            {...regionProps("stomach")}
          />
          {/* Subtle medical abdomen contour line */}
          <path
            d="M142 212 Q160 220 178 212"
            fill="none"
            stroke="#CBD5E1"
            strokeWidth="1.2"
            pointerEvents="none"
          />

          {/* Right Leg (Viewer's Left) */}
          <path
            d="M118 258 L158 270 L153 360 L147 434 C146 444, 134 446, 130 436 L124 356 L116 286 Z"
            {...regionProps("right_leg")}
          />

          {/* Left Leg (Viewer's Right) */}
          <path
            d="M202 258 L162 270 L167 360 L173 434 C174 444, 186 446, 190 436 L196 356 L204 286 Z"
            {...regionProps("left_leg")}
          />
        </svg>
      </div>

      {/* Accessible Quick-Select Body Region Buttons */}
      <div className="mt-3 pt-3 border-t border-gray-100">
        <p className="text-[11px] font-medium text-slate-500 mb-2">Quick-select body region:</p>
        <div className="flex flex-wrap gap-1.5">
          {BODY_PARTS.map((part) => {
            const isActive = activeId === part.id;
            return (
              <button
                key={part.id}
                type="button"
                onMouseEnter={() => setActiveId(part.id)}
                onMouseLeave={() => setActiveId(null)}
                onFocus={() => setActiveId(part.id)}
                onBlur={() => setActiveId(null)}
                onClick={() => handleSelect(part.id)}
                className={`px-3 py-1 rounded-full text-xs font-medium border transition-all duration-200 ${
                  isActive
                    ? "border-[#E11D6C] bg-[#FDF2F6] text-[#E11D6C]"
                    : "border-rose-100 bg-[#FFF9FB] text-slate-700 hover:border-[#E11D6C] hover:text-[#E11D6C]"
                }`}
              >
                {part.name}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}

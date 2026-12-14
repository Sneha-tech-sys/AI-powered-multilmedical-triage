import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity, Info } from "lucide-react";
import { useChat } from "../context/ChatContext";

const BODY_PARTS = [
  {
    id: "head",
    name: "Head",
    conditions: "Migraine, Tension headache, Sinusitis",
    prompt: "I have pain in my head",
    tooltipPos: { top: "4%", left: "60%" },
    center: { x: 200, y: 68 },
  },
  {
    id: "eyes",
    name: "Eyes",
    conditions: "Eye strain, Conjunctivitis, Blurred vision",
    prompt: "I have discomfort in my eyes",
    tooltipPos: { top: "11%", left: "60%" },
    center: { x: 200, y: 84 },
  },
  {
    id: "throat",
    name: "Throat / Neck",
    conditions: "Tonsillitis, Sore throat, Pharyngitis",
    prompt: "I have pain in my throat",
    tooltipPos: { top: "18%", left: "60%" },
    center: { x: 200, y: 128 },
  },
  {
    id: "chest",
    name: "Chest",
    conditions: "Asthma, Bronchitis, Chest pain",
    prompt: "I have pain in my chest",
    tooltipPos: { top: "26%", left: "62%" },
    center: { x: 200, y: 184 },
  },
  {
    id: "heart",
    name: "Heart",
    conditions: "Hypertension, Arrhythmia, Angina",
    prompt: "I am experiencing chest tightness or heart palpitations",
    tooltipPos: { top: "29%", left: "62%" },
    center: { x: 218, y: 190 },
  },
  {
    id: "stomach",
    name: "Stomach / Abdomen",
    conditions: "Gastritis, Acid reflux, Abdominal pain",
    prompt: "I have pain in my stomach",
    tooltipPos: { top: "41%", left: "62%" },
    center: { x: 200, y: 262 },
  },
  {
    id: "back",
    name: "Back / Spine",
    conditions: "Lumbar strain, Herniated disc, Posture pain",
    prompt: "I have pain in my back",
    tooltipPos: { top: "36%", left: "4%" },
    center: { x: 56, y: 218 },
  },
  {
    id: "right_arm",
    name: "Right Arm",
    conditions: "Shoulder strain, Tendinitis, Carpal tunnel",
    prompt: "I have pain in my right arm",
    tooltipPos: { top: "34%", left: "4%" },
    center: { x: 132, y: 238 },
  },
  {
    id: "left_arm",
    name: "Left Arm",
    conditions: "Muscle strain, Joint pain, Nerve tingling",
    prompt: "I have pain in my left arm",
    tooltipPos: { top: "34%", left: "62%" },
    center: { x: 268, y: 238 },
  },
  {
    id: "right_leg",
    name: "Right Leg",
    conditions: "Knee arthritis, Ligament sprain, Muscle cramp",
    prompt: "I have pain in my right leg",
    tooltipPos: { top: "66%", left: "6%" },
    center: { x: 172, y: 425 },
  },
  {
    id: "left_leg",
    name: "Left Leg",
    conditions: "Sciatica, Joint stiffness, Varicose veins",
    prompt: "I have pain in my left leg",
    tooltipPos: { top: "66%", left: "60%" },
    center: { x: 228, y: 425 },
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
      "data-id": partId,
      "data-name": part.name,
      "aria-label": `${part.name}: ${part.conditions}. Click to consult AI`,
      onMouseEnter: () => setActiveId(partId),
      onMouseLeave: () => setActiveId((curr) => (curr === partId ? null : curr)),
      onFocus: () => setActiveId(partId),
      onBlur: () => setActiveId((curr) => (curr === partId ? null : curr)),
      onClick: () => handleSelect(partId),
      onKeyDown: (e) => handleKeyDown(e, partId),
      className: `cursor-pointer outline-none transition-all duration-200 ${
        isActive ? "body-part-active" : ""
      }`,
      stroke: isActive ? "#E11D6C" : "transparent",
      strokeWidth: isActive ? 2.5 : 0,
      fill: isActive ? "rgba(225, 29, 108, 0.28)" : "rgba(225, 29, 108, 0.01)",
    };
  };

  return (
    <div className="bg-white border border-rose-100 rounded-2xl shadow-sm p-5 sm:p-6">
      <div className="flex items-center justify-between gap-2 mb-3">
        <div>
          <h3 className="font-heading font-semibold text-base text-slate-900">
            Interactive Symptom Body Map
          </h3>
          <p className="text-xs text-slate-500">
            Hover any body part to see its name &amp; conditions &bull; Click to start AI triage
          </p>
        </div>
        <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#E11D6C] bg-[#FDF2F6] px-2.5 py-1 rounded-full border border-rose-200 shrink-0">
          <Info className="w-3.5 h-3.5" />
          11 Regions
        </span>
      </div>

      {/* Live Hovered Body Part Name Banner */}
      <div className="mb-2 h-8 flex items-center justify-center">
        {activePart ? (
          <div className="inline-flex items-center gap-2 px-4 py-1 rounded-full bg-[#FDF2F6] border border-rose-200 text-xs font-semibold text-[#E11D6C] shadow-sm transition-all duration-200">
            <Activity className="w-3.5 h-3.5 animate-pulse" />
            <span>{activePart.name}</span>
          </div>
        ) : (
          <span className="text-[11px] text-slate-400">
            Hover over the human body to highlight a region
          </span>
        )}
      </div>

      {/* Real Human Image + Aligned Interactive SVG Overlay */}
      <div className="relative flex justify-center items-center py-1">
        {/* Tooltip */}
        <div
          role="tooltip"
          style={
            activePart
              ? { top: activePart.tooltipPos.top, left: activePart.tooltipPos.left }
              : { top: "4%", left: "50%" }
          }
          className={`pointer-events-none absolute z-20 w-44 sm:w-52 bg-white border border-rose-200 rounded-xl shadow-lg p-2.5 transition-all duration-200 ${
            activePart ? "opacity-100 scale-100" : "opacity-0 scale-95"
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

        <div className="relative w-full max-w-[300px] aspect-[2/3] rounded-2xl overflow-hidden bg-white">
          <img
            src="/images/human-body.jpg"
            alt="Interactive human body anatomy"
            className="w-full h-full object-contain select-none pointer-events-none"
          />

          <svg
            viewBox="0 0 400 600"
            className="absolute inset-0 w-full h-full select-none"
            aria-label="Interactive human body hotspots"
          >
            {/* Back / Spine Dorsal Callout */}
            <g {...regionProps("back")}>
              <rect
                x="24"
                y="186"
                width="64"
                height="64"
                rx="12"
                fill={activeId === "back" ? "rgba(225, 29, 108, 0.22)" : "#FFF5F8"}
                stroke={activeId === "back" ? "#E11D6C" : "#FBCFE8"}
                strokeWidth={activeId === "back" ? 2.4 : 1.3}
              />
              <line
                x1="88"
                y1="218"
                x2="152"
                y2="218"
                stroke="#E11D6C"
                strokeDasharray="3 3"
                strokeWidth="1.3"
                opacity="0.7"
              />
              <path
                d="M56 196 v44 M49 205 h14 M49 218 h14 M49 231 h14"
                fill="none"
                stroke="#E11D6C"
                strokeWidth="1.6"
              />
              <text
                x="56"
                y="264"
                textAnchor="middle"
                fill={activeId === "back" ? "#E11D6C" : "#64748B"}
                stroke="none"
                fontSize="11"
                fontWeight="600"
              >
                Back / Spine
              </text>
            </g>

            {/* Head */}
            <ellipse cx="200" cy="80" rx="28" ry="34" {...regionProps("head")} />

            {/* Eyes */}
            <rect x="176" y="74" width="48" height="18" rx="9" {...regionProps("eyes")} />

            {/* Throat / Neck */}
            <rect x="180" y="114" width="40" height="32" rx="10" {...regionProps("throat")} />

            {/* Right Arm (Viewer's Left) */}
            <path
              d="M150 144 L126 164 L112 275 L108 352 L134 356 L146 270 L156 192 Z"
              {...regionProps("right_arm")}
            />

            {/* Left Arm (Viewer's Right) */}
            <path
              d="M250 144 L274 164 L288 275 L292 352 L266 356 L254 270 L244 192 Z"
              {...regionProps("left_arm")}
            />

            {/* Chest */}
            <path
              d="M156 144 L244 144 L246 226 L154 226 Z"
              {...regionProps("chest")}
            />

            {/* Heart */}
            <path
              d="M218 176 C214 168, 203 171, 203 181 C203 190, 218 202, 218 202 C218 202, 233 190, 233 181 C233 171, 222 168, 218 176 Z"
              {...regionProps("heart")}
              fill={activeId === "heart" ? "rgba(225, 29, 108, 0.55)" : "rgba(225, 29, 108, 0.16)"}
              stroke="#E11D6C"
              strokeWidth={activeId === "heart" ? 2.5 : 1.5}
            />

            {/* Stomach / Abdomen */}
            <path
              d="M154 226 L246 226 L248 302 L152 302 Z"
              {...regionProps("stomach")}
            />

            {/* Right Leg (Viewer's Left) */}
            <path
              d="M148 312 L198 312 L194 452 L188 570 L156 570 L150 452 Z"
              {...regionProps("right_leg")}
            />

            {/* Left Leg (Viewer's Right) */}
            <path
              d="M202 312 L252 312 L250 452 L244 570 L212 570 L206 452 Z"
              {...regionProps("left_leg")}
            />

            {/* Subtle clickable hotspot markers */}
            {BODY_PARTS.filter((p) => p.id !== "back" && p.id !== "heart").map((part) => (
              <circle
                key={part.id}
                cx={part.center.x}
                cy={part.center.y}
                r={activeId === part.id ? 6 : 4}
                fill={activeId === part.id ? "#E11D6C" : "rgba(225, 29, 108, 0.65)"}
                stroke="#FFFFFF"
                strokeWidth="1.5"
                pointerEvents="none"
              />
            ))}

            {/* Animated radar pulse ring on hovered body part */}
            {activePart && (
              <circle
                cx={activePart.center.x}
                cy={activePart.center.y}
                r="20"
                fill="none"
                stroke="#E11D6C"
                strokeWidth="2.2"
                pointerEvents="none"
                className="body-scan-ring"
              />
            )}
          </svg>
        </div>
      </div>

      {/* Accessible Quick-Select Body Region Buttons */}
      <div className="mt-3 pt-3 border-t border-rose-100">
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
                    ? "border-[#E11D6C] bg-[#E11D6C] text-white shadow-sm"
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

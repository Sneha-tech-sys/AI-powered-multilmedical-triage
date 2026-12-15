/** Hospital logo mark: medical cross with a heartbeat line, on a teal tile. */
export default function BrandMark({ className = "w-10 h-10" }) {
  return (
    <svg viewBox="0 0 40 40" className={className} aria-hidden="true">
      <defs>
        <linearGradient id="bm-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#178696" />
          <stop offset="1" stopColor="#0A5865" />
        </linearGradient>
      </defs>
      <rect width="40" height="40" rx="11" fill="url(#bm-g)" />
      <path d="M16 9h8v7h7v8h-7v7h-8v-7H9v-8h7z" fill="#fff" opacity="0.96" />
      <path
        d="M10.5 20h5l1.8-3.5 3 7 2-5.5 1.4 2h5.8"
        fill="none"
        stroke="#0B6E7C"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

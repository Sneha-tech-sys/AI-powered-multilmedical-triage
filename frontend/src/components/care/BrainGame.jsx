import { useEffect, useState } from "react";
import { Brain, RotateCcw, Trophy } from "lucide-react";
import { BigButton, Card } from "./ui";

const SYMBOLS = ["🌻", "🍎", "🐘", "🪔", "🥭", "🦚", "🏏", "🎵", "🌙", "🚂"];
const LEVELS = { easy: 6, medium: 8, hard: 10 };

function shuffle(arr) {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

function newDeck(pairs) {
  return shuffle(SYMBOLS.slice(0, pairs).flatMap((s, i) => [{ id: `${i}a`, s }, { id: `${i}b`, s }]));
}

/** Memory-matching game — gentle daily brain exercise. */
export default function BrainGame() {
  const [level, setLevel] = useState("easy");
  const [deck, setDeck] = useState(() => newDeck(LEVELS.easy));
  const [flipped, setFlipped] = useState([]);
  const [matched, setMatched] = useState(new Set());
  const [moves, setMoves] = useState(0);
  const [best, setBest] = useState(() => JSON.parse(localStorage.getItem("medicare_brain_best") || "{}"));

  const restart = (lvl = level) => {
    setLevel(lvl);
    setDeck(newDeck(LEVELS[lvl]));
    setFlipped([]);
    setMatched(new Set());
    setMoves(0);
  };

  const won = matched.size === deck.length;

  useEffect(() => {
    if (!won || moves === 0) return;
    if (!best[level] || moves < best[level]) {
      const next = { ...best, [level]: moves };
      setBest(next);
      localStorage.setItem("medicare_brain_best", JSON.stringify(next));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [won]);

  const flip = (idx) => {
    if (flipped.length === 2 || flipped.includes(idx) || matched.has(deck[idx].id)) return;
    const next = [...flipped, idx];
    setFlipped(next);
    if (next.length === 2) {
      setMoves((m) => m + 1);
      const [a, b] = next;
      if (deck[a].s === deck[b].s) {
        setMatched((m) => new Set([...m, deck[a].id, deck[b].id]));
        setFlipped([]);
      } else {
        setTimeout(() => setFlipped([]), 1100);
      }
    }
  };

  const cols = LEVELS[level] <= 6 ? "grid-cols-3 sm:grid-cols-4" : "grid-cols-4 sm:grid-cols-5";

  return (
    <Card
      title="Dimaag ki kasrat · Memory game"
      icon={Brain}
      action={
        <BigButton variant="outline" className="px-3 py-2 text-sm" onClick={() => restart()}>
          <RotateCcw className="w-4 h-4" /> Restart
        </BigButton>
      }
    >
      <p className="text-slate-600 mb-4">Ek jaise do patte dhundhiye. Roz 5 minute khelne se yaaddasht tez rehti hai.</p>
      <div className="flex flex-wrap items-center gap-2 mb-4">
        {Object.keys(LEVELS).map((l) => (
          <button
            key={l}
            type="button"
            onClick={() => restart(l)}
            aria-pressed={level === l}
            className={`px-4 py-2 rounded-xl border-2 font-semibold capitalize ${
              level === l ? "bg-brand-600 border-brand-600 text-white" : "border-slate-200 hover:border-brand-600"
            }`}
          >
            {l}
          </button>
        ))}
        <span className="ml-auto text-base font-semibold text-ink-800">
          Moves: {moves} {best[level] ? <span className="text-slate-500">· Best: {best[level]}</span> : null}
        </span>
      </div>

      {won ? (
        <div className="text-center py-10 space-y-3">
          <Trophy className="w-14 h-14 mx-auto text-amber-500" />
          <p className="text-2xl font-extrabold text-ink-900">Shabaash! 🎉</p>
          <p className="text-slate-600">Aapne {moves} moves me jeet liya.</p>
          <BigButton onClick={() => restart()}>Phir se khelein</BigButton>
        </div>
      ) : (
        <div className={`grid ${cols} gap-2 sm:gap-3 max-w-2xl mx-auto`}>
          {deck.map((card, idx) => {
            const show = flipped.includes(idx) || matched.has(card.id);
            return (
              <button
                key={card.id}
                type="button"
                onClick={() => flip(idx)}
                aria-label={show ? card.s : "Hidden card"}
                className={`aspect-square rounded-2xl text-4xl sm:text-5xl grid place-items-center border-2 transition-colors ${
                  matched.has(card.id)
                    ? "bg-emerald-50 border-emerald-300"
                    : show
                    ? "bg-white border-brand-400"
                    : "bg-brand-600 border-brand-600 hover:bg-brand-700"
                }`}
              >
                {show ? card.s : <span className="text-white/70 text-2xl">?</span>}
              </button>
            );
          })}
        </div>
      )}
    </Card>
  );
}

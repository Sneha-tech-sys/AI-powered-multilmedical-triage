import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  Baby,
  FileText,
  Mic,
  Pill,
  Users,
  Bone,
  Brain,
  CalendarCheck,
  CheckCircle2,
  ClipboardList,
  Ear,
  Heart,
  HeartHandshake,
  Languages,
  MessageSquareHeart,
  Search,
  ShieldCheck,
  Siren,
  Sparkles,
  Stethoscope,
  UserRoundCheck,
} from "lucide-react";
import api from "../services/api";
import BodyMap from "../components/BodyMap";
import DoctorCard from "../components/DoctorCard";
import SkeletonCard from "../components/SkeletonCard";

const QUICK_ACTIONS = [
  {
    to: "/doctors",
    icon: CalendarCheck,
    title: "Book an Appointment",
    text: "Pick a specialist and a time slot in under a minute.",
  },
  {
    to: "/chat",
    icon: MessageSquareHeart,
    title: "AI Symptom Check",
    text: "Describe how you feel, in any language, any time.",
  },
  {
    to: "/doctors",
    icon: UserRoundCheck,
    title: "Find a Specialist",
    text: "Browse 20+ senior doctors by department and fee.",
  },
  {
    href: "tel:108",
    icon: Siren,
    title: "Emergency 24×7",
    text: "Call 108 / 112 for chest pain or breathing trouble.",
    danger: true,
  },
];

const SPECIALITIES = [
  { name: "Cardiologist", label: "Cardiology", hint: "Heart & vascular care", icon: Heart },
  { name: "Neurologist", label: "Neurology", hint: "Brain, nerves & migraine", icon: Brain },
  { name: "Orthopedic", label: "Orthopaedics", hint: "Bones, joints & spine", icon: Bone },
  { name: "Gynecologist", label: "Obstetrics & Gynaecology", hint: "Women’s health", icon: HeartHandshake },
  { name: "Pediatrician", label: "Paediatrics", hint: "Children & newborns", icon: Baby },
  { name: "Dermatologist", label: "Dermatology", hint: "Skin, hair & allergies", icon: Sparkles },
  { name: "ENT", label: "ENT", hint: "Ear, nose & throat", icon: Ear },
  { name: "General Physician", label: "General Medicine", hint: "Fever, infections & check-ups", icon: Stethoscope },
];

const STEPS = [
  {
    icon: MessageSquareHeart,
    title: "Tell us your symptoms",
    text: "Type or tap the body map. Our assistant asks a few follow-up questions, in your language.",
  },
  {
    icon: ClipboardList,
    title: "Get matched to a specialist",
    text: "We suggest the right department and the best-rated doctors, with clear fees.",
  },
  {
    icon: CalendarCheck,
    title: "Book & pay securely",
    text: "Choose a slot from the next 14 days and get instant confirmation in your dashboard.",
  },
];

const POPULAR_SEARCHES = ["Chest pain", "Migraine", "Back pain", "Skin allergy", "Child fever"];

export default function Home() {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [featuredDoctors, setFeaturedDoctors] = useState([]);
  const [loadingDoctors, setLoadingDoctors] = useState(true);

  useEffect(() => {
    let active = true;
    api
      .get("/api/doctors?featured=true")
      .then((res) => active && setFeaturedDoctors(res.data.items || []))
      .catch(() => active && setFeaturedDoctors([]))
      .finally(() => active && setLoadingDoctors(false));
    return () => {
      active = false;
    };
  }, []);

  const submitSearch = (value) => {
    const q = (value ?? query).trim();
    navigate(q ? `/doctors?q=${encodeURIComponent(q)}` : "/doctors");
  };

  return (
    <div className="bg-white">
      {/* ───────────── Hero ───────────── */}
      <section className="relative overflow-hidden bg-gradient-to-b from-brand-50 via-white to-white">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-40 -right-40 w-[560px] h-[560px] rounded-full bg-brand-100/70 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-[0.35] [background-image:radial-gradient(#AEDDE3_1px,transparent_1px)] [background-size:22px_22px] [mask-image:linear-gradient(to_bottom,black,transparent_70%)]"
        />

        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-12 pb-28 lg:pt-16 lg:pb-36">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
            <div className="lg:col-span-6">
              <span className="inline-flex items-center gap-2 pl-1.5 pr-3.5 py-1.5 rounded-full bg-white border border-slate-200 shadow-soft text-xs font-semibold text-ink-700">
                <span className="px-2 py-0.5 rounded-full bg-brand-600 text-white text-[10px] font-bold uppercase tracking-wider">
                  24×7
                </span>
                Multi-super speciality care with AI triage
              </span>

              <h1 className="mt-6 font-heading text-4xl sm:text-5xl lg:text-[3.6rem] font-extrabold leading-[1.08] text-ink-900">
                Expert specialists.
                <br />
                <span className="text-brand-600">Guided by AI.</span>
              </h1>

              <p className="mt-5 text-lg text-ink-600 leading-relaxed max-w-xl">
                Describe your symptoms in English, हिंदी or Hinglish. We point you to the right
                department and book you with a senior specialist, often the same day.
              </p>

              {/* Search */}
              <form
                className="mt-8 max-w-xl"
                onSubmit={(e) => {
                  e.preventDefault();
                  submitSearch();
                }}
                role="search"
              >
                <div className="flex items-center gap-2 p-2 bg-white rounded-2xl border border-slate-200 shadow-lift focus-within:border-brand-500 transition-colors">
                  <Search className="w-5 h-5 text-ink-600 ml-2.5 shrink-0" />
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Search a symptom, doctor or speciality"
                    aria-label="Search symptoms, doctors or specialities"
                    className="flex-1 min-w-0 bg-transparent py-2.5 text-[15px] text-ink-900 placeholder:text-ink-600/70 focus:outline-none"
                  />
                  <button type="submit" className="btn-primary px-5 py-3 shrink-0">
                    Search
                  </button>
                </div>
              </form>
              <div className="mt-3.5 flex flex-wrap items-center gap-2 text-sm">
                <span className="text-ink-600">Popular:</span>
                {POPULAR_SEARCHES.map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => submitSearch(s)}
                    className="px-3 py-1 rounded-full bg-white border border-slate-200 text-ink-700 hover:border-brand-600 hover:text-brand-700 transition-colors"
                  >
                    {s}
                  </button>
                ))}
              </div>

              <ul className="mt-8 grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm text-ink-700">
                {[
                  [ShieldCheck, "Verified senior doctors"],
                  [Languages, "Multilingual assistant"],
                  [CheckCircle2, "Transparent fees"],
                ].map(([Icon, label]) => (
                  <li key={label} className="inline-flex items-center gap-2 font-medium">
                    <Icon className="w-5 h-5 text-brand-600 shrink-0" />
                    {label}
                  </li>
                ))}
              </ul>
            </div>

            <div className="lg:col-span-6" id="body-map">
              <BodyMap />
            </div>
          </div>
        </div>
      </section>

      {/* ───────────── Quick actions (overlap hero) ───────────── */}
      <section className="relative z-10 -mt-16 lg:-mt-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-2 lg:grid-cols-4 bg-white rounded-3xl border border-slate-200 shadow-lift overflow-hidden">
            {QUICK_ACTIONS.map((a, i) => {
              const Icon = a.icon;
              const body = (
                <>
                  <span
                    className={`w-12 h-12 rounded-2xl grid place-items-center shrink-0 transition-colors ${
                      a.danger
                        ? "bg-red-50 text-red-600 group-hover:bg-red-600 group-hover:text-white"
                        : "bg-brand-50 text-brand-600 group-hover:bg-brand-600 group-hover:text-white"
                    }`}
                  >
                    <Icon className="w-6 h-6" />
                  </span>
                  <span className="min-w-0">
                    <span className={`flex items-center gap-1 font-bold text-[15px] ${a.danger ? "text-red-700" : "text-ink-900"}`}>
                      {a.title}
                      <ArrowRight className="w-4 h-4 opacity-0 -translate-x-1 group-hover:opacity-100 group-hover:translate-x-0 transition-all" />
                    </span>
                    <span className="hidden sm:block mt-1 text-sm text-ink-600 leading-snug">{a.text}</span>
                  </span>
                </>
              );
              const cls = `group flex flex-col sm:flex-row items-start gap-4 p-5 sm:p-6 hover:bg-ink-50/60 transition-colors ${
                i % 2 === 1 ? "border-l border-slate-200" : ""
              } ${i >= 2 ? "border-t lg:border-t-0 border-slate-200" : ""} ${i === 2 ? "lg:border-l" : ""}`;
              return a.href ? (
                <a key={a.title} href={a.href} className={cls}>
                  {body}
                </a>
              ) : (
                <Link key={a.title} to={a.to} className={cls}>
                  {body}
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* ───────────── Senior care (Saathi) ───────────── */}
      <section className="py-20 lg:py-24 bg-gradient-to-b from-white to-brand-50/60">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid lg:grid-cols-[1fr,1.3fr] gap-10 items-center">
            <div>
              <span className="eyebrow">Buzurgon ke liye · For seniors</span>
              <h2 className="section-title mt-3">Saathi — bolkar sehat ka khayal</h2>
              <p className="mt-4 text-ink-600 text-lg">
                Typing ki zarurat nahi. Hindi, Hinglish ya English me boliye — Saathi dawai yaad dilati hai, BP-sugar
                likhti hai, reports samjhati hai, doctor book karti hai aur parivaar ko har zaroori baat batati hai.
              </p>
              <div className="mt-6 flex flex-wrap gap-3">
                <Link to="/care" className="btn-primary text-base px-6 py-3">
                  <Mic className="w-5 h-5" /> Saathi se baat karein
                </Link>
                <Link to="/chat" className="btn-outline text-base px-6 py-3">
                  Bolkar symptoms batayein
                </Link>
              </div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {[
                { icon: Mic, title: "Voice AI assistant", text: "Bolkar poochiye, bolkar jawab. Hands-free mode bhi." },
                { icon: Pill, title: "Dawai reminders", text: "Samay par awaaz se yaad, parchi scan karke auto-schedule." },
                { icon: Activity, title: "BP / Sugar tracking", text: "Bolkar reading save, trend graph, critical par family alert." },
                { icon: FileText, title: "Report explainer", text: "Lab report ki photo daaliye — aasaan bhasha me samjhein." },
                { icon: Users, title: "Family dashboard", text: "Bachche door se dekh sakein: dawai, vitals, mood, SOS." },
                { icon: Siren, title: "SOS + Video consult", text: "Ek tap me location ke saath alert; doctor se video call." },
              ].map(({ icon: Icon, title, text }) => (
                <div key={title} className="rounded-2xl bg-white border border-ink-100 p-5 shadow-soft">
                  <span className="w-11 h-11 rounded-xl bg-brand-50 text-brand-700 grid place-items-center">
                    <Icon className="w-5 h-5" />
                  </span>
                  <h3 className="mt-3 font-heading text-lg font-bold text-ink-900">{title}</h3>
                  <p className="mt-1 text-ink-600">{text}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* ───────────── Specialities ───────────── */}
      <section className="py-20 lg:py-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 mb-10">
            <div className="max-w-2xl">
              <span className="eyebrow">Centres of excellence</span>
              <h2 className="section-title mt-3">Specialised care for every need</h2>
              <p className="mt-3 text-ink-600 text-lg">
                Ten clinical departments led by experienced consultants, backed by round-the-clock support.
              </p>
            </div>
            <Link to="/doctors" className="btn-outline self-start md:self-auto">
              All departments
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-5">
            {SPECIALITIES.map((spec) => {
              const Icon = spec.icon;
              return (
                <Link
                  key={spec.name}
                  to={`/doctors?specialty=${encodeURIComponent(spec.name)}`}
                  className="group relative bg-white rounded-2xl border border-slate-200 p-5 sm:p-6 hover:border-brand-600 hover:shadow-lift transition-all duration-200"
                >
                  <span className="w-12 h-12 rounded-2xl bg-brand-50 text-brand-600 grid place-items-center group-hover:bg-brand-600 group-hover:text-white transition-colors">
                    <Icon className="w-6 h-6" />
                  </span>
                  <h3 className="mt-5 font-bold text-[15px] sm:text-base text-ink-900">{spec.label}</h3>
                  <p className="mt-1 text-sm text-ink-600">{spec.hint}</p>
                  <ArrowRight className="absolute top-6 right-5 w-5 h-5 text-slate-300 group-hover:text-brand-600 group-hover:translate-x-0.5 transition-all" />
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* ───────────── Stats band ───────────── */}
      <section className="bg-ink-900 relative overflow-hidden">
        <div
          aria-hidden="true"
          className="absolute -left-24 -bottom-24 w-96 h-96 rounded-full bg-brand-600/30 blur-3xl"
        />
        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14 grid grid-cols-2 lg:grid-cols-4 gap-8">
          {[
            ["20+", "Senior specialists"],
            ["10", "Clinical departments"],
            ["24×7", "AI assistant & emergency"],
            ["3", "Languages: EN · हिं · Hinglish"],
          ].map(([num, label]) => (
            <div key={label} className="text-center lg:text-left lg:border-l lg:border-white/10 lg:pl-8 first:border-0 first:pl-0">
              <p className="font-heading text-4xl sm:text-5xl font-extrabold text-white tracking-tight">{num}</p>
              <p className="mt-2 text-sm text-ink-100/75">{label}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ───────────── Doctors ───────────── */}
      <section className="py-20 lg:py-24 bg-ink-50/60">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 mb-10">
            <div className="max-w-2xl">
              <span className="eyebrow">Our doctors</span>
              <h2 className="section-title mt-3">Meet our senior specialists</h2>
              <p className="mt-3 text-ink-600 text-lg">
                Experienced, patient-rated consultants with clear fees and real-time availability.
              </p>
            </div>
            <Link to="/doctors" className="btn-primary self-start md:self-auto">
              View all doctors
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {loadingDoctors ? (
              <SkeletonCard count={4} />
            ) : featuredDoctors.length > 0 ? (
              featuredDoctors.slice(0, 4).map((doc) => <DoctorCard key={doc.id} doctor={doc} />)
            ) : (
              <div className="col-span-full bg-white border border-slate-200 rounded-2xl p-10 text-center text-ink-600">
                No doctors found yet. Run the backend seed script to populate specialists.
              </div>
            )}
          </div>
        </div>
      </section>

      {/* ───────────── How it works ───────────── */}
      <section className="py-20 lg:py-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-14">
            <span className="eyebrow">How it works</span>
            <h2 className="section-title mt-3">From symptom to specialist in 3 steps</h2>
          </div>
          <ol className="grid grid-cols-1 md:grid-cols-3 gap-6 lg:gap-10">
            {STEPS.map((step, i) => {
              const Icon = step.icon;
              return (
                <li key={step.title} className="relative bg-white rounded-3xl border border-slate-200 p-8">
                  <span className="absolute top-7 right-8 font-heading text-5xl font-extrabold text-slate-100 select-none">
                    0{i + 1}
                  </span>
                  <span className="relative w-14 h-14 rounded-2xl bg-brand-600 text-white grid place-items-center shadow-lg shadow-brand-600/25">
                    <Icon className="w-7 h-7" />
                  </span>
                  <h3 className="relative mt-6 text-xl font-bold text-ink-900">{step.title}</h3>
                  <p className="relative mt-2 text-ink-600 leading-relaxed">{step.text}</p>
                </li>
              );
            })}
          </ol>
        </div>
      </section>

      {/* ───────────── CTA ───────────── */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-brand-600 via-brand-700 to-ink-900 px-6 py-12 sm:px-12 sm:py-14 flex flex-col lg:flex-row items-start lg:items-center justify-between gap-8">
          <div
            aria-hidden="true"
            className="absolute -right-20 -top-20 w-80 h-80 rounded-full border-[40px] border-white/5"
          />
          <div className="relative max-w-2xl">
            <h2 className="font-heading text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
              Not sure which doctor you need?
            </h2>
            <p className="mt-3 text-lg text-brand-100">
              Ask our AI assistant. It listens, asks the right questions and points you to the right
              specialist, free and in your language.
            </p>
          </div>
          <div className="relative flex flex-wrap gap-3">
            <Link
              to="/chat"
              className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-white text-brand-700 font-bold hover:bg-brand-50 transition-colors"
            >
              <MessageSquareHeart className="w-5 h-5" />
              Start symptom check
            </Link>
            <Link
              to="/doctors"
              className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl border border-white/30 text-white font-semibold hover:bg-white/10 transition-colors"
            >
              Browse doctors
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}

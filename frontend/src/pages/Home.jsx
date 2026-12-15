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
  MapPin,
  MessageSquareHeart,
  Search,
  ShieldCheck,
  Siren,
  Sparkles,
  Stethoscope,
  UserRoundCheck,
  Video,
  CreditCard,
  LayoutDashboard,
  PersonStanding,
} from "lucide-react";
import api from "../services/api";
import AiGirlAvatar from "../components/AiGirlAvatar";
import BodyMap from "../components/BodyMap";
import DoctorCard from "../components/DoctorCard";
import SkeletonCard from "../components/SkeletonCard";

// Every feature of the app, shown on the landing page with a link to try it
const FEATURES = [
  { to: "/chat", icon: MessageSquareHeart, title: "AI symptom check", text: "Chat about how you feel. The AI asks follow-up questions and tells you which specialist to see." },
  { to: "/nearby", icon: MapPin, title: "Doctors near me", text: "Verified MediCare doctors plus real clinics and hospitals around you, with distance, call and directions." },
  { to: "/doctors", icon: CreditCard, title: "Book & pay online", text: "Pick a time slot and pay securely with UPI / QR, cards, netbanking or wallets via Razorpay." },
  { to: "/reports", icon: FileText, title: "Lab report explained", text: "Upload a PDF or photo. Every value is explained, with high/low flags, critical alerts and trends." },
  { to: "/chat", icon: Languages, title: "English, हिंदी & Hinglish", text: "Type or speak in your language. Voice input and spoken replies are built in." },
  { href: "#body-map", icon: PersonStanding, title: "Interactive body map", text: "Tap where it hurts and the AI assistant starts from there." },
  { to: "/doctors", icon: Video, title: "Video consultation", text: "Every confirmed appointment gets a private video call link." },
  { to: "/chat", icon: Siren, title: "Emergency detection", text: "Danger signs like chest pain trigger an instant 108 / 112 alert." },
  { to: "/dashboard", icon: LayoutDashboard, title: "Your health dashboard", text: "Appointments, payments, reports and past AI chats, all in one place." },
];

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
    to: "/nearby",
    icon: MapPin,
    title: "Doctors Near Me",
    text: "Clinics and hospitals around you, with directions.",
  },
  {
    to: "/reports",
    icon: FileText,
    title: "Explain My Report",
    text: "Upload a lab report and get every value explained.",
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

const STARTER_QUESTIONS = [
  "I've had a fever for 3 days",
  "Stomach pain and acidity",
  "Itchy skin rash",
  "My child has a cough",
];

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

  const askAi = (value) => {
    const q = (value ?? query).trim();
    navigate("/chat", q ? { state: { autoSend: q } } : undefined);
  };

  return (
    <div className="bg-white">
      {/* ───────────── AI landing ───────────── */}
      <section className="relative overflow-hidden mesh-bg">
        {/* drifting colour blobs */}
        <div aria-hidden="true" className="pointer-events-none absolute -top-24 -left-24 w-96 h-96 rounded-full bg-brand-200/50 blur-3xl animate-blob" />
        <div aria-hidden="true" className="pointer-events-none absolute top-10 -right-24 w-[28rem] h-[28rem] rounded-full bg-lilac-300/30 blur-3xl animate-blob [animation-delay:-5s]" />
        <div aria-hidden="true" className="pointer-events-none absolute -bottom-32 left-1/3 w-96 h-96 rounded-full bg-mint-300/30 blur-3xl animate-blob [animation-delay:-9s]" />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-40 [background-image:radial-gradient(#AEDDE3_1px,transparent_1px)] [background-size:24px_24px] [mask-image:radial-gradient(ellipse_at_center,black,transparent_70%)]"
        />

        <div className="relative max-w-4xl mx-auto px-4 sm:px-6 pt-12 pb-32 lg:pt-16 lg:pb-40 text-center">
          <div className="relative mx-auto w-36 h-36 sm:w-44 sm:h-44 animate-fade-up">
            <span aria-hidden="true" className="absolute -inset-6 rounded-full bg-gradient-to-tr from-brand-300/40 via-mint-300/30 to-lilac-300/40 blur-2xl" />
            <span aria-hidden="true" className="absolute inset-0 rounded-full border border-brand-300/60 animate-ping [animation-duration:3s]" />
            <span aria-hidden="true" className="absolute -inset-3 rounded-full border border-dashed border-brand-300/70 animate-[spin_24s_linear_infinite]" />
            <AiGirlAvatar className="relative w-full h-full drop-shadow-xl animate-float" />

            {/* floating capability badges */}
            <span className="hidden sm:flex absolute -left-40 top-6 glass rounded-2xl px-3 py-2 items-center gap-2 text-xs font-semibold text-ink-800 animate-float [animation-delay:-1s]">
              <span className="w-7 h-7 rounded-lg bg-mint-100 text-mint-500 grid place-items-center"><ShieldCheck className="w-4 h-4" /></span>
              Verified doctors
            </span>
            <span className="hidden sm:flex absolute -right-44 top-2 glass rounded-2xl px-3 py-2 items-center gap-2 text-xs font-semibold text-ink-800 animate-float [animation-delay:-2.5s]">
              <span className="w-7 h-7 rounded-lg bg-lilac-100 text-lilac-500 grid place-items-center"><Languages className="w-4 h-4" /></span>
              English · हिंदी · Hinglish
            </span>
            <span className="hidden sm:flex absolute -right-36 bottom-2 glass rounded-2xl px-3 py-2 items-center gap-2 text-xs font-semibold text-ink-800 animate-float [animation-delay:-0.5s]">
              <span className="w-7 h-7 rounded-lg bg-brand-100 text-brand-600 grid place-items-center"><MapPin className="w-4 h-4" /></span>
              Clinics near you
            </span>
          </div>

          <span className="mt-8 inline-flex items-center gap-2 px-3 py-1.5 rounded-full glass text-xs font-semibold text-brand-700 animate-fade-up [animation-delay:80ms]">
            <span className="relative flex w-2 h-2">
              <span className="absolute inline-flex h-full w-full rounded-full bg-mint-400 opacity-75 animate-ping" />
              <span className="relative inline-flex rounded-full w-2 h-2 bg-mint-500" />
            </span>
            AI health assistant · online 24×7
          </span>

          <h1 className="mt-5 font-heading text-4xl sm:text-5xl lg:text-6xl font-extrabold leading-[1.08] text-ink-900 animate-fade-up [animation-delay:120ms]">
            Hi there! <br className="sm:hidden" />
            <span className="text-gradient">How can I help you today?</span>
          </h1>
          <p className="mt-5 text-lg text-ink-600 leading-relaxed max-w-2xl mx-auto animate-fade-up [animation-delay:180ms]">
            Tell me what's bothering you, in English, हिंदी or Hinglish. I'll suggest the right specialist,
            find doctors near you, and help you book an appointment.
          </p>

          <form
            className="mt-9 animate-fade-up [animation-delay:240ms]"
            onSubmit={(e) => {
              e.preventDefault();
              askAi();
            }}
          >
            <div className="relative group">
              <span aria-hidden="true" className="absolute -inset-0.5 rounded-[1.35rem] bg-gradient-to-r from-brand-400 via-mint-400 to-lilac-400 opacity-40 blur group-focus-within:opacity-80 transition-opacity" />
              <div className="relative flex items-center gap-2 p-2 rounded-[1.25rem] glass bg-white/90">
                <span className="w-10 h-10 rounded-xl bg-brand-50 text-brand-600 grid place-items-center ml-1 shrink-0">
                  <Sparkles className="w-5 h-5" />
                </span>
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="e.g. I have a headache and fever since yesterday"
                  aria-label="Describe your problem to the AI assistant"
                  className="flex-1 min-w-0 bg-transparent py-3 text-base text-ink-900 placeholder:text-ink-600/60 focus:outline-none"
                />
                <button type="submit" className="btn-primary px-5 py-3 shrink-0">
                  Ask AI <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          </form>

          <div className="mt-6 flex flex-wrap justify-center gap-2 animate-fade-up [animation-delay:300ms]">
            {STARTER_QUESTIONS.map((q) => (
              <button key={q} type="button" onClick={() => askAi(q)} className="chip">
                <MessageSquareHeart className="w-3.5 h-3.5 text-brand-500" /> {q}
              </button>
            ))}
            <Link
              to="/nearby"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-ink-900 text-white text-sm font-semibold hover:bg-ink-800 hover:-translate-y-px transition-all shadow-lift"
            >
              <MapPin className="w-4 h-4 text-mint-300" /> Doctors near me
            </Link>
          </div>

          <p className="mt-8 text-xs text-ink-600/80 flex items-center justify-center gap-1.5 animate-fade-up [animation-delay:360ms]">
            <ShieldCheck className="w-3.5 h-3.5 text-brand-500" />
            Guidance only, not a diagnosis. In an emergency call 108 / 112.
          </p>
        </div>
      </section>

      {/* ───────────── Quick actions (overlap hero) ───────────── */}
      <section className="relative z-10 -mt-16 lg:-mt-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-2 lg:grid-cols-5 glass bg-white/85 rounded-3xl overflow-hidden">
            {QUICK_ACTIONS.map((a, i) => {
              const Icon = a.icon;
              const body = (
                <>
                  <span
                    className={`w-12 h-12 rounded-2xl grid place-items-center shrink-0 transition-colors ${
                      a.danger
                        ? "bg-red-50 text-red-600 group-hover:bg-red-600 group-hover:text-white group-hover:scale-110"
                        : "bg-gradient-to-br from-brand-50 to-mint-100 text-brand-600 group-hover:from-brand-600 group-hover:to-brand-500 group-hover:text-white group-hover:scale-110 group-hover:shadow-glow"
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
              const last = i === QUICK_ACTIONS.length - 1 && QUICK_ACTIONS.length % 2 === 1;
              const cls = `group flex flex-col sm:flex-row lg:flex-col items-start gap-4 p-5 sm:p-6 hover:bg-ink-50/60 transition-colors border-slate-200 ${
                i % 2 === 1 ? "border-l" : ""
              } ${i >= 2 ? "border-t lg:border-t-0" : ""} ${i > 0 ? "lg:border-l" : ""} ${last ? "col-span-2 lg:col-span-1" : ""}`;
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

      {/* ───────────── All features ───────────── */}
      <section className="py-20 lg:py-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto">
            <span className="eyebrow">Features</span>
            <h2 className="section-title mt-3">Everything you can do with MediCare AI</h2>
            <p className="mt-3 text-ink-600 text-lg">From your first symptom to a booked, paid appointment and an explained lab report.</p>
          </div>
          <div className="mt-12 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {FEATURES.map((f) => {
              const Icon = f.icon;
              const inner = (
                <>
                  <span className="w-12 h-12 rounded-2xl grid place-items-center bg-gradient-to-br from-brand-50 to-mint-100 text-brand-600 group-hover:from-brand-600 group-hover:to-brand-500 group-hover:text-white group-hover:shadow-glow transition-all">
                    <Icon className="w-6 h-6" />
                  </span>
                  <h3 className="mt-4 font-heading font-bold text-lg text-ink-900 flex items-center gap-1.5">
                    {f.title}
                    <ArrowRight className="w-4 h-4 text-brand-600 opacity-0 -translate-x-1 group-hover:opacity-100 group-hover:translate-x-0 transition-all" />
                  </h3>
                  <p className="mt-2 text-sm text-ink-600 leading-relaxed">{f.text}</p>
                </>
              );
              return f.href ? (
                <a key={f.title} href={f.href} className="group card p-6 block">{inner}</a>
              ) : (
                <Link key={f.title} to={f.to} className="group card p-6 block">{inner}</Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* ───────────── Body map ───────────── */}
      <section id="body-map" className="py-20 lg:py-24 bg-gradient-to-b from-white to-brand-50/60 scroll-mt-24">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
          <h2 className="section-title">Where does it hurt? Tap the body map</h2>
          <p className="mt-3 text-ink-600">Choose the area that is bothering you and the AI assistant will take it from there.</p>
          <div className="mt-8 max-w-xl mx-auto">
            <BodyMap />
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

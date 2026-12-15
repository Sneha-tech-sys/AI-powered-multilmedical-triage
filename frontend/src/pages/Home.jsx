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
  { to: "/chat", icon: MessageSquareHeart, title: "AI symptom check", img: "/images/ai-chat.webp", text: "Chat about how you feel. The AI asks follow-up questions and tells you which specialist to see." },
  { to: "/nearby", icon: MapPin, title: "Doctors near me", img: "/images/nearby.webp", text: "Verified MediCare doctors plus real clinics and hospitals around you, with distance, call and directions." },
  { to: "/doctors", icon: CreditCard, title: "Book & pay online", img: "/images/payment.webp", text: "Pick a time slot and pay securely with UPI / QR, cards, netbanking or wallets via Razorpay." },
  { to: "/reports", icon: FileText, title: "Lab report explained", img: "/images/lab-report.webp", text: "Upload a PDF or photo. Every value is explained, with high/low flags, critical alerts and trends." },
  { to: "/chat", icon: Languages, title: "English, हिंदी & Hinglish", text: "Type or speak in your language. Voice input and spoken replies are built in." },
  { href: "#body-map", icon: PersonStanding, title: "Interactive body map", text: "Tap where it hurts and the AI assistant starts from there." },
  { to: "/doctors", icon: Video, title: "Video consultation", img: "/images/video-consult.webp", text: "Every confirmed appointment gets a private video call link." },
  { to: "/chat", icon: Siren, title: "Emergency detection", text: "Danger signs like chest pain trigger an instant 108 / 112 alert." },
  { to: "/dashboard", icon: LayoutDashboard, title: "Your health dashboard", img: "/images/dashboard.webp", text: "Appointments, payments, reports and past AI chats, all in one place." },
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
      {/* ───────────── AI landing (editorial hero) ───────────── */}
      <section className="px-2.5 sm:px-4 lg:px-6 pt-2.5 sm:pt-4">
        <div className="relative overflow-hidden rounded-[28px] sm:rounded-[36px] bg-brand-900 text-white isolate">
          {/* Photo: full-bleed on phones, right half on desktop */}
          <img
            src="/images/hero-doctor.webp"
            alt="Smiling doctor ready to help"
            fetchpriority="high"
            className="absolute inset-0 lg:left-auto lg:w-[52%] h-full w-full object-cover object-[50%_18%] -z-10"
          />
          <div
            aria-hidden="true"
            className="absolute inset-0 -z-10 bg-gradient-to-b from-brand-900/70 via-brand-900/85 to-brand-900 lg:bg-gradient-to-r lg:from-brand-900 lg:via-brand-900/95 lg:to-brand-900/0"
          />
          <div aria-hidden="true" className="absolute -left-24 -bottom-24 w-96 h-96 rounded-full bg-brand-500/25 blur-3xl -z-10" />

          <div className="relative max-w-7xl mx-auto grid lg:grid-cols-12 gap-8 px-5 sm:px-10 lg:px-14 pt-10 sm:pt-14 lg:pt-20 pb-20 sm:pb-24 lg:pb-28">
            <div className="lg:col-span-7 animate-fade-up">
              <p className="flex items-center gap-3 text-[11px] sm:text-xs font-semibold uppercase tracking-[0.22em] text-brand-100/80">
                <span>01</span>
                <span aria-hidden="true" className="w-8 h-px bg-brand-100/50" />
                AI health assistant
              </p>

              <h1 className="mt-5 font-display font-light text-[42px] leading-[1.02] sm:text-6xl lg:text-[76px] tracking-tight text-white">
                How can I help
                <br />
                <em className="font-normal italic text-brand-100">you today?</em>
              </h1>
              <p className="mt-5 max-w-xl text-base sm:text-lg text-brand-50/85 leading-relaxed">
                Tell me what's bothering you in English, हिंदी or Hinglish. I'll suggest the right specialist,
                find doctors near you and help you book.
              </p>

              <form
                className="mt-8 max-w-xl"
                onSubmit={(e) => {
                  e.preventDefault();
                  askAi();
                }}
              >
                <div className="flex items-center gap-2 p-1.5 pl-4 rounded-full bg-white/10 border border-white/20 backdrop-blur-xl focus-within:bg-white/15 focus-within:border-white/40 transition-colors">
                  <Sparkles className="w-5 h-5 text-brand-100 shrink-0" aria-hidden="true" />
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="e.g. fever and headache since yesterday"
                    aria-label="Describe your problem to the AI assistant"
                    className="flex-1 min-w-0 bg-transparent py-2.5 text-base text-white placeholder:text-brand-50/60 focus:outline-none"
                  />
                  <button
                    type="submit"
                    className="shrink-0 inline-flex items-center gap-2 rounded-full bg-[#F4EFE7] text-ink-900 pl-4 pr-1.5 py-1.5 text-sm font-semibold hover:bg-white transition-colors"
                  >
                    Ask AI
                    <span className="w-8 h-8 rounded-full bg-ink-900 text-white grid place-items-center">
                      <ArrowRight className="w-4 h-4" />
                    </span>
                  </button>
                </div>
              </form>

              <div className="mt-5 -mx-5 px-5 sm:mx-0 sm:px-0 flex gap-2 overflow-x-auto sm:flex-wrap no-scrollbar">
                {STARTER_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => askAi(q)}
                    className="shrink-0 px-3.5 py-2 rounded-full bg-white/10 border border-white/15 text-sm text-white/90 hover:bg-white/20 transition-colors"
                  >
                    {q}
                  </button>
                ))}
              </div>

              <div className="mt-7 flex flex-wrap items-center gap-3">
                <Link
                  to="/nearby"
                  className="inline-flex items-center gap-2 rounded-full border border-white/30 pl-4 pr-1.5 py-1.5 text-sm font-semibold text-white hover:bg-white/10 transition-colors"
                >
                  Doctors near me
                  <span className="w-8 h-8 rounded-full bg-white/15 grid place-items-center">
                    <MapPin className="w-4 h-4" />
                  </span>
                </Link>
                <Link
                  to="/reports"
                  className="inline-flex items-center gap-2 rounded-full border border-white/30 pl-4 pr-1.5 py-1.5 text-sm font-semibold text-white hover:bg-white/10 transition-colors"
                >
                  Explain my report
                  <span className="w-8 h-8 rounded-full bg-white/15 grid place-items-center">
                    <FileText className="w-4 h-4" />
                  </span>
                </Link>
              </div>
              <p className="mt-6 text-xs text-brand-50/70 flex items-center gap-1.5">
                <ShieldCheck className="w-3.5 h-3.5 shrink-0" /> Guidance only, not a diagnosis. Emergency: call 108 / 112.
              </p>
            </div>

            {/* Floating glass cards over the photo */}
            <div className="lg:col-span-5 relative flex lg:block items-end">
              <div className="w-full lg:absolute lg:right-0 lg:bottom-0 lg:w-[300px] rounded-3xl bg-white/10 border border-white/25 backdrop-blur-2xl p-4 flex items-center gap-3 shadow-2xl animate-fade-up [animation-delay:200ms]">
                <AiGirlAvatar className="w-16 h-16" wave />
                <div className="min-w-0">
                  <p className="font-semibold text-white leading-tight">Hi! I'm your AI assistant</p>
                  <p className="mt-1 text-xs text-brand-50/80 flex items-center gap-1.5">
                    <span className="relative flex w-2 h-2">
                      <span className="absolute inline-flex h-full w-full rounded-full bg-mint-400 opacity-75 animate-ping" />
                      <span className="relative inline-flex rounded-full w-2 h-2 bg-mint-400" />
                    </span>
                    Online 24×7 · replies in seconds
                  </p>
                </div>
              </div>
              <div className="hidden lg:flex absolute right-10 top-2 rounded-2xl bg-white/10 border border-white/25 backdrop-blur-2xl px-4 py-3 items-center gap-3 animate-float">
                <ShieldCheck className="w-5 h-5 text-mint-300" />
                <div>
                  <p className="text-sm font-semibold text-white">Verified doctors</p>
                  <p className="text-xs text-brand-50/75">Book &amp; pay by UPI in a minute</p>
                </div>
              </div>
            </div>
          </div>

        </div>
      </section>

      {/* ───────────── Quick actions (overlap hero) ───────────── */}
      <section className="relative z-10 -mt-10 sm:-mt-12">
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

      {/* ───────────── All features (photo cards) ───────────── */}
      <section className="py-16 lg:py-24 bg-gradient-to-b from-white via-brand-50/40 to-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-5">
            <div className="max-w-2xl">
              <p className="flex items-center gap-3 text-xs font-semibold uppercase tracking-[0.22em] text-brand-700">
                <span>02</span>
                <span aria-hidden="true" className="w-8 h-px bg-brand-300" />
                Features
              </p>
              <h2 className="mt-4 font-display font-light text-4xl sm:text-5xl leading-[1.05] text-ink-900">
                Everything you need,
                <br />
                <em className="italic font-normal text-brand-700">in one app.</em>
              </h2>
            </div>
            <p className="text-ink-600 md:max-w-sm">
              From your first symptom to a booked, paid appointment and an explained lab report.
            </p>
          </div>

          {/* Swipe on phones, grid on larger screens */}
          <div className="mt-10 -mx-4 px-4 sm:mx-0 sm:px-0 flex sm:grid sm:grid-cols-2 lg:grid-cols-3 gap-4 lg:gap-5 overflow-x-auto sm:overflow-visible snap-x snap-mandatory no-scrollbar pb-2">
            {FEATURES.filter((f) => f.img).map((f) => {
              const Icon = f.icon;
              return (
                <Link
                  key={f.title}
                  to={f.to}
                  className="group snap-start shrink-0 w-[78%] sm:w-auto rounded-[28px] bg-white border border-slate-200/80 shadow-soft overflow-hidden hover:shadow-lift hover:-translate-y-1 transition-all duration-300"
                >
                  <div className="relative h-44 sm:h-52 overflow-hidden">
                    <img
                      src={f.img}
                      alt=""
                      loading="lazy"
                      className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700"
                    />
                    <span className="absolute top-3 left-3 w-10 h-10 rounded-2xl bg-white/85 backdrop-blur text-brand-700 grid place-items-center shadow-soft">
                      <Icon className="w-5 h-5" />
                    </span>
                  </div>
                  <div className="p-5 flex items-start gap-3">
                    <div className="flex-1 min-w-0">
                      <h3 className="font-heading font-bold text-lg text-ink-900">{f.title}</h3>
                      <p className="mt-1.5 text-sm text-ink-600 leading-relaxed">{f.text}</p>
                    </div>
                    <span className="shrink-0 w-9 h-9 rounded-full bg-ink-900 text-white grid place-items-center group-hover:bg-brand-600 transition-colors">
                      <ArrowRight className="w-4 h-4" />
                    </span>
                  </div>
                </Link>
              );
            })}
          </div>

          <div className="mt-6 grid grid-cols-1 sm:grid-cols-3 gap-3">
            {FEATURES.filter((f) => !f.img).map((f) => {
              const Icon = f.icon;
              const inner = (
                <>
                  <span className="w-11 h-11 rounded-2xl bg-brand-50 text-brand-700 grid place-items-center shrink-0">
                    <Icon className="w-5 h-5" />
                  </span>
                  <span className="min-w-0">
                    <span className="block font-semibold text-ink-900">{f.title}</span>
                    <span className="block text-sm text-ink-600">{f.text}</span>
                  </span>
                </>
              );
              const cls = "flex items-start gap-3 rounded-2xl border border-slate-200/80 bg-white p-4 hover:border-brand-300 transition-colors";
              return f.href ? (
                <a key={f.title} href={f.href} className={cls}>{inner}</a>
              ) : (
                <Link key={f.title} to={f.to} className={cls}>{inner}</Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* ───────────── Experience (photo + glass card) ───────────── */}
      <section className="px-2.5 sm:px-4 lg:px-6">
        <div className="relative overflow-hidden rounded-[28px] sm:rounded-[36px] bg-brand-900 isolate">
          <img src="/images/consult.webp" alt="Doctor explaining results to a patient" loading="lazy" className="absolute inset-0 w-full h-full object-cover -z-10" />
          <div aria-hidden="true" className="absolute inset-0 -z-10 bg-gradient-to-t from-brand-900 via-brand-900/70 to-brand-900/20 lg:bg-gradient-to-r lg:from-brand-900 lg:via-brand-900/70 lg:to-transparent" />
          <div className="max-w-7xl mx-auto px-5 sm:px-10 lg:px-14 py-14 sm:py-20 lg:py-24 grid lg:grid-cols-2 gap-10 items-end">
            <div>
              <p className="flex items-center gap-3 text-xs font-semibold uppercase tracking-[0.22em] text-brand-100/80">
                <span>03</span>
                <span aria-hidden="true" className="w-8 h-px bg-brand-100/50" />
                Why MediCare AI
              </p>
              <h2 className="mt-4 font-display font-light text-4xl sm:text-5xl leading-[1.05] text-white">
                Care that feels
                <br />
                <em className="italic font-normal text-brand-100">personal.</em>
              </h2>
              <p className="mt-4 max-w-md text-brand-50/85">
                Real doctors, honest AI guidance and your health records in one private place.
              </p>
              <Link
                to="/chat"
                className="mt-7 inline-flex items-center gap-2 rounded-full bg-[#F4EFE7] text-ink-900 pl-5 pr-1.5 py-1.5 text-sm font-semibold hover:bg-white transition-colors"
              >
                Start with the AI assistant
                <span className="w-8 h-8 rounded-full bg-ink-900 text-white grid place-items-center">
                  <ArrowRight className="w-4 h-4" />
                </span>
              </Link>
            </div>
            <ul className="rounded-3xl bg-white/10 border border-white/25 backdrop-blur-2xl p-5 sm:p-6 space-y-4 text-white">
              {[
                { icon: ShieldCheck, title: "Verified specialists", text: "Every platform doctor is checked before they can take bookings." },
                { icon: CreditCard, title: "Secure payments", text: "UPI, QR, cards and netbanking through Razorpay. We never see your card." },
                { icon: FileText, title: "Private reports", text: "Only you can see your reports. Explanations in English, हिंदी or Hinglish." },
              ].map(({ icon: Icon, title, text }) => (
                <li key={title} className="flex gap-3">
                  <span className="w-10 h-10 rounded-2xl bg-white/15 grid place-items-center shrink-0">
                    <Icon className="w-5 h-5 text-mint-300" />
                  </span>
                  <span>
                    <span className="block font-semibold">{title}</span>
                    <span className="block text-sm text-brand-50/80">{text}</span>
                  </span>
                </li>
              ))}
            </ul>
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

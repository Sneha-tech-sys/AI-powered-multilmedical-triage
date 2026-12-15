import { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  CalendarPlus,
  Clock,
  Languages,
  LogOut,
  Menu,
  Phone,
  Siren,
  User,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useSeniorMode } from "../context/SeniorModeContext";
import BrandMark from "./BrandMark";

function portalLinkFor(user) {
  if (user?.role === "admin") return { to: "/admin", label: "Admin Console" };
  if (user?.role === "doctor") return { to: "/doctor/dashboard", label: "Doctor Portal" };
  return { to: "/dashboard", label: "My Dashboard" };
}

export default function Navbar() {
  const { user, isAuthenticated, logout } = useAuth();
  const { seniorMode, toggleSeniorMode } = useSeniorMode();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  const links = [
    { to: "/", label: "Home", end: true },
    { to: "/doctors", label: "Find a Doctor" },
    { to: "/chat", label: "AI Symptom Check" },
  ];
  if (isAuthenticated && user?.role === "patient") links.push({ to: "/care", label: "My Care" });
  if (isAuthenticated) links.push({ ...portalLinkFor(user) });

  const navLinkClass = ({ isActive }) =>
    `relative px-1 py-2 text-[15px] font-medium transition-colors duration-200 after:absolute after:left-0 after:right-0 after:-bottom-[21px] after:h-[3px] after:rounded-t-full after:transition-colors ${
      isActive
        ? "text-brand-700 after:bg-brand-600"
        : "text-ink-700 hover:text-brand-700 after:bg-transparent"
    }`;

  const firstName = user?.full_name?.split(" ")[0] || "Account";

  return (
    <header className="sticky top-0 z-40">
      {/* Utility bar */}
      <div className="hidden md:block bg-ink-900 text-[12.5px] text-ink-100">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-9 flex items-center justify-between">
          <div className="flex items-center gap-6">
            <a href="tel:+919876543210" className="inline-flex items-center gap-1.5 hover:text-white">
              <Phone className="w-3.5 h-3.5 text-brand-300" />
              +91 98765 43210
            </a>
            <span className="inline-flex items-center gap-1.5">
              <Languages className="w-3.5 h-3.5 text-brand-300" />
              AI help in English, हिंदी &amp; Hinglish
            </span>
            <span className="hidden lg:inline-flex items-center gap-1.5">
              <Clock className="w-3.5 h-3.5 text-brand-300" />
              OPD: Mon–Sat, 8:00 AM – 8:00 PM
            </span>
          </div>
          <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={toggleSeniorMode}
            aria-pressed={seniorMode}
            className="inline-flex items-center gap-1 px-2.5 h-6 rounded-full border border-ink-600 hover:border-white text-white font-semibold"
          >
            Aa+ {seniorMode ? "Normal text" : "Bada text"}
          </button>
          <a
            href="tel:108"
            className="inline-flex items-center gap-1.5 font-semibold text-white bg-red-600 hover:bg-red-700 px-3 h-6 rounded-full transition-colors"
          >
            <Siren className="w-3.5 h-3.5" />
            Emergency 24×7: 108 / 112
          </a>
          </div>
        </div>
      </div>

      {/* Main bar */}
      <div
        className={`bg-white/95 backdrop-blur-md border-b transition-shadow duration-300 ${
          scrolled ? "border-ink-100 shadow-soft" : "border-transparent"
        }`}
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-[72px]">
            <Link to="/" className="flex items-center gap-3 shrink-0" aria-label="MediCare AI home">
              <BrandMark className="w-10 h-10" />
              <div className="leading-tight">
                <span className="block font-heading font-extrabold text-[19px] text-ink-900 tracking-tight">
                  MediCare<span className="text-brand-600">AI</span>
                </span>
                <span className="block text-[10.5px] font-semibold uppercase tracking-[0.2em] text-ink-600">
                  Super Speciality Hospital
                </span>
              </div>
            </Link>

            <nav className="hidden lg:flex items-center gap-8" aria-label="Primary navigation">
              {links.map((l) => (
                <NavLink key={l.to} to={l.to} end={l.end} className={navLinkClass}>
                  {l.label}
                </NavLink>
              ))}
            </nav>

            <div className="hidden lg:flex items-center gap-3">
              {isAuthenticated ? (
                <>
                  <span className="inline-flex items-center gap-2 pl-1 pr-3 py-1 rounded-full bg-ink-50 border border-ink-100 text-sm font-medium text-ink-800">
                    <span className="w-7 h-7 rounded-full bg-brand-600 text-white grid place-items-center text-xs font-bold uppercase">
                      {firstName.charAt(0)}
                    </span>
                    {firstName}
                  </span>
                  <button
                    type="button"
                    onClick={handleLogout}
                    aria-label="Log out"
                    title="Log out"
                    className="w-9 h-9 grid place-items-center rounded-full text-ink-600 hover:text-red-600 hover:bg-red-50 transition-colors"
                  >
                    <LogOut className="w-4 h-4" />
                  </button>
                </>
              ) : (
                <Link
                  to="/login"
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 text-sm font-semibold text-ink-800 hover:text-brand-700 transition-colors"
                >
                  <User className="w-4 h-4" />
                  Sign in
                </Link>
              )}
              <Link to="/doctors" className="btn-primary">
                <CalendarPlus className="w-4 h-4" />
                Book Appointment
              </Link>
            </div>

            <button
              type="button"
              onClick={() => setMobileOpen((prev) => !prev)}
              aria-label={mobileOpen ? "Close menu" : "Open menu"}
              aria-expanded={mobileOpen}
              className="lg:hidden w-10 h-10 grid place-items-center rounded-xl text-ink-800 hover:bg-ink-50"
            >
              {mobileOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
            </button>
          </div>
        </div>

        {mobileOpen && (
          <div className="lg:hidden border-t border-ink-100 bg-white">
            <div className="max-w-7xl mx-auto px-4 py-3 flex flex-col">
              {links.map((l) => (
                <NavLink
                  key={l.to}
                  to={l.to}
                  end={l.end}
                  className={({ isActive }) =>
                    `px-3 py-3 rounded-xl text-[15px] font-medium ${
                      isActive ? "bg-brand-50 text-brand-700" : "text-ink-800 hover:bg-ink-50"
                    }`
                  }
                >
                  {l.label}
                </NavLink>
              ))}
              <button
                type="button"
                onClick={toggleSeniorMode}
                aria-pressed={seniorMode}
                className="mt-2 px-3 py-3 rounded-xl text-left text-[15px] font-semibold text-ink-800 bg-ink-50"
              >
                Aa+ {seniorMode ? "Normal text size" : "Bada text (Senior mode)"}
              </button>
              <a href="tel:108" className="mt-2 px-3 py-3 rounded-xl text-[15px] font-semibold text-red-600 bg-red-50">
                Emergency: Call 108 / 112
              </a>
              <div className="flex gap-2 pt-3">
                {isAuthenticated ? (
                  <button type="button" onClick={handleLogout} className="btn-outline flex-1 justify-center">
                    <LogOut className="w-4 h-4" />
                    Log out
                  </button>
                ) : (
                  <>
                    <Link to="/login" className="btn-outline flex-1 justify-center">
                      Sign in
                    </Link>
                    <Link to="/register" className="btn-primary flex-1 justify-center">
                      Register
                    </Link>
                  </>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </header>
  );
}

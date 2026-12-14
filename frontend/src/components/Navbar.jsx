import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  HeartPulse,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Phone,
  Stethoscope,
  User,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function Navbar() {
  const { user, isAuthenticated, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    setMobileOpen(false);
    navigate("/");
  };

  const navLinkClass = ({ isActive }) =>
    `px-3.5 py-2 rounded-full text-sm font-medium transition-colors duration-200 ${
      isActive
        ? "text-[#E11D6C] bg-[#FDF2F6]"
        : "text-slate-700 hover:text-[#E11D6C] hover:bg-[#FFF5F8]"
    }`;

  return (
    <header className="sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-rose-100 shadow-sm">
      {/* Subtle Top Contact Bar matching hospital header style */}
      <div className="bg-[#FFF5F8] border-b border-rose-100/80 text-[11px] text-slate-600">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-8 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <span className="inline-flex items-center gap-1.5 font-medium text-slate-700">
              <Phone className="w-3 h-3 text-[#E11D6C]" />
              +91 98765 43210, +91 98765 00112
            </span>
            <span className="hidden sm:inline text-slate-400">|</span>
            <span className="hidden sm:inline text-slate-500">
              24/7 Multi-Super Speciality Care &amp; Multilingual AI Triage
            </span>
          </div>
          <span className="text-[#E11D6C] font-medium">Emergency: 108 / 112</span>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          {/* Logo */}
          <Link to="/" className="flex items-center gap-2.5 group">
            <div className="w-10 h-10 rounded-full bg-[#FDF2F6] border border-rose-200 flex items-center justify-center text-[#E11D6C] shadow-sm group-hover:scale-105 transition-transform duration-200">
              <HeartPulse className="w-5 h-5" />
            </div>
            <div>
              <span className="font-heading font-semibold text-lg text-slate-900 tracking-tight">
                MediCare <span className="text-[#E11D6C]">AI</span>
              </span>
              <span className="hidden sm:block text-[10px] uppercase tracking-[0.18em] text-slate-500 -mt-1">
                Hospital &amp; Triage
              </span>
            </div>
          </Link>

          {/* Desktop Nav */}
          <nav className="hidden lg:flex items-center gap-1" aria-label="Primary navigation">
            <NavLink to="/" end className={navLinkClass}>
              Home
            </NavLink>
            <NavLink to="/doctors" className={navLinkClass}>
              <span className="inline-flex items-center gap-1.5">
                <Stethoscope className="w-4 h-4" />
                Our Doctors
              </span>
            </NavLink>
            <NavLink to="/chat" className={navLinkClass}>
              <span className="inline-flex items-center gap-1.5">
                <MessageSquare className="w-4 h-4" />
                AI Triage Chat
              </span>
            </NavLink>
            {isAuthenticated && user?.role === "admin" && (
              <NavLink to="/admin" className={navLinkClass}>
                <span className="inline-flex items-center gap-1.5">
                  <LayoutDashboard className="w-4 h-4" />
                  Admin
                </span>
              </NavLink>
            )}
            {isAuthenticated && user?.role === "doctor" && (
              <NavLink to="/doctor/dashboard" className={navLinkClass}>
                <span className="inline-flex items-center gap-1.5">
                  <Stethoscope className="w-4 h-4" />
                  Doctor Portal
                </span>
              </NavLink>
            )}
            {isAuthenticated && (
              <NavLink to="/dashboard" className={navLinkClass}>
                <span className="inline-flex items-center gap-1.5">
                  <LayoutDashboard className="w-4 h-4" />
                  Dashboard
                </span>
              </NavLink>
            )}
          </nav>

          {/* Desktop Auth & Appointment CTA */}
          <div className="hidden lg:flex items-center gap-2.5">
            {isAuthenticated ? (
              <div className="flex items-center gap-2.5">
                <Link
                  to="/dashboard"
                  className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full border border-rose-200 bg-[#FFF5F8] text-sm font-medium text-slate-700 hover:border-[#E11D6C] transition-colors duration-200"
                >
                  <User className="w-4 h-4 text-[#E11D6C]" />
                  <span>{user?.full_name?.split(" ")[0] || "Patient"}</span>
                </Link>
                <Link
                  to="/doctors"
                  className="px-4 py-2 rounded-full text-xs font-semibold bg-[#E11D6C] text-white hover:bg-[#BE185D] shadow-sm transition-all duration-200"
                >
                  Book An Appointment
                </Link>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm font-medium text-slate-600 hover:text-[#DC2626] hover:bg-red-50 transition-colors duration-200"
                >
                  <LogOut className="w-4 h-4" />
                  Logout
                </button>
              </div>
            ) : (
              <>
                <Link
                  to="/login"
                  className="px-4 py-2 rounded-full text-sm font-medium text-slate-700 hover:text-[#E11D6C] transition-colors duration-200"
                >
                  Login
                </Link>
                <Link
                  to="/register"
                  className="px-4 py-2 rounded-full text-sm font-medium border border-rose-200 text-[#E11D6C] hover:bg-[#FFF5F8] transition-colors duration-200"
                >
                  Register
                </Link>
                <Link
                  to="/doctors"
                  className="px-5 py-2 rounded-full text-sm font-medium bg-[#E11D6C] text-white hover:bg-[#BE185D] shadow-sm transition-all duration-200"
                >
                  Book An Appointment
                </Link>
              </>
            )}
          </div>

          {/* Mobile / Tablet Hamburger */}
          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-label={mobileOpen ? "Close menu" : "Open menu"}
            className="lg:hidden p-2 rounded-full text-slate-700 hover:bg-[#FFF5F8]"
          >
            {mobileOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
          </button>
        </div>

        {/* Mobile / Tablet Quick Drawer */}
        {mobileOpen && (
          <div className="lg:hidden pb-4 pt-2 border-t border-rose-100 flex flex-col gap-1">
            <NavLink to="/" end className={navLinkClass} onClick={() => setMobileOpen(false)}>
              Home
            </NavLink>
            <NavLink to="/doctors" className={navLinkClass} onClick={() => setMobileOpen(false)}>
              Our Doctors
            </NavLink>
            <NavLink to="/chat" className={navLinkClass} onClick={() => setMobileOpen(false)}>
              AI Triage Chat
            </NavLink>
            {isAuthenticated ? (
              <>
                <NavLink
                  to="/dashboard"
                  className={navLinkClass}
                  onClick={() => setMobileOpen(false)}
                >
                  Dashboard ({user?.full_name?.split(" ")[0]})
                </NavLink>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="text-left px-3.5 py-2 rounded-full text-sm font-medium text-[#DC2626] hover:bg-red-50"
                >
                  Logout
                </button>
              </>
            ) : (
              <div className="flex flex-wrap gap-2 pt-2 px-1">
                <Link
                  to="/login"
                  onClick={() => setMobileOpen(false)}
                  className="flex-1 text-center px-4 py-2 rounded-full border border-rose-200 text-sm font-medium text-slate-700"
                >
                  Login
                </Link>
                <Link
                  to="/register"
                  onClick={() => setMobileOpen(false)}
                  className="flex-1 text-center px-4 py-2 rounded-full bg-[#E11D6C] text-white text-sm font-medium"
                >
                  Register
                </Link>
              </div>
            )}
          </div>
        )}
      </div>
    </header>
  );
}

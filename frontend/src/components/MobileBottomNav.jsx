import { NavLink } from "react-router-dom";
import { HeartHandshake, Home, LayoutDashboard, MessageSquare, Shield, Stethoscope, User } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function MobileBottomNav() {
  const { user, isAuthenticated } = useAuth();

  const portalTarget = !isAuthenticated
    ? { to: "/login", label: "Account", icon: User }
    : user?.role === "admin"
    ? { to: "/admin", label: "Admin", icon: Shield }
    : user?.role === "doctor"
    ? { to: "/doctor/dashboard", label: "Portal", icon: Stethoscope }
    : { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard };

  const tabs = [
    { to: "/", label: "Home", icon: Home, end: true },
    { to: "/doctors", label: "Doctors", icon: Stethoscope, end: false },
    { to: "/chat", label: "AI Chat", icon: MessageSquare, end: false },
    ...(isAuthenticated && user?.role === "patient"
      ? [{ to: "/care", label: "My Care", icon: HeartHandshake, end: false }]
      : []),
    { ...portalTarget, end: false },
  ];

  return (
    <nav
      aria-label="Mobile app navigation"
      className="lg:hidden fixed bottom-0 inset-x-0 z-40 bg-white/95 backdrop-blur-md border-t border-slate-200 shadow-[0_-4px_20px_rgba(11, 110, 124,0.08)]"
    >
      <div
        className={`grid ${tabs.length === 5 ? "grid-cols-5" : "grid-cols-4"} h-16 max-w-lg mx-auto px-2`}
      >
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <NavLink
              key={tab.to}
              to={tab.to}
              end={tab.end}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-0.5 text-[11px] font-medium transition-colors duration-150 ${
                  isActive ? "text-brand-600" : "text-slate-500 hover:text-brand-600"
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <span
                    className={`px-3.5 py-1 rounded-full transition-colors duration-150 ${
                      isActive ? "bg-brand-50 text-brand-600" : ""
                    }`}
                  >
                    <Icon className="w-5 h-5" />
                  </span>
                  <span className={isActive ? "font-semibold" : ""}>{tab.label}</span>
                </>
              )}
            </NavLink>
          );
        })}
      </div>
    </nav>
  );
}

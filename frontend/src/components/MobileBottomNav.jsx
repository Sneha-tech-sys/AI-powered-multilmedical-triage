import { NavLink } from "react-router-dom";
import { FileText, Home, LayoutDashboard, Shield, Sparkles, Stethoscope, User } from "lucide-react";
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
    { to: "/chat", label: "Ask AI", icon: Sparkles, end: false, primary: true },
    { to: "/reports", label: "Reports", icon: FileText, end: false },
    { ...portalTarget, end: false },
  ];

  return (
    <nav aria-label="Mobile app navigation" className="lg:hidden fixed bottom-0 inset-x-0 z-40 px-3 pb-safe pointer-events-none">
      <div className="pointer-events-auto mx-auto mb-2 max-w-md grid grid-cols-5 h-16 px-1.5 rounded-[26px] bg-white/90 backdrop-blur-xl border border-white shadow-[0_10px_40px_rgba(13,59,68,0.18)]">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <NavLink
              key={tab.to}
              to={tab.to}
              end={tab.end}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-0.5 text-[11px] font-medium transition-colors duration-150 ${
                  isActive ? "text-brand-700" : "text-slate-500"
                }`
              }
            >
              {({ isActive }) =>
                tab.primary ? (
                  <>
                    <span className="-mt-7 w-14 h-14 rounded-full bg-ink-900 text-white grid place-items-center ring-4 ring-white shadow-lg">
                      <Icon className="w-6 h-6" />
                    </span>
                    <span className={isActive ? "font-semibold text-brand-700" : ""}>{tab.label}</span>
                  </>
                ) : (
                  <>
                    <span className={`px-3.5 py-1 rounded-full transition-colors duration-150 ${isActive ? "bg-brand-50" : ""}`}>
                      <Icon className="w-5 h-5" />
                    </span>
                    <span className={isActive ? "font-semibold" : ""}>{tab.label}</span>
                  </>
                )
              }
            </NavLink>
          );
        })}
      </div>
    </nav>
  );
}

import { lazy, Suspense, useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { ToastProvider } from "./context/ToastContext";
import { AuthProvider } from "./context/AuthContext";
import { ChatProvider } from "./context/ChatContext";
import { SeniorModeProvider } from "./context/SeniorModeContext";
import Navbar from "./components/Navbar";
import MobileBottomNav from "./components/MobileBottomNav";
import Footer from "./components/Footer";
import ChatWidget from "./components/ChatWidget";
import ToastContainer from "./components/ToastContainer";
import ProtectedRoute from "./components/ProtectedRoute";
import SOSButton from "./components/SOSButton";
import ReminderEngine from "./components/ReminderEngine";
import Home from "./pages/Home";

// Route-level code splitting: only the landing page ships in the first bundle
const Login = lazy(() => import("./pages/Login"));
const Register = lazy(() => import("./pages/Register"));
const Chat = lazy(() => import("./pages/Chat"));
const Doctors = lazy(() => import("./pages/Doctors"));
const DoctorProfile = lazy(() => import("./pages/DoctorProfile"));
const Booking = lazy(() => import("./pages/Booking"));
const Payment = lazy(() => import("./pages/Payment"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Admin = lazy(() => import("./pages/Admin"));
const DoctorDashboard = lazy(() => import("./pages/DoctorDashboard"));
const Care = lazy(() => import("./pages/Care"));
const FamilyDashboard = lazy(() => import("./pages/FamilyDashboard"));

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" });
  }, [pathname]);
  return null;
}

function PageLoader() {
  return (
    <div className="min-h-[60vh] grid place-items-center" role="status" aria-live="polite">
      <span className="w-10 h-10 rounded-full border-[3px] border-brand-100 border-t-brand-600 animate-spin" />
      <span className="sr-only">Loading…</span>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <ScrollToTop />
      <ToastProvider>
        <SeniorModeProvider>
        <AuthProvider>
          <ChatProvider>
            <div className="min-h-screen flex flex-col bg-white text-ink-700 pb-16 lg:pb-0">
              <Navbar />
              <ToastContainer />
              <main className="flex-1">
                <Suspense fallback={<PageLoader />}>
                <Routes>
                  <Route path="/" element={<Home />} />
                  <Route path="/login" element={<Login />} />
                  <Route path="/register" element={<Register />} />
                  <Route path="/chat" element={<Chat />} />
                  <Route path="/doctors" element={<Doctors />} />
                  <Route path="/doctors/:id" element={<DoctorProfile />} />
                  <Route
                    path="/booking/:doctorId"
                    element={
                      <ProtectedRoute>
                        <Booking />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/payment/:appointmentId"
                    element={
                      <ProtectedRoute>
                        <Payment />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/dashboard"
                    element={
                      <ProtectedRoute>
                        <Dashboard />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/care"
                    element={
                      <ProtectedRoute allowedRoles={["patient"]}>
                        <Care />
                      </ProtectedRoute>
                    }
                  />
                  <Route path="/family/:token" element={<FamilyDashboard />} />
                  <Route
                    path="/admin"
                    element={
                      <ProtectedRoute allowedRoles={["admin"]}>
                        <Admin />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/doctor/dashboard"
                    element={
                      <ProtectedRoute allowedRoles={["doctor"]}>
                        <DoctorDashboard />
                      </ProtectedRoute>
                    }
                  />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
                </Suspense>
              </main>
              <Footer />
              <ChatWidget />
              <SOSButton />
              <ReminderEngine />
              <MobileBottomNav />
            </div>
          </ChatProvider>
        </AuthProvider>
        </SeniorModeProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}

import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { z } from "zod";
import { Lock, Mail } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { extractErrorMessage } from "../services/api";

const loginSchema = z.object({
  email: z.string().email("Please enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});

export default function Login() {
  const { login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const [form, setForm] = useState({ email: "", password: "" });
  const [errors, setErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);

  const redirectTo = location.state?.from?.pathname || "/dashboard";

  const handleSubmit = async (e) => {
    e.preventDefault();
    const parsed = loginSchema.safeParse(form);
    if (!parsed.success) {
      const fieldErrors = {};
      parsed.error.issues.forEach((issue) => {
        fieldErrors[issue.path[0]] = issue.message;
      });
      setErrors(fieldErrors);
      return;
    }

    setErrors({});
    setSubmitting(true);
    try {
      const loggedInUser = await login(parsed.data.email, parsed.data.password);
      showToast("Welcome back to MediCare AI.", "success");
      const roleHome =
        loggedInUser?.role === "admin"
          ? "/admin"
          : loggedInUser?.role === "doctor"
          ? "/doctor/dashboard"
          : "/dashboard";
      navigate(location.state?.from?.pathname || roleHome, { replace: true });
    } catch (err) {
      showToast(extractErrorMessage(err, "Invalid email or password."), "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-md mx-auto px-4 py-14">
      <div className="bg-white border border-rose-100 rounded-2xl shadow-sm p-6 sm:p-8">
        <div className="mb-6">
          <h1 className="font-heading text-2xl font-bold text-slate-800">Patient Login</h1>
          <p className="text-sm text-slate-500 mt-1">
            Sign in to book appointments, manage schedules, and view medical records.
          </p>
        </div>

        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <div>
            <label htmlFor="login-email" className="block text-sm font-medium text-slate-700 mb-1">
              Email Address
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                id="login-email"
                type="email"
                value={form.email}
                onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
                placeholder="patient@example.com"
                className="w-full pl-9 pr-3 py-2 rounded-xl border border-rose-200 text-sm focus:outline-none focus:border-[#E11D6C]"
              />
            </div>
            {errors.email && <p className="text-xs text-[#DC2626] mt-1">{errors.email}</p>}
          </div>

          <div>
            <label htmlFor="login-password" className="block text-sm font-medium text-slate-700 mb-1">
              Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                id="login-password"
                type="password"
                value={form.password}
                onChange={(e) => setForm((f) => ({ ...f, password: e.target.value }))}
                placeholder="Enter your password"
                className="w-full pl-9 pr-3 py-2 rounded-xl border border-rose-200 text-sm focus:outline-none focus:border-[#E11D6C]"
              />
            </div>
            {errors.password && <p className="text-xs text-[#DC2626] mt-1">{errors.password}</p>}
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-full bg-[#E11D6C] text-white font-medium text-sm hover:bg-[#BE185D] disabled:opacity-60 transition-colors duration-200"
          >
            {submitting ? "Signing in..." : "Login"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          New to MediCare AI?{" "}
          <Link to="/register" className="font-semibold text-[#E11D6C] hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}

import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { z } from "zod";
import { CreditCard, Lock, ShieldCheck, Wallet } from "lucide-react";
import api, { extractErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

function passesLuhn(rawDigits) {
  const digits = rawDigits.replace(/\s+/g, "");
  if (!/^\d{13,19}$/.test(digits)) return false;
  let sum = 0;
  let shouldDouble = false;
  for (let i = digits.length - 1; i >= 0; i -= 1) {
    let digit = parseInt(digits[i], 10);
    if (shouldDouble) {
      digit *= 2;
      if (digit > 9) digit -= 9;
    }
    sum += digit;
    shouldDouble = !shouldDouble;
  }
  return sum % 10 === 0;
}

function loadRazorpayScript() {
  return new Promise((resolve) => {
    if (window.Razorpay) {
      resolve(true);
      return;
    }
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

const paymentSchema = z.object({
  card_holder: z.string().trim().min(2, "Cardholder name is required."),
  card_number: z
    .string()
    .transform((v) => v.replace(/\s+/g, ""))
    .refine((v) => passesLuhn(v), "Invalid card number (failed Luhn checksum)."),
  expiry: z
    .string()
    .trim()
    .regex(/^(0[1-9]|1[0-2])\/\d{2}$/, "Expiry must be in MM/YY format."),
  cvv: z
    .string()
    .trim()
    .regex(/^\d{3,4}$/, "CVV must be 3 or 4 digits."),
});

export default function Payment() {
  const { appointmentId } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { showToast } = useToast();

  const [appointment, setAppointment] = useState(null);
  const [loading, setLoading] = useState(true);
  const [paying, setPaying] = useState(false);
  const [payingRazorpay, setPayingRazorpay] = useState(false);
  const [errors, setErrors] = useState({});
  // "razorpay" when the server has Razorpay keys, otherwise "sandbox" (demo, no real money)
  const [payMode, setPayMode] = useState(null);
  const [form, setForm] = useState({
    card_holder: "",
    card_number: "",
    expiry: "",
    cvv: "",
  });

  useEffect(() => {
    let active = true;
    async function loadAppointment() {
      setLoading(true);
      try {
        const res = await api.get(`/api/appointments/${appointmentId}`);
        if (active) setAppointment(res.data);
      } catch (err) {
        showToast(extractErrorMessage(err, "Appointment not found."), "error");
      } finally {
        if (active) setLoading(false);
      }
    }
    loadAppointment();
    api
      .get("/api/payments/config")
      .then((res) => active && setPayMode(res.data.mode))
      .catch(() => active && setPayMode("sandbox"));
    return () => {
      active = false;
    };
  }, [appointmentId, showToast]);

  const formatCardNumber = (value) => {
    const digits = value.replace(/\D/g, "").slice(0, 16);
    return digits.replace(/(.{4})/g, "$1 ").trim();
  };

  const fillSandboxCard = () => {
    setForm({
      card_holder: "Sandbox Test Patient",
      card_number: "4111 1111 1111 1111",
      expiry: "12/28",
      cvv: "123",
    });
    setErrors({});
  };

  const handleRazorpayCheckout = async () => {
    setPayingRazorpay(true);
    try {
      const loaded = await loadRazorpayScript();
      const createRes = await api.post("/api/payments/create", {
        appointment_id: Number(appointmentId),
        payment_method: "razorpay",
      });

      const orderData = createRes.data;
      if (orderData.razorpay_order_id && orderData.razorpay_key_id && loaded && window.Razorpay) {
        const rzp = new window.Razorpay({
          key: orderData.razorpay_key_id,
          amount: orderData.amount_paise || appointment.fee * 100,
          currency: orderData.currency || "INR",
          name: "MediCare AI Hospital",
          description: `Consultation with ${appointment.doctor?.name || "Specialist"}`,
          order_id: orderData.razorpay_order_id,
          prefill: {
            name: user?.full_name || "",
            email: user?.email || "",
            contact: user?.phone || "",
          },
          theme: { color: "#0B6E7C" },
          handler: async (rzpResponse) => {
            try {
              await api.post("/api/payments/verify", {
                payment_id: orderData.id,
                appointment_id: Number(appointmentId),
                razorpay_order_id: rzpResponse.razorpay_order_id,
                razorpay_payment_id: rzpResponse.razorpay_payment_id,
                razorpay_signature: rzpResponse.razorpay_signature,
              });
              showToast("Razorpay payment successful! Appointment confirmed.", "success");
              navigate("/dashboard", { replace: true });
            } catch (err) {
              showToast(extractErrorMessage(err, "Payment signature verification failed."), "error");
            }
          },
          modal: {
            ondismiss: () => {
              setPayingRazorpay(false);
            },
          },
        });
        rzp.open();
        return;
      }

      showToast(
        loaded
          ? "Razorpay is not configured on the server yet."
          : "Couldn't load Razorpay. Check your internet connection and try again.",
        "error"
      );
    } catch (err) {
      showToast(extractErrorMessage(err, "Unable to initiate Razorpay checkout."), "error");
    } finally {
      setPayingRazorpay(false);
    }
  };

  const handlePay = async (e) => {
    e.preventDefault();
    const parsed = paymentSchema.safeParse(form);
    if (!parsed.success) {
      const fieldErrors = {};
      parsed.error.issues.forEach((issue) => {
        fieldErrors[issue.path[0]] = issue.message;
      });
      setErrors(fieldErrors);
      return;
    }

    setErrors({});
    setPaying(true);
    try {
      const createRes = await api.post("/api/payments/create", {
        appointment_id: Number(appointmentId),
        payment_method: "card",
        card_number: parsed.data.card_number,
        expiry: parsed.data.expiry,
        cvv: parsed.data.cvv,
      });

      await api.post("/api/payments/verify", {
        payment_id: createRes.data.id,
        transaction_id: createRes.data.transaction_id,
        appointment_id: Number(appointmentId),
      });

      showToast("Payment successful! Appointment confirmed.", "success");
      navigate("/dashboard", { replace: true });
    } catch (err) {
      showToast(extractErrorMessage(err, "Payment failed. Please verify card details."), "error");
    } finally {
      setPaying(false);
    }
  };

  if (loading) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-10">
        <div className="bg-white border border-slate-200 rounded-2xl p-8 animate-pulse h-64" />
      </div>
    );
  }

  if (!appointment) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-16 text-center">
        <p className="text-slate-600">Appointment details unavailable.</p>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="mb-6">
        <h1 className="font-heading text-2xl font-bold text-slate-900">
          Consultation Payment
        </h1>
        <p className="text-sm text-slate-500 mt-1">
          {payMode === "sandbox"
            ? "Demo mode: no real money is charged."
            : "Pay securely with UPI / QR, cards, netbanking or wallets via Razorpay."}
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-12 gap-6">
        {/* Appointment Summary */}
        <div className="md:col-span-5">
          <div className="bg-white border border-slate-200 rounded-2xl shadow-sm p-5 space-y-4">
            <h2 className="font-heading font-semibold text-base text-slate-900">
              Appointment Summary
            </h2>
            <div className="space-y-2.5 text-sm border-t border-b border-slate-100 py-4">
              <div className="flex justify-between">
                <span className="text-slate-500">Doctor</span>
                <span className="font-medium text-slate-800">
                  {appointment.doctor?.name}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Specialty</span>
                <span className="text-brand-600 font-medium">{appointment.doctor?.specialty}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Date</span>
                <span className="font-medium text-slate-800">
                  {appointment.appointment_date}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Time Slot</span>
                <span className="font-medium text-slate-800">{appointment.slot_time}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Status</span>
                <span className="capitalize font-medium text-amber-700">{appointment.status}</span>
              </div>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-slate-600">Consultation Fee</span>
              <span className="font-heading text-2xl font-bold text-brand-600">
                &#8377;{appointment.fee}
              </span>
            </div>

            <div className="flex items-center gap-2 text-xs text-slate-500 bg-brand-50 border border-slate-200 rounded-xl p-3">
              <ShieldCheck className="w-4 h-4 text-brand-600 shrink-0" />
              <span>
                {payMode === "sandbox"
                  ? "Demo mode: online payments are not switched on yet, so no money is charged."
                  : "Payments are processed by Razorpay. We never see your card or bank details."}
              </span>
            </div>
          </div>
        </div>

        {/* Razorpay Checkout + Sandbox Card Fallback */}
        <div className="md:col-span-7 space-y-5">
          {/* Primary Razorpay Gateway Card */}
          {payMode === "razorpay" && (
          <div className="bg-white border border-slate-200 rounded-2xl shadow-sm p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Wallet className="w-5 h-5 text-brand-600" />
                <h2 className="font-heading font-semibold text-base text-slate-900">
                  Razorpay Checkout
                </h2>
              </div>
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-brand-50 text-brand-600 border border-slate-200">
                Secure
              </span>
            </div>
            <p className="text-xs text-slate-600">
              Scan a UPI QR code or pay with any UPI app, debit/credit card, netbanking or wallet.
            </p>
            <div className="flex flex-wrap gap-1.5">
              {["UPI / QR", "Cards", "Netbanking", "Wallets"].map((m) => (
                <span key={m} className="px-2.5 py-1 rounded-full bg-brand-50 text-brand-700 text-xs font-medium">
                  {m}
                </span>
              ))}
            </div>
            <button
              type="button"
              onClick={handleRazorpayCheckout}
              disabled={payingRazorpay}
              className="w-full py-3 rounded-full bg-brand-600 text-white font-semibold text-sm hover:bg-brand-700 disabled:opacity-60 transition-colors flex items-center justify-center gap-2 shadow-sm"
            >
              <Lock className="w-4 h-4" />
              <span>
                {payingRazorpay
                  ? "Opening Razorpay..."
                  : `Pay ₹${appointment.fee} with Razorpay`}
              </span>
            </button>
          </div>

          )}

          {/* Demo card form: only when Razorpay keys are not configured */}
          {payMode === "sandbox" && (
          <div className="bg-white border border-slate-200 rounded-2xl shadow-sm p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <CreditCard className="w-5 h-5 text-brand-600" />
                <h2 className="font-heading font-semibold text-base text-slate-900">
                  Demo payment
                </h2>
              </div>
              <button
                type="button"
                onClick={fillSandboxCard}
                className="text-xs font-medium text-brand-600 hover:underline"
              >
                Fill Sandbox Test Card
              </button>
            </div>

            <form onSubmit={handlePay} noValidate className="space-y-4">
              <div>
                <label
                  htmlFor="card-holder"
                  className="block text-xs font-medium text-slate-600 mb-1"
                >
                  Cardholder Name
                </label>
                <input
                  id="card-holder"
                  type="text"
                  value={form.card_holder}
                  onChange={(e) => setForm((f) => ({ ...f, card_holder: e.target.value }))}
                  placeholder="Ananya Verma"
                  className="w-full px-3.5 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-brand-600"
                />
                {errors.card_holder && (
                  <p className="text-xs text-[#DC2626] mt-1">{errors.card_holder}</p>
                )}
              </div>

              <div>
                <label
                  htmlFor="card-number"
                  className="block text-xs font-medium text-slate-600 mb-1"
                >
                  Card Number
                </label>
                <input
                  id="card-number"
                  type="text"
                  inputMode="numeric"
                  value={form.card_number}
                  onChange={(e) =>
                    setForm((f) => ({ ...f, card_number: formatCardNumber(e.target.value) }))
                  }
                  placeholder="4111 1111 1111 1111"
                  className="w-full px-3.5 py-2 rounded-xl border border-slate-200 text-sm tracking-wider focus:outline-none focus:border-brand-600"
                />
                {errors.card_number && (
                  <p className="text-xs text-[#DC2626] mt-1">{errors.card_number}</p>
                )}
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label
                    htmlFor="card-expiry"
                    className="block text-xs font-medium text-slate-600 mb-1"
                  >
                    Expiry (MM/YY)
                  </label>
                  <input
                    id="card-expiry"
                    type="text"
                    maxLength={5}
                    value={form.expiry}
                    onChange={(e) => setForm((f) => ({ ...f, expiry: e.target.value }))}
                    placeholder="12/28"
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-brand-600"
                  />
                  {errors.expiry && (
                    <p className="text-xs text-[#DC2626] mt-1">{errors.expiry}</p>
                  )}
                </div>

                <div>
                  <label
                    htmlFor="card-cvv"
                    className="block text-xs font-medium text-slate-600 mb-1"
                  >
                    CVV
                  </label>
                  <input
                    id="card-cvv"
                    type="password"
                    maxLength={4}
                    value={form.cvv}
                    onChange={(e) =>
                      setForm((f) => ({ ...f, cvv: e.target.value.replace(/\D/g, "") }))
                    }
                    placeholder="123"
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-brand-600"
                  />
                  {errors.cvv && <p className="text-xs text-[#DC2626] mt-1">{errors.cvv}</p>}
                </div>
              </div>

              <button
                type="submit"
                disabled={paying}
                className="w-full mt-2 py-2.5 rounded-full border border-slate-200 text-slate-700 font-medium text-sm hover:border-brand-600 hover:text-brand-600 disabled:opacity-60 transition-colors flex items-center justify-center gap-2"
              >
                <Lock className="w-4 h-4" />
                <span>{paying ? "Processing..." : `Pay ₹${appointment.fee} (demo)`}</span>
              </button>
            </form>
          </div>
          )}
        </div>
      </div>
    </div>
  );
}

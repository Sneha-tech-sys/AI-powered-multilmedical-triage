import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { z } from "zod";
import { CreditCard, Lock, ShieldCheck } from "lucide-react";
import api, { extractErrorMessage } from "../services/api";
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
  const { showToast } = useToast();

  const [appointment, setAppointment] = useState(null);
  const [loading, setLoading] = useState(true);
  const [paying, setPaying] = useState(false);
  const [errors, setErrors] = useState({});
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
        <div className="bg-white border border-rose-100 rounded-lg p-8 animate-pulse h-64" />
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
        <h1 className="font-heading text-2xl font-bold text-slate-800">
          Consultation Payment (Sandbox)
        </h1>
        <p className="text-sm text-slate-500 mt-1">
          Razorpay-style sandbox checkout with Luhn card validation.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-12 gap-6">
        {/* Appointment Summary */}
        <div className="md:col-span-5">
          <div className="bg-white border border-rose-100 rounded-lg shadow-sm p-5 space-y-4">
            <h2 className="font-heading font-semibold text-base text-slate-800">
              Appointment Summary
            </h2>
            <div className="space-y-2.5 text-sm border-t border-b border-gray-100 py-4">
              <div className="flex justify-between">
                <span className="text-slate-500">Doctor</span>
                <span className="font-medium text-slate-800">
                  {appointment.doctor?.name}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Specialty</span>
                <span className="text-slate-800">{appointment.doctor?.specialty}</span>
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
              <span className="font-heading text-2xl font-bold text-[#E11D6C]">
                &#8377;{appointment.fee}
              </span>
            </div>

            <div className="flex items-center gap-2 text-xs text-slate-500 bg-gray-50 border border-rose-100 rounded-lg p-3">
              <ShieldCheck className="w-4 h-4 text-[#E11D6C] shrink-0" />
              <span>Sandbox mode: No real money will be charged.</span>
            </div>
          </div>
        </div>

        {/* Mock Payment Form */}
        <div className="md:col-span-7">
          <div className="bg-white border border-rose-100 rounded-lg shadow-sm p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <CreditCard className="w-5 h-5 text-[#E11D6C]" />
                <h2 className="font-heading font-semibold text-base text-slate-800">
                  Card Details
                </h2>
              </div>
              <button
                type="button"
                onClick={fillSandboxCard}
                className="text-xs font-medium text-[#E11D6C] hover:underline"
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
                  placeholder="Name on card"
                  className="w-full px-3 py-2 rounded-lg border border-rose-100 text-sm focus:outline-none focus:border-[#E11D6C]"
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
                  className="w-full px-3 py-2 rounded-lg border border-rose-100 text-sm tracking-wider focus:outline-none focus:border-[#E11D6C]"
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
                    className="w-full px-3 py-2 rounded-lg border border-rose-100 text-sm focus:outline-none focus:border-[#E11D6C]"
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
                    inputMode="numeric"
                    value={form.cvv}
                    onChange={(e) =>
                      setForm((f) => ({ ...f, cvv: e.target.value.replace(/\D/g, "") }))
                    }
                    placeholder="123"
                    className="w-full px-3 py-2 rounded-lg border border-rose-100 text-sm focus:outline-none focus:border-[#E11D6C]"
                  />
                  {errors.cvv && <p className="text-xs text-[#DC2626] mt-1">{errors.cvv}</p>}
                </div>
              </div>

              <button
                type="submit"
                disabled={paying}
                className="w-full mt-2 py-3 rounded-lg bg-[#E11D6C] text-white font-medium text-sm hover:bg-[#BE185D] disabled:opacity-60 transition-colors flex items-center justify-center gap-2"
              >
                <Lock className="w-4 h-4" />
                <span>{paying ? "Processing Payment..." : `Pay ₹${appointment.fee}`}</span>
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}

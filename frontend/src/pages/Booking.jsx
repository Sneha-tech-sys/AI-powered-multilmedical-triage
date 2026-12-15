import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { z } from "zod";
import { Calendar, CheckCircle2, Clock, FileText, User } from "lucide-react";
import api, { extractErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

const bookingSchema = z.object({
  appointment_date: z.string().min(1, "Please select an appointment date."),
  slot_time: z.string().min(1, "Please select a time slot."),
  patient_age: z.coerce
    .number({ invalid_type_error: "Enter a valid age." })
    .int()
    .min(0, "Age must be 0 or above.")
    .max(120, "Age must be 120 or below."),
  patient_gender: z.string().min(1, "Please select gender."),
  reason: z.string().trim().min(3, "Please provide a brief reason for your visit."),
  notes: z.string().optional(),
});

export default function Booking() {
  const { doctorId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { showToast } = useToast();

  const [doctor, setDoctor] = useState(null);
  const [slots, setSlots] = useState([]);
  const [loadingDoctor, setLoadingDoctor] = useState(true);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errors, setErrors] = useState({});

  const next14Days = useMemo(() => {
    const list = [];
    const now = new Date();
    for (let i = 0; i < 14; i += 1) {
      const d = new Date(now);
      d.setDate(now.getDate() + i);
      list.push(d.toISOString().split("T")[0]);
    }
    return list;
  }, []);

  const [selectedDate, setSelectedDate] = useState(
    location.state?.selectedDate || next14Days[0]
  );
  const [selectedSlot, setSelectedSlot] = useState(location.state?.selectedSlot || "");
  const [form, setForm] = useState({
    patient_age: user?.age ? String(user.age) : "",
    patient_gender: user?.gender || "Male",
    reason: "",
    notes: "",
  });

  useEffect(() => {
    let active = true;
    async function loadDoctor() {
      setLoadingDoctor(true);
      try {
        const res = await api.get(`/api/doctors/${doctorId}`);
        if (active) setDoctor(res.data);
      } catch (err) {
        showToast(extractErrorMessage(err, "Doctor not found."), "error");
      } finally {
        if (active) setLoadingDoctor(false);
      }
    }
    loadDoctor();
    return () => {
      active = false;
    };
  }, [doctorId, showToast]);

  useEffect(() => {
    let active = true;
    async function loadDateSlots() {
      if (!selectedDate) return;
      setLoadingSlots(true);
      try {
        const res = await api.get(`/api/doctors/${doctorId}/slots`, {
          params: { date: selectedDate },
        });
        if (active) {
          setSlots(res.data || []);
        }
      } catch {
        if (active) setSlots([]);
      } finally {
        if (active) setLoadingSlots(false);
      }
    }
    loadDateSlots();
    return () => {
      active = false;
    };
  }, [doctorId, selectedDate]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const parsed = bookingSchema.safeParse({
      appointment_date: selectedDate,
      slot_time: selectedSlot,
      ...form,
    });

    if (!parsed.success) {
      const fieldErrors = {};
      parsed.error.issues.forEach((issue) => {
        fieldErrors[issue.path[0]] = issue.message;
      });
      setErrors(fieldErrors);
      showToast("Please complete all required booking steps.", "error");
      return;
    }

    setErrors({});
    setSubmitting(true);
    try {
      const res = await api.post("/api/appointments", {
        doctor_id: Number(doctorId),
        appointment_date: parsed.data.appointment_date,
        slot_time: parsed.data.slot_time,
        patient_age: parsed.data.patient_age,
        patient_gender: parsed.data.patient_gender,
        reason: parsed.data.reason,
        notes: parsed.data.notes || null,
      });
      showToast("Slot reserved. Proceed to payment to confirm.", "success");
      navigate(`/payment/${res.data.id}`);
    } catch (err) {
      showToast(extractErrorMessage(err, "Could not book this slot."), "error");
    } finally {
      setSubmitting(false);
    }
  };

  if (loadingDoctor) {
    return (
      <div className="max-w-5xl mx-auto px-4 py-10">
        <div className="bg-white border border-slate-200 rounded-lg p-8 animate-pulse h-64" />
      </div>
    );
  }

  if (!doctor) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-16 text-center">
        <p className="text-slate-600">Selected doctor could not be found.</p>
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div>
        <h1 className="font-heading text-2xl font-bold text-slate-800">Book Appointment</h1>
        <p className="text-sm text-slate-500 mt-1">
          Complete the steps below and proceed to payment to confirm your consultation.
        </p>
      </div>

      {/* Step 1: Doctor Summary */}
      <section className="bg-white border border-slate-200 rounded-lg shadow-sm p-5">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-brand-600 mb-3">
          <CheckCircle2 className="w-4 h-4" />
          <span>Step 1 &mdash; Selected Specialist</span>
        </div>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <img
              src={doctor.photo_url}
              alt={doctor.name}
              className="w-16 h-16 rounded-lg object-cover object-top bg-white border border-slate-200"
            />
            <div>
              <h2 className="font-heading font-semibold text-lg text-slate-800">{doctor.name}</h2>
              <p className="text-sm text-brand-600 font-medium">{doctor.specialty}</p>
              <p className="text-xs text-slate-500">{doctor.hospital}</p>
            </div>
          </div>
          <div className="sm:text-right">
            <span className="text-xs text-slate-500 block">Consultation Fee</span>
            <span className="font-heading text-xl font-bold text-slate-800">&#8377;{doctor.fee}</span>
          </div>
        </div>
      </section>

      <form onSubmit={handleSubmit} className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 space-y-6">
          {/* Step 2: Date & Time Slots */}
          <section className="bg-white border border-slate-200 rounded-lg shadow-sm p-5 space-y-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-brand-600">
              <Calendar className="w-4 h-4" />
              <span>Step 2 &mdash; Select Date &amp; Time Slot (Next 14 Days)</span>
            </div>

            <div className="flex gap-2 overflow-x-auto pb-2">
              {next14Days.map((dateStr) => {
                const d = new Date(`${dateStr}T00:00:00`);
                const weekday = d.toLocaleDateString("en-IN", { weekday: "short" });
                const dayMonth = d.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
                const isSelected = selectedDate === dateStr;
                return (
                  <button
                    key={dateStr}
                    type="button"
                    onClick={() => {
                      setSelectedDate(dateStr);
                      setSelectedSlot("");
                    }}
                    className={`shrink-0 px-3 py-2 rounded-lg border text-center min-w-[74px] transition-colors ${
                      isSelected
                        ? "bg-brand-600 text-white border-brand-600"
                        : "bg-gray-50 text-slate-700 border-slate-200 hover:border-brand-600"
                    }`}
                  >
                    <span className="block text-[11px] opacity-80">{weekday}</span>
                    <span className="block text-xs font-semibold">{dayMonth}</span>
                  </button>
                );
              })}
            </div>
            {errors.appointment_date && (
              <p className="text-xs text-[#DC2626]">{errors.appointment_date}</p>
            )}

            <div>
              <p className="text-xs font-medium text-slate-600 mb-2 flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5 text-brand-600" />
                Available Time Slots
              </p>
              {loadingSlots ? (
                <div className="grid grid-cols-3 sm:grid-cols-4 gap-2">
                  {Array.from({ length: 6 }).map((_, idx) => (
                    <div key={idx} className="h-9 bg-gray-100 rounded-lg animate-pulse" />
                  ))}
                </div>
              ) : slots.length > 0 ? (
                <div className="grid grid-cols-3 sm:grid-cols-4 gap-2.5">
                  {slots.map((slot) => {
                    const isPicked = selectedSlot === slot.start_time;
                    return (
                      <button
                        key={slot.id}
                        type="button"
                        disabled={slot.is_booked}
                        onClick={() => setSelectedSlot(slot.start_time)}
                        className={`py-2 px-3 rounded-lg text-xs font-medium border transition-colors ${
                          slot.is_booked
                            ? "bg-gray-100 text-slate-400 border-slate-200 cursor-not-allowed line-through"
                            : isPicked
                            ? "bg-brand-600 text-white border-brand-600"
                            : "bg-white text-slate-700 border-slate-200 hover:border-brand-600 hover:text-brand-600"
                        }`}
                      >
                        {slot.start_time}
                      </button>
                    );
                  })}
                </div>
              ) : (
                <p className="text-xs text-slate-500 bg-gray-50 border border-slate-200 rounded-lg p-3">
                  Doctor is unavailable on this date. Please select another day.
                </p>
              )}
              {errors.slot_time && (
                <p className="text-xs text-[#DC2626] mt-1.5">{errors.slot_time}</p>
              )}
            </div>
          </section>

          {/* Step 3: Patient Details */}
          <section className="bg-white border border-slate-200 rounded-lg shadow-sm p-5 space-y-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-brand-600">
              <User className="w-4 h-4" />
              <span>Step 3 &mdash; Patient Details</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="sm:col-span-1">
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Patient Name
                </label>
                <input
                  type="text"
                  value={user?.full_name || ""}
                  disabled
                  className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-gray-50 text-sm text-slate-600"
                />
              </div>
              <div>
                <label htmlFor="patient-age" className="block text-xs font-medium text-slate-600 mb-1">
                  Age *
                </label>
                <input
                  id="patient-age"
                  type="number"
                  min="0"
                  max="120"
                  value={form.patient_age}
                  onChange={(e) => setForm((f) => ({ ...f, patient_age: e.target.value }))}
                  placeholder="e.g. 29"
                  className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm focus:outline-none focus:border-brand-600"
                />
                {errors.patient_age && (
                  <p className="text-xs text-[#DC2626] mt-1">{errors.patient_age}</p>
                )}
              </div>
              <div>
                <label htmlFor="patient-gender" className="block text-xs font-medium text-slate-600 mb-1">
                  Gender *
                </label>
                <select
                  id="patient-gender"
                  value={form.patient_gender}
                  onChange={(e) => setForm((f) => ({ ...f, patient_gender: e.target.value }))}
                  className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white focus:outline-none focus:border-brand-600"
                >
                  <option value="Male">Male</option>
                  <option value="Female">Female</option>
                  <option value="Other">Other</option>
                </select>
                {errors.patient_gender && (
                  <p className="text-xs text-[#DC2626] mt-1">{errors.patient_gender}</p>
                )}
              </div>
            </div>

            <div>
              <label htmlFor="visit-reason" className="block text-xs font-medium text-slate-600 mb-1">
                Reason for Visit *
              </label>
              <input
                id="visit-reason"
                type="text"
                value={form.reason}
                onChange={(e) => setForm((f) => ({ ...f, reason: e.target.value }))}
                placeholder="e.g. Persistent chest tightness / Follow-up consultation"
                className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm focus:outline-none focus:border-brand-600"
              />
              {errors.reason && <p className="text-xs text-[#DC2626] mt-1">{errors.reason}</p>}
            </div>

            <div>
              <label htmlFor="symptom-notes" className="block text-xs font-medium text-slate-600 mb-1">
                Symptoms &amp; Notes (Optional)
              </label>
              <textarea
                id="symptom-notes"
                rows={3}
                value={form.notes}
                onChange={(e) => setForm((f) => ({ ...f, notes: e.target.value }))}
                placeholder="Mention duration, severity, or ongoing medications..."
                className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm focus:outline-none focus:border-brand-600"
              />
            </div>
          </section>
        </div>

        {/* Step 4: Summary Card */}
        <aside className="lg:col-span-4">
          <div className="bg-white border border-slate-200 rounded-lg shadow-sm p-5 sticky top-24 space-y-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-brand-600">
              <FileText className="w-4 h-4" />
              <span>Step 4 &mdash; Booking Summary</span>
            </div>

            <div className="space-y-2.5 text-sm border-t border-b border-gray-100 py-4">
              <div className="flex justify-between">
                <span className="text-slate-500">Doctor</span>
                <span className="font-medium text-slate-800">{doctor.name}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Specialty</span>
                <span className="text-slate-800">{doctor.specialty}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Date</span>
                <span className="font-medium text-slate-800">{selectedDate || "—"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Slot</span>
                <span className="font-medium text-slate-800">{selectedSlot || "Not selected"}</span>
              </div>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-slate-600">Total Fee</span>
              <span className="font-heading text-xl font-bold text-slate-800">&#8377;{doctor.fee}</span>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 rounded-lg bg-brand-600 text-white font-medium text-sm hover:bg-brand-700 disabled:opacity-60 transition-colors"
            >
              {submitting ? "Reserving Slot..." : "Proceed to Payment"}
            </button>
          </div>
        </aside>
      </form>
    </div>
  );
}

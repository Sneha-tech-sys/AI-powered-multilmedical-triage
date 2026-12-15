import { useEffect, useState } from "react";
import { Calendar, CheckCircle2, FileText, Stethoscope, Upload, Video, XCircle } from "lucide-react";
import api, { extractErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export default function DoctorDashboard() {
  const { user } = useAuth();
  const { showToast } = useToast();

  const [tab, setTab] = useState("appointments");
  const [appointments, setAppointments] = useState([]);
  const [schedule, setSchedule] = useState([]);
  const [loading, setLoading] = useState(true);

  const [rxAppt, setRxAppt] = useState(null);
  const [rxText, setRxText] = useState("");
  const [rxFile, setRxFile] = useState(null);
  const [savingRx, setSavingRx] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const [apptsRes, schedRes] = await Promise.all([
        api.get("/api/doctor/appointments"),
        api.get("/api/doctor/schedule"),
      ]);
      setAppointments(apptsRes.data || []);
      setSchedule(schedRes.data || []);
    } catch (err) {
      showToast(extractErrorMessage(err, "Failed to load doctor portal."), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const updateAppointmentStatus = async (id, nextStatus) => {
    try {
      await api.patch(`/api/doctor/appointments/${id}`, { status: nextStatus });
      showToast(`Appointment marked as ${nextStatus}.`, "success");
      await loadData();
    } catch (err) {
      showToast(extractErrorMessage(err, "Failed to update appointment status."), "error");
    }
  };

  const toggleSlot = async (slotId) => {
    try {
      const res = await api.patch(`/api/doctor/slots/${slotId}`);
      setSchedule((prev) =>
        prev.map((s) => (s.id === slotId ? { ...s, is_booked: res.data.is_booked } : s))
      );
      showToast("Slot availability updated.", "success");
    } catch (err) {
      showToast(extractErrorMessage(err, "Failed to toggle slot."), "error");
    }
  };

  const handleSavePrescription = async (e) => {
    e.preventDefault();
    if (!rxAppt) return;
    setSavingRx(true);
    try {
      const formData = new FormData();
      if (rxText.trim()) formData.append("prescription_text", rxText.trim());
      if (rxFile) formData.append("file", rxFile);
      await api.post(`/api/doctor/appointments/${rxAppt.id}/prescription`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      showToast("Prescription saved successfully.", "success");
      setRxAppt(null);
      setRxText("");
      setRxFile(null);
      await loadData();
    } catch (err) {
      showToast(extractErrorMessage(err, "Failed to save prescription."), "error");
    } finally {
      setSavingRx(false);
    }
  };

  // Group schedule slots by date for weekly calendar view
  const groupedSlots = schedule.reduce((acc, slot) => {
    if (!acc[slot.date]) acc[slot.date] = [];
    acc[slot.date].push(slot);
    return acc;
  }, {});

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-600 bg-brand-50 border border-slate-200 px-3 py-1 rounded-full mb-2">
            <Stethoscope className="w-3.5 h-3.5" />
            <span>Doctor Portal</span>
          </div>
          <h1 className="font-heading text-2xl sm:text-3xl font-semibold text-slate-900">
            Welcome, {user?.full_name || "Doctor"}
          </h1>
        </div>

        <div className="inline-flex rounded-full border border-slate-200 bg-brand-50 p-1">
          <button
            type="button"
            onClick={() => setTab("appointments")}
            className={`px-4 py-1.5 rounded-full text-xs font-semibold transition-colors ${
              tab === "appointments" ? "bg-brand-600 text-white" : "text-slate-600"
            }`}
          >
            Appointments ({appointments.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("schedule")}
            className={`px-4 py-1.5 rounded-full text-xs font-semibold transition-colors ${
              tab === "schedule" ? "bg-brand-600 text-white" : "text-slate-600"
            }`}
          >
            Weekly Schedule
          </button>
        </div>
      </div>

      {loading ? (
        <div className="bg-white border border-slate-200 rounded-2xl p-10 text-center text-sm text-slate-500">
          Loading doctor portal...
        </div>
      ) : tab === "appointments" ? (
        <div className="space-y-4">
          {appointments.length === 0 ? (
            <div className="bg-white border border-slate-200 rounded-2xl p-8 text-center text-sm text-slate-500">
              No appointments scheduled for your profile yet.
            </div>
          ) : (
            appointments.map((appt) => (
              <div
                key={appt.id}
                className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col lg:flex-row lg:items-center justify-between gap-4"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-heading font-semibold text-base text-slate-900">
                      {appt.patient?.full_name || "Patient"}
                    </h3>
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-brand-50 text-brand-600 border border-slate-200 capitalize">
                      {appt.status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500">
                    {appt.appointment_date} &bull; {appt.slot_time} &bull; Age {appt.patient_age},{" "}
                    {appt.patient_gender}
                  </p>
                  <p className="text-sm text-slate-700">
                    <span className="font-medium">Reason:</span> {appt.reason}
                  </p>
                  {appt.prescription_text && (
                    <p className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-xl px-3 py-1.5 mt-1">
                      <strong>Rx:</strong> {appt.prescription_text}
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {appt.status === "pending" && (
                    <>
                      <button
                        type="button"
                        onClick={() => updateAppointmentStatus(appt.id, "confirmed")}
                        className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded-full bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => updateAppointmentStatus(appt.id, "cancelled")}
                        className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded-full bg-red-600 text-white text-xs font-medium hover:bg-red-700"
                      >
                        <XCircle className="w-3.5 h-3.5" />
                        Reject
                      </button>
                    </>
                  )}
                  {appt.status === "confirmed" && (
                    <button
                      type="button"
                      onClick={() => updateAppointmentStatus(appt.id, "completed")}
                      className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded-full bg-brand-600 text-white text-xs font-medium hover:bg-brand-700"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Mark Complete
                    </button>
                  )}
                  {appt.video_room_url && (
                    <a
                      href={appt.video_room_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded-full border border-brand-600 text-xs font-medium text-brand-700 hover:bg-brand-50"
                    >
                      <Video className="w-3.5 h-3.5" />
                      Video call
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setRxAppt(appt);
                      setRxText(appt.prescription_text || "");
                    }}
                    className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded-full border border-slate-200 text-xs font-medium text-slate-700 hover:border-brand-600 hover:text-brand-600"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    Prescription
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {Object.entries(groupedSlots)
            .slice(0, 7)
            .map(([day, slots]) => (
              <div
                key={day}
                className="bg-white border border-slate-200 rounded-2xl p-4 shadow-sm space-y-3"
              >
                <div className="flex items-center gap-2 font-heading font-semibold text-sm text-slate-900">
                  <Calendar className="w-4 h-4 text-brand-600" />
                  <span>{day}</span>
                </div>
                <div className="grid grid-cols-3 gap-2">
                  {slots.map((slot) => (
                    <button
                      key={slot.id}
                      type="button"
                      onClick={() => toggleSlot(slot.id)}
                      className={`px-2 py-1.5 rounded-xl text-xs font-medium border transition-colors ${
                        slot.is_booked
                          ? "bg-slate-100 border-slate-200 text-slate-400 line-through"
                          : "bg-brand-50 border-slate-200 text-brand-600 hover:bg-brand-600 hover:text-white"
                      }`}
                    >
                      {slot.start_time}
                    </button>
                  ))}
                </div>
              </div>
            ))}
        </div>
      )}

      {/* Prescription Modal */}
      {rxAppt && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white border border-slate-200 rounded-2xl max-w-md w-full p-6 shadow-xl space-y-4">
            <h2 className="font-heading font-semibold text-lg text-slate-900">
              Prescription for {rxAppt.patient?.full_name}
            </h2>
            <form onSubmit={handleSavePrescription} className="space-y-3">
              <textarea
                rows={4}
                value={rxText}
                onChange={(e) => setRxText(e.target.value)}
                placeholder="Enter prescription instructions, follow-up notes..."
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-brand-600"
              />
              <label className="flex items-center gap-2 text-xs text-slate-600 cursor-pointer border border-dashed border-slate-200 rounded-xl p-3 hover:bg-brand-50">
                <Upload className="w-4 h-4 text-brand-600" />
                <span>{rxFile ? rxFile.name : "Optional: Upload prescription PDF"}</span>
                <input
                  type="file"
                  accept="application/pdf"
                  className="hidden"
                  onChange={(e) => setRxFile(e.target.files?.[0] || null)}
                />
              </label>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => {
                    setRxAppt(null);
                    setRxFile(null);
                  }}
                  className="px-4 py-2 rounded-full border border-slate-200 text-xs font-medium text-slate-600"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingRx}
                  className="px-5 py-2 rounded-full bg-brand-600 text-white text-xs font-medium hover:bg-brand-700 disabled:opacity-50"
                >
                  {savingRx ? "Saving..." : "Save Prescription"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

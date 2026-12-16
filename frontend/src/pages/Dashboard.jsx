import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Calendar,
  CalendarClock,
  CreditCard,
  Eye,
  FileText,
  IndianRupee,
  MessageSquare,
  User,
  Video,
  X,
} from "lucide-react";
import api, { extractErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useChat } from "../context/ChatContext";
import { useToast } from "../context/ToastContext";
import RecordsPanel from "../components/reports/RecordsPanel";

const TABS = [
  { id: "appointments", label: "My Appointments", icon: Calendar },
  { id: "profile", label: "My Profile", icon: User },
  { id: "payments", label: "Payment History", icon: CreditCard },
  { id: "reports", label: "My Reports", icon: FileText },
  { id: "chats", label: "Chat History", icon: MessageSquare },
];

const STATUS_BADGE = {
  pending: "bg-amber-50 text-amber-700 border-amber-200",
  confirmed: "bg-brand-50 text-brand-600 border-slate-200",
  completed: "bg-slate-100 text-slate-700 border-slate-200",
  cancelled: "bg-red-50 text-[#DC2626] border-red-200",
};

function hoursUntil(appt) {
  const scheduled = new Date(`${appt.appointment_date}T${appt.slot_time}:00`);
  return (scheduled.getTime() - Date.now()) / (60 * 60 * 1000);
}

// Cancelling stays possible until the visit (late = no refund), so a patient who can't come
// frees the slot for someone else instead of becoming a no-show.
function canCancelAppointment(appt) {
  if (appt.status === "cancelled" || appt.status === "completed") return false;
  return hoursUntil(appt) > 0;
}

export default function Dashboard() {
  const { user, updateProfile } = useAuth();
  const { loadSession } = useChat();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState("appointments");
  const [appointments, setAppointments] = useState([]);
  const [payments, setPayments] = useState([]);
  const [chatSessions, setChatSessions] = useState([]);
  const [loading, setLoading] = useState(true);

  // Profile form state
  const [profileForm, setProfileForm] = useState({
    full_name: user?.full_name || "",
    phone: user?.phone || "",
    age: user?.age ?? "",
    gender: user?.gender || "",
    sms_reminders: user?.sms_reminders ?? true,
    address: user?.address || "",
  });
  const [savingProfile, setSavingProfile] = useState(false);

  // Modals
  const [viewingAppt, setViewingAppt] = useState(null);
  const [rescheduleAppt, setRescheduleAppt] = useState(null);
  const [rescheduleDate, setRescheduleDate] = useState("");
  const [rescheduleSlot, setRescheduleSlot] = useState("");
  const [availableSlots, setAvailableSlots] = useState([]);
  const [rescheduling, setRescheduling] = useState(false);

  const loadDashboardData = useCallback(async () => {
    setLoading(true);
    try {
      const [apptRes, payRes, chatRes] = await Promise.all([
        api.get("/api/appointments"),
        api.get("/api/payments"),
        api.get("/api/chat/sessions"),
      ]);
      setAppointments(apptRes.data || []);
      setPayments(payRes.data || []);
      setChatSessions(chatRes.data || []);
    } catch (err) {
      showToast(extractErrorMessage(err, "Failed to load dashboard data."), "error");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadDashboardData();
  }, [loadDashboardData]);

  useEffect(() => {
    if (user) {
      setProfileForm({
        full_name: user.full_name || "",
        phone: user.phone || "",
        age: user.age ?? "",
        gender: user.gender || "",
        sms_reminders: user.sms_reminders ?? true,
        address: user.address || "",
      });
    }
  }, [user]);

  // Stats
  const stats = useMemo(() => {
    const todayStr = new Date().toISOString().split("T")[0];
    const upcoming = appointments.filter(
      (a) => a.status !== "cancelled" && a.appointment_date >= todayStr
    ).length;
    const totalSpent = payments
      .filter((p) => p.status === "success")
      .reduce((acc, p) => acc + (p.amount || 0), 0);
    return {
      total: appointments.length,
      upcoming,
      totalSpent,
    };
  }, [appointments, payments]);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await updateProfile({
        full_name: profileForm.full_name,
        phone: profileForm.phone,
        age: profileForm.age === "" ? null : Number(profileForm.age),
        gender: profileForm.gender || null,
        address: profileForm.address || null,
        sms_reminders: profileForm.sms_reminders,
      });
      showToast("Profile updated successfully.", "success");
    } catch (err) {
      showToast(err.message || "Could not update profile.", "error");
    } finally {
      setSavingProfile(false);
    }
  };

  const handleCancel = async (appt) => {
    const apptId = appt.id;
    if (
      hoursUntil(appt) < 24 &&
      !window.confirm("This is less than 24 hours away, so the fee will not be refunded. Cancel anyway?")
    ) {
      return;
    }
    try {
      await api.patch(`/api/appointments/${apptId}/cancel`);
      showToast("Appointment cancelled.", "success");
      loadDashboardData();
    } catch (err) {
      showToast(extractErrorMessage(err, "Cancellation failed."), "error");
    }
  };

  const openReschedule = async (appt) => {
    setRescheduleAppt(appt);
    setRescheduleDate(appt.appointment_date);
    setRescheduleSlot("");
    try {
      const res = await api.get(`/api/doctors/${appt.doctor_id}/slots`, {
        params: { date: appt.appointment_date },
      });
      setAvailableSlots(res.data || []);
    } catch {
      setAvailableSlots([]);
    }
  };

  const handleRescheduleDateChange = async (nextDate) => {
    setRescheduleDate(nextDate);
    setRescheduleSlot("");
    if (!rescheduleAppt) return;
    try {
      const res = await api.get(`/api/doctors/${rescheduleAppt.doctor_id}/slots`, {
        params: { date: nextDate },
      });
      setAvailableSlots(res.data || []);
    } catch {
      setAvailableSlots([]);
    }
  };

  const submitReschedule = async () => {
    if (!rescheduleAppt || !rescheduleDate || !rescheduleSlot) return;
    setRescheduling(true);
    try {
      await api.patch(`/api/appointments/${rescheduleAppt.id}/reschedule`, {
        appointment_date: rescheduleDate,
        slot_time: rescheduleSlot,
      });
      showToast("Appointment rescheduled.", "success");
      setRescheduleAppt(null);
      loadDashboardData();
    } catch (err) {
      showToast(extractErrorMessage(err, "Reschedule failed."), "error");
    } finally {
      setRescheduling(false);
    }
  };

  const handleOpenChatSession = async (sessionId) => {
    try {
      await loadSession(sessionId);
      navigate("/chat");
    } catch (err) {
      showToast(extractErrorMessage(err, "Could not load conversation."), "error");
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="font-heading text-2xl font-bold text-slate-800">
            Patient Dashboard
          </h1>
          <p className="text-sm text-slate-500">
            Manage appointments, profile details, payments, and AI triage history.
          </p>
        </div>
        <Link
          to="/doctors"
          className="inline-flex items-center justify-center px-4 py-2 rounded-lg bg-brand-600 text-white text-sm font-medium hover:bg-brand-700 transition-colors"
        >
          + Book New Appointment
        </Link>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="relative overflow-hidden rounded-2xl p-5 flex items-center justify-between text-white bg-gradient-to-br from-brand-600 to-brand-500 shadow-glow">
          <div>
            <p className="text-xs font-semibold text-white/80 uppercase tracking-wider">Total Appointments</p>
            <p className="font-heading text-3xl font-extrabold mt-1">{stats.total}</p>
          </div>
          <div className="w-11 h-11 rounded-xl bg-white/20 backdrop-blur text-white flex items-center justify-center">
            <Calendar className="w-5 h-5" />
          </div>
        </div>

        <div className="relative overflow-hidden rounded-2xl p-5 flex items-center justify-between card">
          <div>
            <p className="text-xs font-medium text-slate-500 uppercase">Upcoming</p>
            <p className="font-heading text-2xl font-bold text-brand-600 mt-1">{stats.upcoming}</p>
          </div>
          <div className="w-10 h-10 rounded-lg bg-brand-50 text-brand-600 flex items-center justify-center">
            <CalendarClock className="w-5 h-5" />
          </div>
        </div>

        <div className="relative overflow-hidden rounded-2xl p-5 flex items-center justify-between card">
          <div>
            <p className="text-xs font-medium text-slate-500 uppercase">Total Spent</p>
            <p className="font-heading text-2xl font-bold text-slate-800 mt-1">
              &#8377;{stats.totalSpent}
            </p>
          </div>
          <div className="w-10 h-10 rounded-lg bg-brand-50 text-brand-600 flex items-center justify-center">
            <IndianRupee className="w-5 h-5" />
          </div>
        </div>
      </div>

      {/* Tabs Navigation */}
      <div className="bg-white border border-slate-200/80 rounded-2xl shadow-soft overflow-hidden">
        <div className="border-b border-slate-200 flex overflow-x-auto">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 px-5 py-3.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors ${
                  active
                    ? "border-brand-600 text-brand-600 bg-brand-50/70"
                    : "border-transparent text-slate-600 hover:text-slate-800"
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        <div className="p-5 sm:p-6">
          {/* Tab 1: My Appointments */}
          {activeTab === "appointments" && (
            <div>
              {loading ? (
                <div className="space-y-3">
                  <div className="h-12 bg-gray-100 rounded animate-pulse" />
                  <div className="h-12 bg-gray-100 rounded animate-pulse" />
                </div>
              ) : appointments.length === 0 ? (
                <div className="text-center py-10">
                  <p className="text-sm text-slate-500">You have no appointments yet.</p>
                  <Link
                    to="/doctors"
                    className="inline-block mt-3 text-sm font-semibold text-brand-600 hover:underline"
                  >
                    Browse Verified Doctors
                  </Link>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                        <th className="py-3 pr-4">Doctor</th>
                        <th className="py-3 pr-4">Date</th>
                        <th className="py-3 pr-4">Time</th>
                        <th className="py-3 pr-4">Status</th>
                        <th className="py-3 pr-4">Fee</th>
                        <th className="py-3 pr-4">Payment</th>
                        <th className="py-3 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100 text-sm">
                      {appointments.map((appt) => {
                        const cancellable = canCancelAppointment(appt);
                        return (
                          <tr key={appt.id}>
                            <td className="py-3.5 pr-4">
                              <p className="font-medium text-slate-800">{appt.doctor?.name}</p>
                              <p className="text-xs text-brand-600">{appt.doctor?.specialty}</p>
                            </td>
                            <td className="py-3.5 pr-4 whitespace-nowrap">
                              {appt.appointment_date}
                            </td>
                            <td className="py-3.5 pr-4 whitespace-nowrap">{appt.slot_time}</td>
                            <td className="py-3.5 pr-4">
                              <span
                                className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-medium border capitalize ${
                                  STATUS_BADGE[appt.status] || STATUS_BADGE.pending
                                }`}
                              >
                                {appt.status}
                              </span>
                            </td>
                            <td className="py-3.5 pr-4 font-medium">&#8377;{appt.fee}</td>
                            <td className="py-3.5 pr-4 capitalize text-xs font-medium">
                              {appt.payment_status}
                            </td>
                            <td className="py-3.5 text-right whitespace-nowrap space-x-2">
                              <button
                                type="button"
                                onClick={() => setViewingAppt(appt)}
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 text-xs text-slate-700 hover:border-brand-600"
                              >
                                <Eye className="w-3.5 h-3.5" />
                                View
                              </button>
                              {appt.status === "pending" && appt.payment_status !== "success" && (
                                <Link
                                  to={`/payment/${appt.id}`}
                                  className="inline-block px-2.5 py-1 rounded bg-brand-600 text-white text-xs font-medium hover:bg-brand-700"
                                >
                                  Pay
                                </Link>
                              )}
                              {appt.video_room_url && appt.status === "confirmed" && (
                                <a
                                  href={appt.video_room_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-ink-900 text-white text-xs font-medium hover:bg-ink-800"
                                >
                                  <Video className="w-3.5 h-3.5" />
                                  Video
                                </a>
                              )}
                              {appt.status !== "cancelled" && appt.status !== "completed" && (
                                <button
                                  type="button"
                                  onClick={() => openReschedule(appt)}
                                  className="px-2.5 py-1 rounded border border-slate-200 text-xs text-slate-700 hover:border-brand-600"
                                >
                                  Reschedule
                                </button>
                              )}
                              <button
                                type="button"
                                disabled={!cancellable}
                                onClick={() => handleCancel(appt)}
                                title={
                                  cancellable
                                    ? "Cancel appointment"
                                    : "This appointment time has passed"
                                }
                                className="px-2.5 py-1 rounded border border-red-200 text-xs text-[#DC2626] hover:bg-red-50 disabled:opacity-40 disabled:cursor-not-allowed"
                              >
                                Cancel
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* Tab 2: My Profile */}
          {activeTab === "profile" && (
            <form onSubmit={handleSaveProfile} className="max-w-xl space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Full Name</label>
                  <input
                    type="text"
                    required
                    value={profileForm.full_name}
                    onChange={(e) =>
                      setProfileForm((f) => ({ ...f, full_name: e.target.value }))
                    }
                    className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm focus:outline-none focus:border-brand-600"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Phone</label>
                  <input
                    type="tel"
                    required
                    value={profileForm.phone}
                    onChange={(e) => setProfileForm((f) => ({ ...f, phone: e.target.value }))}
                    className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm focus:outline-none focus:border-brand-600"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Age</label>
                  <input
                    type="number"
                    min="0"
                    max="120"
                    value={profileForm.age}
                    onChange={(e) => setProfileForm((f) => ({ ...f, age: e.target.value }))}
                    className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm focus:outline-none focus:border-brand-600"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Gender</label>
                  <select
                    value={profileForm.gender}
                    onChange={(e) => setProfileForm((f) => ({ ...f, gender: e.target.value }))}
                    className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm bg-white focus:outline-none focus:border-brand-600"
                  >
                    <option value="">Select</option>
                    <option value="Male">Male</option>
                    <option value="Female">Female</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Address</label>
                <textarea
                  rows={3}
                  value={profileForm.address}
                  onChange={(e) => setProfileForm((f) => ({ ...f, address: e.target.value }))}
                  placeholder="Street, City, State"
                  className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm focus:outline-none focus:border-brand-600"
                />
              </div>

              <label className="flex items-start gap-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  checked={profileForm.sms_reminders}
                  onChange={(e) => setProfileForm((f) => ({ ...f, sms_reminders: e.target.checked }))}
                  className="mt-0.5"
                />
                <span>
                  SMS reminders 24 hours and 2 hours before my appointments
                  <span className="block text-xs text-slate-500">Email reminders are always sent.</span>
                </span>
              </label>

              <button
                type="submit"
                disabled={savingProfile}
                className="px-5 py-2.5 rounded-lg bg-brand-600 text-white text-sm font-medium hover:bg-brand-700 disabled:opacity-60"
              >
                {savingProfile ? "Saving..." : "Save Profile"}
              </button>
            </form>
          )}

          {/* Tab 3: Payment History */}
          {activeTab === "payments" && (
            <div>
              {payments.length === 0 ? (
                <p className="text-sm text-slate-500 text-center py-8">No payment records yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                        <th className="py-3 pr-4">Transaction ID</th>
                        <th className="py-3 pr-4">Doctor</th>
                        <th className="py-3 pr-4">Appointment Date</th>
                        <th className="py-3 pr-4">Amount</th>
                        <th className="py-3 pr-4">Status</th>
                        <th className="py-3">Method</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100 text-sm">
                      {payments.map((pay) => (
                        <tr key={pay.id}>
                          <td className="py-3 pr-4 font-mono text-xs text-slate-700">
                            {pay.transaction_id}
                          </td>
                          <td className="py-3 pr-4">
                            <p className="font-medium text-slate-800">{pay.doctor_name || "—"}</p>
                            <p className="text-xs text-slate-500">{pay.specialty}</p>
                          </td>
                          <td className="py-3 pr-4">{pay.appointment_date || "—"}</td>
                          <td className="py-3 pr-4 font-semibold">&#8377;{pay.amount}</td>
                          <td className="py-3 pr-4">
                            <span
                              className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-medium capitalize border ${
                                pay.status === "success"
                                  ? "bg-brand-50 text-brand-600 border-slate-200"
                                  : "bg-amber-50 text-amber-700 border-amber-200"
                              }`}
                            >
                              {pay.status}
                            </span>
                          </td>
                          <td className="py-3 capitalize text-slate-600">{pay.payment_method}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {activeTab === "reports" && <RecordsPanel />}

          {/* Tab 4: Chat History */}
          {activeTab === "chats" && (
            <div className="space-y-3">
              {chatSessions.length === 0 ? (
                <p className="text-sm text-slate-500 text-center py-8">
                  No saved AI triage conversations yet.
                </p>
              ) : (
                chatSessions.map((sess) => (
                  <div
                    key={sess.id}
                    className="p-4 rounded-lg border border-slate-200 bg-gray-50 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div>
                      <div className="flex items-center gap-2 mb-1">
                        <span className="px-2 py-0.5 rounded bg-brand-50 border border-slate-200 text-brand-600 text-xs font-medium">
                          {sess.language}
                        </span>
                        <span className="text-xs text-slate-500">
                          {new Date(sess.created_at).toLocaleString()} &bull; {sess.message_count}{" "}
                          messages
                        </span>
                      </div>
                      <p className="text-sm text-slate-700 line-clamp-1">{sess.last_message}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleOpenChatSession(sess.id)}
                      className="shrink-0 px-3.5 py-1.5 rounded-lg bg-brand-600 text-white text-xs font-medium hover:bg-brand-700"
                    >
                      Open Conversation
                    </button>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      </div>

      {/* View Appointment Modal */}
      {viewingAppt && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white border border-slate-200 rounded-lg shadow-lg max-w-md w-full p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-heading font-semibold text-lg text-slate-800">
                Appointment Details
              </h3>
              <button
                type="button"
                onClick={() => setViewingAppt(null)}
                className="text-slate-400 hover:text-slate-700"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="space-y-2 text-sm">
              <p>
                <strong>Doctor:</strong> {viewingAppt.doctor?.name} ({viewingAppt.doctor?.specialty})
              </p>
              <p>
                <strong>Hospital:</strong> {viewingAppt.doctor?.hospital}
              </p>
              <p>
                <strong>Date &amp; Time:</strong> {viewingAppt.appointment_date} at{" "}
                {viewingAppt.slot_time}
              </p>
              <p>
                <strong>Status:</strong> <span className="capitalize">{viewingAppt.status}</span>
              </p>
              <p>
                <strong>Reason:</strong> {viewingAppt.reason}
              </p>
              {viewingAppt.notes && (
                <p>
                  <strong>Notes:</strong> {viewingAppt.notes}
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Reschedule Modal */}
      {rescheduleAppt && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white border border-slate-200 rounded-lg shadow-lg max-w-md w-full p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-heading font-semibold text-lg text-slate-800">
                Reschedule Appointment
              </h3>
              <button
                type="button"
                onClick={() => setRescheduleAppt(null)}
                className="text-slate-400 hover:text-slate-700"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">New Date</label>
              <input
                type="date"
                value={rescheduleDate}
                min={new Date().toISOString().split("T")[0]}
                onChange={(e) => handleRescheduleDateChange(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-200 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Available Slots
              </label>
              <div className="grid grid-cols-3 gap-2">
                {availableSlots.map((slot) => (
                  <button
                    key={slot.id}
                    type="button"
                    disabled={slot.is_booked}
                    onClick={() => setRescheduleSlot(slot.start_time)}
                    className={`py-1.5 rounded border text-xs font-medium ${
                      slot.is_booked
                        ? "bg-gray-100 text-slate-400 cursor-not-allowed"
                        : rescheduleSlot === slot.start_time
                        ? "bg-brand-600 text-white border-brand-600"
                        : "border-slate-200 text-slate-700 hover:border-brand-600"
                    }`}
                  >
                    {slot.start_time}
                  </button>
                ))}
                {availableSlots.length === 0 && (
                  <p className="col-span-3 text-xs text-slate-500">No slots on selected date.</p>
                )}
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setRescheduleAppt(null)}
                className="px-4 py-2 rounded-lg border border-slate-200 text-sm text-slate-700"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={!rescheduleSlot || rescheduling}
                onClick={submitReschedule}
                className="px-4 py-2 rounded-lg bg-brand-600 text-white text-sm font-medium disabled:opacity-50"
              >
                {rescheduling ? "Updating..." : "Confirm Reschedule"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

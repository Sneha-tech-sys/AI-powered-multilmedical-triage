import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  CalendarCheck,
  IndianRupee,
  MessageSquare,
  Shield,
  Users,
} from "lucide-react";
import api from "../services/api";

const CHART_COLORS = ["#0B6E7C", "#E8A33D", "#24374D", "#3BA3B2", "#7C6FD6", "#E26D5A"];

export default function Admin() {
  const [tab, setTab] = useState("overview");
  const [stats, setStats] = useState(null);
  const [usersData, setUsersData] = useState({ items: [], page: 1, total_pages: 1, total: 0 });
  const [bookingsData, setBookingsData] = useState({ items: [], total: 0 });
  const [bookingStatus, setBookingStatus] = useState("all");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function loadStats() {
      try {
        const res = await api.get("/api/admin/stats");
        if (active) setStats(res.data);
      } finally {
        if (active) setLoading(false);
      }
    }
    loadStats();
    return () => {
      active = false;
    };
  }, []);

  const loadUsers = async (page = 1) => {
    const res = await api.get(`/api/admin/users?page=${page}&limit=20`);
    setUsersData(res.data);
  };

  const loadBookings = async (statusVal = bookingStatus) => {
    const q = statusVal && statusVal !== "all" ? `?status=${statusVal}` : "";
    const res = await api.get(`/api/admin/bookings${q}`);
    setBookingsData(res.data);
  };

  useEffect(() => {
    if (tab === "users") loadUsers(1);
    if (tab === "bookings") loadBookings(bookingStatus);
  }, [tab, bookingStatus]);

  const specialtySeries = Object.entries(stats?.bookings_by_specialty || {}).map(
    ([name, value]) => ({ name, value })
  );
  const languageSeries = Object.entries(stats?.chats_by_language || {}).map(
    ([language, count]) => ({ language, count })
  );

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-600 bg-brand-50 border border-slate-200 px-3 py-1 rounded-full mb-2">
            <Shield className="w-3.5 h-3.5" />
            <span>Hospital Admin Portal</span>
          </div>
          <h1 className="font-heading text-2xl sm:text-3xl font-semibold text-slate-900">
            Analytics &amp; Operations
          </h1>
        </div>

        <div className="inline-flex rounded-full border border-slate-200 bg-brand-50 p-1">
          {["overview", "users", "bookings"].map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={`px-4 py-1.5 rounded-full text-xs font-semibold capitalize transition-colors ${
                tab === t ? "bg-brand-600 text-white" : "text-slate-600 hover:text-brand-600"
              }`}
            >
              {t}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="bg-white border border-slate-200 rounded-2xl p-10 text-center text-sm text-slate-500">
          Loading admin analytics...
        </div>
      ) : (
        <>
          {tab === "overview" && stats && (
            <div className="space-y-6">
              {/* 4 KPI Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
                {[
                  { label: "Total Users", value: stats.total_users, icon: Users },
                  { label: "Total Bookings", value: stats.total_bookings, icon: CalendarCheck },
                  {
                    label: "Total Revenue",
                    value: `₹${(stats.total_revenue || 0).toLocaleString()}`,
                    icon: IndianRupee,
                  },
                  { label: "Total AI Chats", value: stats.total_ai_chats, icon: MessageSquare },
                ].map((kpi) => {
                  const Icon = kpi.icon;
                  return (
                    <div
                      key={kpi.label}
                      className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex items-center justify-between"
                    >
                      <div>
                        <p className="text-xs font-medium text-slate-500">{kpi.label}</p>
                        <p className="font-heading text-2xl font-bold text-slate-900 mt-1">
                          {kpi.value}
                        </p>
                      </div>
                      <div className="w-11 h-11 rounded-2xl bg-brand-50 border border-slate-200 flex items-center justify-center text-brand-600">
                        <Icon className="w-5 h-5" />
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Charts Grid */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-12 bg-white border border-slate-200 rounded-2xl p-5 shadow-sm">
                  <h2 className="font-heading font-semibold text-base text-slate-900 mb-4">
                    Bookings — Last 30 Days
                  </h2>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={stats.bookings_last_30_days || []}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#D6EEF1" />
                        <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Line
                          type="monotone"
                          dataKey="bookings"
                          stroke="#0B6E7C"
                          strokeWidth={2.5}
                          dot={{ r: 3 }}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="lg:col-span-6 bg-white border border-slate-200 rounded-2xl p-5 shadow-sm">
                  <h2 className="font-heading font-semibold text-base text-slate-900 mb-4">
                    Bookings by Specialty
                  </h2>
                  <div className="h-64">
                    {specialtySeries.length > 0 ? (
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie
                            data={specialtySeries}
                            dataKey="value"
                            nameKey="name"
                            cx="50%"
                            cy="50%"
                            outerRadius={85}
                            label
                          >
                            {specialtySeries.map((_entry, index) => (
                              <Cell
                                key={index}
                                fill={CHART_COLORS[index % CHART_COLORS.length]}
                              />
                            ))}
                          </Pie>
                          <Tooltip />
                          <Legend />
                        </PieChart>
                      </ResponsiveContainer>
                    ) : (
                      <p className="text-sm text-slate-400 text-center pt-20">
                        No booking specialty data yet.
                      </p>
                    )}
                  </div>
                </div>

                <div className="lg:col-span-6 bg-white border border-slate-200 rounded-2xl p-5 shadow-sm">
                  <h2 className="font-heading font-semibold text-base text-slate-900 mb-4">
                    AI Chats by Language
                  </h2>
                  <div className="h-64">
                    {languageSeries.length > 0 ? (
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={languageSeries}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#D6EEF1" />
                          <XAxis dataKey="language" tick={{ fontSize: 11 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="count" fill="#0B6E7C" radius={[8, 8, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <p className="text-sm text-slate-400 text-center pt-20">
                        No AI chat sessions recorded yet.
                      </p>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}

          {tab === "users" && (
            <div className="bg-white border border-slate-200 rounded-2xl shadow-sm overflow-hidden">
              <div className="overflow-x-auto">
                <table className="min-w-full text-sm text-left">
                  <thead className="bg-brand-50 text-xs uppercase text-slate-600 border-b border-slate-200">
                    <tr>
                      <th className="px-4 py-3">ID</th>
                      <th className="px-4 py-3">Name</th>
                      <th className="px-4 py-3">Email</th>
                      <th className="px-4 py-3">Phone</th>
                      <th className="px-4 py-3">Role</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-brand-50">
                    {usersData.items.map((u) => (
                      <tr key={u.id} className="hover:bg-ink-50">
                        <td className="px-4 py-3 text-slate-500">#{u.id}</td>
                        <td className="px-4 py-3 font-medium text-slate-900">{u.full_name}</td>
                        <td className="px-4 py-3 text-slate-600">{u.email}</td>
                        <td className="px-4 py-3 text-slate-600">{u.phone}</td>
                        <td className="px-4 py-3">
                          <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-brand-50 text-brand-600 border border-slate-200 capitalize">
                            {u.role}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {usersData.total_pages > 1 && (
                <div className="p-4 border-t border-slate-200 flex items-center justify-between text-xs text-slate-600">
                  <span>
                    Page {usersData.page} of {usersData.total_pages} ({usersData.total} users)
                  </span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={usersData.page <= 1}
                      onClick={() => loadUsers(usersData.page - 1)}
                      className="px-3 py-1.5 rounded-full border border-slate-200 disabled:opacity-50"
                    >
                      Previous
                    </button>
                    <button
                      type="button"
                      disabled={usersData.page >= usersData.total_pages}
                      onClick={() => loadUsers(usersData.page + 1)}
                      className="px-3 py-1.5 rounded-full border border-slate-200 disabled:opacity-50"
                    >
                      Next
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}

          {tab === "bookings" && (
            <div className="space-y-4">
              <div className="flex items-center gap-2">
                <span className="text-xs font-medium text-slate-500">Filter status:</span>
                {["all", "pending", "confirmed", "completed", "cancelled"].map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => setBookingStatus(st)}
                    className={`px-3 py-1 rounded-full text-xs font-medium capitalize border transition-colors ${
                      bookingStatus === st
                        ? "bg-brand-600 text-white border-brand-600"
                        : "bg-white text-slate-600 border-slate-200 hover:border-brand-600"
                    }`}
                  >
                    {st}
                  </button>
                ))}
              </div>

              <div className="bg-white border border-slate-200 rounded-2xl shadow-sm overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm text-left">
                    <thead className="bg-brand-50 text-xs uppercase text-slate-600 border-b border-slate-200">
                      <tr>
                        <th className="px-4 py-3">ID</th>
                        <th className="px-4 py-3">Patient</th>
                        <th className="px-4 py-3">Doctor</th>
                        <th className="px-4 py-3">Date &amp; Time</th>
                        <th className="px-4 py-3">Fee</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-brand-50">
                      {bookingsData.items.map((b) => (
                        <tr key={b.id} className="hover:bg-ink-50">
                          <td className="px-4 py-3 text-slate-500">#{b.id}</td>
                          <td className="px-4 py-3">
                            <div className="font-medium text-slate-900">{b.patient_name}</div>
                            <div className="text-xs text-slate-500">{b.patient_email}</div>
                          </td>
                          <td className="px-4 py-3">
                            <div className="font-medium text-slate-900">{b.doctor_name}</div>
                            <div className="text-xs text-brand-600">{b.specialty}</div>
                          </td>
                          <td className="px-4 py-3 text-slate-600">
                            {b.appointment_date} &bull; {b.slot_time}
                          </td>
                          <td className="px-4 py-3 font-semibold text-slate-800">&#8377;{b.fee}</td>
                          <td className="px-4 py-3">
                            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-brand-50 text-brand-600 border border-slate-200 capitalize">
                              {b.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

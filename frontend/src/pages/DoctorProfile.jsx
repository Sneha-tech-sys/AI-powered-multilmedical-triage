import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Award,
  Building2,
  Calendar,
  Clock,
  Languages,
  Star,
} from "lucide-react";
import api from "../services/api";

export default function DoctorProfile() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [doctor, setDoctor] = useState(null);
  const [slots, setSlots] = useState([]);
  const [selectedDate, setSelectedDate] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function loadData() {
      setLoading(true);
      try {
        const [docRes, slotsRes] = await Promise.all([
          api.get(`/api/doctors/${id}`),
          api.get(`/api/doctors/${id}/slots`),
        ]);
        if (!active) return;
        setDoctor(docRes.data);
        const slotList = slotsRes.data || [];
        setSlots(slotList);
        if (slotList.length > 0) {
          setSelectedDate(slotList[0].date);
        }
      } catch {
        if (active) setDoctor(null);
      } finally {
        if (active) setLoading(false);
      }
    }
    loadData();
    return () => {
      active = false;
    };
  }, [id]);

  const slotsByDate = useMemo(() => {
    const grouped = {};
    slots.forEach((slot) => {
      if (!grouped[slot.date]) grouped[slot.date] = [];
      grouped[slot.date].push(slot);
    });
    return grouped;
  }, [slots]);

  const dateKeys = Object.keys(slotsByDate).slice(0, 7);
  const activeDaySlots = selectedDate ? slotsByDate[selectedDate] || [] : [];

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
        <div className="bg-white border border-slate-200 rounded-lg p-8 animate-pulse space-y-4">
          <div className="h-6 bg-gray-200 rounded w-1/3" />
          <div className="h-4 bg-gray-100 rounded w-1/2" />
          <div className="h-32 bg-gray-100 rounded" />
        </div>
      </div>
    );
  }

  if (!doctor) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-16 text-center">
        <div className="bg-white border border-slate-200 rounded-lg p-8 shadow-sm">
          <h1 className="font-heading text-xl font-bold text-slate-800">Doctor Not Found</h1>
          <p className="text-sm text-slate-500 mt-2">
            The requested specialist profile could not be loaded.
          </p>
          <Link
            to="/doctors"
            className="inline-flex items-center gap-2 mt-5 px-4 py-2 rounded-lg bg-brand-600 text-white text-sm font-medium"
          >
            <ArrowLeft className="w-4 h-4" />
            Back to Doctors
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <Link
        to="/doctors"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-brand-600 mb-5"
      >
        <ArrowLeft className="w-4 h-4" />
        Back to Specialists
      </Link>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Main Profile Column */}
        <div className="lg:col-span-8 space-y-6">
          <div className="bg-white border border-slate-200 rounded-lg shadow-sm p-6 sm:p-8">
            <div className="flex flex-col sm:flex-row sm:items-start gap-6">
              <img
                src={doctor.photo_url}
                alt={doctor.name}
                className="w-24 h-24 sm:w-28 sm:h-28 rounded-lg object-cover object-top bg-white border border-slate-200 shrink-0"
              />
              <div className="flex-1">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h1 className="font-heading text-2xl font-bold text-slate-800">
                      {doctor.name}
                    </h1>
                    <p className="text-base font-semibold text-brand-600 mt-0.5">
                      {doctor.specialty}
                    </p>
                  </div>
                  <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-brand-50 border border-slate-200 text-brand-600 text-sm font-semibold">
                    <Star className="w-4 h-4 fill-amber-500 text-amber-500" />
                    {doctor.rating?.toFixed(1)}
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm text-slate-600">
                  <div className="flex items-center gap-2">
                    <Award className="w-4 h-4 text-brand-600 shrink-0" />
                    <span>{doctor.qualification}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Clock className="w-4 h-4 text-brand-600 shrink-0" />
                    <span>{doctor.experience_years} years experience</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Building2 className="w-4 h-4 text-brand-600 shrink-0" />
                    <span>{doctor.hospital}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Languages className="w-4 h-4 text-brand-600 shrink-0" />
                    <span>{(doctor.languages || []).join(", ")}</span>
                  </div>
                </div>

                <div className="mt-6 pt-5 border-t border-gray-100 flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <span className="text-xs text-slate-500 block">Consultation Fee</span>
                    <span className="font-heading text-2xl font-bold text-slate-800">
                      &#8377;{doctor.fee}
                    </span>
                  </div>
                  <Link
                    to={`/booking/${doctor.id}`}
                    className="px-6 py-2.5 rounded-lg bg-brand-600 text-white font-medium text-sm hover:bg-brand-700 hover:scale-105 transition-all duration-200 shadow-sm"
                  >
                    Book Appointment
                  </Link>
                </div>
              </div>
            </div>

            <div className="mt-6 pt-6 border-t border-gray-100">
              <h2 className="font-heading font-semibold text-base text-slate-800 mb-2">
                Clinical Biography
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed">{doctor.bio}</p>
            </div>
          </div>

          {/* Patient Reviews */}
          <div className="bg-white border border-slate-200 rounded-lg shadow-sm p-6">
            <h2 className="font-heading font-semibold text-lg text-slate-800 mb-4">
              Verified Patient Reviews
            </h2>
            {doctor.reviews && doctor.reviews.length > 0 ? (
              <div className="space-y-4">
                {doctor.reviews.map((rev, idx) => (
                  <div
                    key={idx}
                    className="p-4 rounded-lg border border-gray-100 bg-gray-50 space-y-1.5"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-medium text-sm text-slate-800">
                        {rev.patient_name}
                      </span>
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-600">
                        <Star className="w-3.5 h-3.5 fill-amber-500 text-amber-500" />
                        {rev.rating}
                      </span>
                    </div>
                    <p className="text-sm text-slate-600">{rev.comment}</p>
                    <p className="text-xs text-slate-400">{rev.date}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-500">No patient reviews posted yet.</p>
            )}
          </div>
        </div>

        {/* Weekly Slots Calendar Sidebar */}
        <aside className="lg:col-span-4">
          <div className="bg-white border border-slate-200 rounded-lg shadow-sm p-5 sticky top-24">
            <div className="flex items-center gap-2 mb-1">
              <Calendar className="w-5 h-5 text-brand-600" />
              <h2 className="font-heading font-semibold text-base text-slate-800">
                Weekly Slot Calendar
              </h2>
            </div>
            <p className="text-xs text-slate-500 mb-4">
              Select a date and available time slot to begin booking.
            </p>

            {/* Date Pills */}
            <div className="flex flex-wrap gap-1.5 mb-4">
              {dateKeys.map((dateStr) => {
                const d = new Date(`${dateStr}T00:00:00`);
                const label = d.toLocaleDateString("en-IN", {
                  weekday: "short",
                  day: "numeric",
                  month: "short",
                });
                const isSelected = selectedDate === dateStr;
                return (
                  <button
                    key={dateStr}
                    type="button"
                    onClick={() => setSelectedDate(dateStr)}
                    className={`px-2.5 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                      isSelected
                        ? "bg-brand-600 text-white border-brand-600"
                        : "bg-gray-50 text-slate-700 border-slate-200 hover:border-brand-600"
                    }`}
                  >
                    {label}
                  </button>
                );
              })}
            </div>

            {/* Time Slots */}
            <div className="grid grid-cols-3 gap-2">
              {activeDaySlots.map((slot) => (
                <button
                  key={slot.id}
                  type="button"
                  disabled={slot.is_booked}
                  onClick={() =>
                    navigate(`/booking/${doctor.id}`, {
                      state: { selectedDate: slot.date, selectedSlot: slot.start_time },
                    })
                  }
                  className={`py-2 px-2 rounded-lg text-xs font-medium border transition-colors ${
                    slot.is_booked
                      ? "bg-gray-100 text-slate-400 border-slate-200 cursor-not-allowed line-through"
                      : "bg-white text-brand-600 border-slate-200 hover:bg-brand-600 hover:text-white"
                  }`}
                >
                  {slot.start_time}
                </button>
              ))}
              {activeDaySlots.length === 0 && (
                <p className="col-span-3 text-xs text-slate-500 py-3">
                  No slots available on this date.
                </p>
              )}
            </div>

            <div className="mt-5 pt-4 border-t border-gray-100">
              <Link
                to={`/booking/${doctor.id}`}
                className="block w-full text-center py-2.5 rounded-lg bg-brand-600 text-white text-sm font-medium hover:bg-brand-700 transition-colors"
              >
                Continue to Booking
              </Link>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}

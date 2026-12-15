import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ChevronLeft, ChevronRight, Filter, RotateCcw, Sparkles } from "lucide-react";
import api from "../services/api";
import { useDebounce } from "../hooks/useDebounce";
import DoctorCard from "../components/DoctorCard";
import SkeletonCard from "../components/SkeletonCard";

const LANGUAGES = ["All", "English", "Hindi", "Bengali", "Marathi", "Tamil", "Telugu", "Punjabi", "Malayalam", "Gujarati", "Urdu", "Kannada"];
const DAYS = ["All", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export default function Doctors() {
  const [searchParams] = useSearchParams();
  const [specialties, setSpecialties] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState(searchParams.get("q") || "");
  const debouncedSearch = useDebounce(search, 400);

  const [filters, setFilters] = useState({
    specialty: searchParams.get("specialty") || "All",
    language: "All",
    maxFee: "",
    minRating: "",
    availability: "All",
    page: 1,
  });

  useEffect(() => {
    api
      .get("/api/doctors/specialties")
      .then((res) => setSpecialties(["All", ...(res.data || [])]))
      .catch(() => setSpecialties(["All"]));
  }, []);

  useEffect(() => {
    let active = true;
    async function fetchDoctors() {
      setLoading(true);
      try {
        const cleanQuery = debouncedSearch.trim();
        if (cleanQuery) {
          const res = await api.post("/api/doctors/search", {
            query: cleanQuery,
            limit: 12,
          });
          let matched = res.data.items || [];
          if (filters.specialty !== "All") {
            matched = matched.filter((d) => d.specialty === filters.specialty);
          }
          if (filters.language !== "All") {
            matched = matched.filter((d) => (d.languages || []).includes(filters.language));
          }
          if (filters.maxFee) {
            matched = matched.filter((d) => d.fee <= Number(filters.maxFee));
          }
          if (filters.minRating) {
            matched = matched.filter((d) => d.rating >= Number(filters.minRating));
          }
          if (filters.availability !== "All") {
            matched = matched.filter((d) =>
              (d.available_days || []).includes(filters.availability)
            );
          }
          if (active) {
            setDoctors(matched);
            setTotal(matched.length);
            setTotalPages(1);
          }
        } else {
          const params = {
            page: filters.page,
            limit: 9,
          };
          if (filters.specialty !== "All") params.specialty = filters.specialty;
          if (filters.language !== "All") params.language = filters.language;
          if (filters.maxFee) params.max_fee = Number(filters.maxFee);
          if (filters.minRating) params.min_rating = Number(filters.minRating);
          if (filters.availability !== "All") params.availability = filters.availability;

          const res = await api.get("/api/doctors", { params });
          if (active) {
            setDoctors(res.data.items || []);
            setTotal(res.data.total || 0);
            setTotalPages(res.data.total_pages || 1);
          }
        }
      } catch {
        if (active) {
          setDoctors([]);
          setTotal(0);
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    fetchDoctors();
    return () => {
      active = false;
    };
  }, [filters, debouncedSearch]);

  const updateFilter = (key, value) => {
    setFilters((prev) => ({
      ...prev,
      [key]: value,
      page: key === "page" ? value : 1,
    }));
  };

  const resetFilters = () => {
    setSearch("");
    setFilters({
      specialty: "All",
      language: "All",
      maxFee: "",
      minRating: "",
      availability: "All",
      page: 1,
    });
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
      <div className="mb-8">
        <span className="eyebrow">Find a doctor</span>
        <h1 className="section-title mt-2">Our specialists</h1>
        <p className="text-ink-600 mt-2">
          Filter doctors by department, spoken language, fee range, rating, and weekly availability.
        </p>
      </div>

      {/* Search & Filters */}
      <div className="bg-white border border-slate-200 rounded-2xl shadow-sm p-4 sm:p-5 mb-6 space-y-4">
        <div className="flex flex-col md:flex-row gap-3 items-start">
          <div className="relative flex-1 w-full">
            <Sparkles className="w-4 h-4 text-brand-600 absolute left-3.5 top-3.5" />
            <textarea
              rows={2}
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setFilters((prev) => ({ ...prev, page: 1 }));
              }}
              placeholder="Describe your problem — e.g., 'chest pain when walking', 'मुझे सिरदर्द है', 'pet me dard ho raha hai'"
              aria-label="Describe your symptoms or search doctors"
              className="w-full pl-10 pr-4 py-2.5 rounded-2xl border border-slate-200 text-sm focus:outline-none focus:border-brand-600 resize-none"
            />
          </div>
          <button
            type="button"
            onClick={resetFilters}
            className="inline-flex items-center justify-center gap-1.5 px-5 py-2.5 rounded-full border border-slate-200 text-sm font-medium text-slate-600 hover:border-brand-600 hover:text-brand-600 transition-colors shrink-0"
          >
            <RotateCcw className="w-4 h-4" />
            Reset Filters
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 pt-1">
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Specialty</label>
            <select
              value={filters.specialty}
              onChange={(e) => updateFilter("specialty", e.target.value)}
              className="w-full px-3.5 py-2 rounded-full border border-slate-200 text-sm bg-white focus:outline-none focus:border-brand-600"
            >
              {specialties.map((s) => (
                <option key={s} value={s}>
                  {s === "All" ? "All Specialties" : s}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Language</label>
            <select
              value={filters.language}
              onChange={(e) => updateFilter("language", e.target.value)}
              className="w-full px-3.5 py-2 rounded-full border border-slate-200 text-sm bg-white focus:outline-none focus:border-brand-600"
            >
              {LANGUAGES.map((l) => (
                <option key={l} value={l}>
                  {l === "All" ? "Any Language" : l}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Max Fee (&#8377;)</label>
            <select
              value={filters.maxFee}
              onChange={(e) => updateFilter("maxFee", e.target.value)}
              className="w-full px-3.5 py-2 rounded-full border border-slate-200 text-sm bg-white focus:outline-none focus:border-brand-600"
            >
              <option value="">Any Fee</option>
              <option value="600">Up to &#8377;600</option>
              <option value="900">Up to &#8377;900</option>
              <option value="1200">Up to &#8377;1,200</option>
              <option value="1500">Up to &#8377;1,500</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Minimum Rating</label>
            <select
              value={filters.minRating}
              onChange={(e) => updateFilter("minRating", e.target.value)}
              className="w-full px-3.5 py-2 rounded-full border border-slate-200 text-sm bg-white focus:outline-none focus:border-brand-600"
            >
              <option value="">All Ratings</option>
              <option value="4.5">4.5 &amp; above</option>
              <option value="4.7">4.7 &amp; above</option>
              <option value="4.8">4.8 &amp; above</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Availability</label>
            <select
              value={filters.availability}
              onChange={(e) => updateFilter("availability", e.target.value)}
              className="w-full px-3.5 py-2 rounded-full border border-slate-200 text-sm bg-white focus:outline-none focus:border-brand-600"
            >
              {DAYS.map((d) => (
                <option key={d} value={d}>
                  {d === "All" ? "Any Day" : d}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Results Count */}
      <div className="flex items-center justify-between mb-4 text-sm text-slate-600">
        <span className="inline-flex items-center gap-1.5">
          <Filter className="w-4 h-4 text-brand-600" />
          Showing <strong className="text-slate-800">{doctors.length}</strong> of{" "}
          <strong className="text-slate-800">{total}</strong> specialists
        </span>
        <span>
          Page {filters.page} of {totalPages}
        </span>
      </div>

      {/* Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
        {loading ? (
          <SkeletonCard count={6} />
        ) : doctors.length > 0 ? (
          doctors.map((doc) => <DoctorCard key={doc.id} doctor={doc} />)
        ) : (
          <div className="col-span-full bg-white border border-gray-200 rounded-lg p-10 text-center">
            <p className="font-heading font-semibold text-slate-800">No specialists matched your filters</p>
            <p className="text-sm text-slate-500 mt-1">
              Try clearing one or more filters to view all available doctors.
            </p>
          </div>
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="mt-8 flex items-center justify-center gap-2">
          <button
            type="button"
            disabled={filters.page <= 1}
            onClick={() => updateFilter("page", filters.page - 1)}
            className="inline-flex items-center gap-1 px-4 py-2 rounded-full border border-slate-200 bg-white text-sm font-medium text-slate-700 hover:border-brand-600 disabled:opacity-50"
          >
            <ChevronLeft className="w-4 h-4" />
            Previous
          </button>

          {Array.from({ length: totalPages }).map((_, idx) => {
            const pageNum = idx + 1;
            return (
              <button
                key={pageNum}
                type="button"
                onClick={() => updateFilter("page", pageNum)}
                className={`w-9 h-9 rounded-full text-sm font-medium border transition-colors ${
                  filters.page === pageNum
                    ? "bg-brand-600 text-white border-brand-600"
                    : "bg-white text-slate-700 border-slate-200 hover:border-brand-600"
                }`}
              >
                {pageNum}
              </button>
            );
          })}

          <button
            type="button"
            disabled={filters.page >= totalPages}
            onClick={() => updateFilter("page", filters.page + 1)}
            className="inline-flex items-center gap-1 px-4 py-2 rounded-full border border-slate-200 bg-white text-sm font-medium text-slate-700 hover:border-brand-600 disabled:opacity-50"
          >
            Next
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      )}
    </div>
  );
}

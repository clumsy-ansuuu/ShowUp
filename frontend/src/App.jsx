import React, { useEffect, useMemo, useState } from "react";
import "./App.css";

const API_BASE = "http://127.0.0.1:8000";
const GOOGLE_CLIENT_ID = "951144371221-29d61vp8fqursc9ti88m0oktk0sp6vsv.apps.googleusercontent.com";
const GITHUB_REPO_URL = "https://github.com";

const INITIAL_EVENTS = [
  {
    id: 1,
    title: "TEST EVENT",
    venue: "KIRTIPUR BANQUET",
    city: "Kirtipur, Kathmandu",
    dateLabel: "30",
    monthDay: "Dec · Wed",
    timeLabel: "2:30 PM",
    costType: "free",
    topic: "TECH",
    roles: ["Volunteers needed", "Speakers wanted", "Food provided", "ECG"],
    certificate: true,
    food: true,
    snacksText: "Snacks provided",
  },
];

const FAQ_ITEMS = [
  {
    q: "Who built Showup?",
    a: "Showup was created by student developer Anshuman Paudel so students and builders can discover hands-on event roles in one place.",
  },
  {
    q: "What do E-certificate and Food provided mean?",
    a: "E-certificate means participants, volunteers, speakers, or hosts can receive a digital certificate, and Food provided means meals or snacks are offered at the event.",
  },
  {
    q: "How do City and Within distance filters work?",
    a: "City filters events matching a city or location name, and Within distance helps narrow down events near your selected location.",
  },
  {
    q: "Where is data stored?",
    a: "Event and account records are persisted in the SQLite database through the FastAPI backend.",
  },
];

const QR_PATTERN = [
  1,1,1,0,1,1,1,
  1,0,1,1,1,0,1,
  1,1,1,0,1,1,1,
  0,1,0,1,0,1,0,
  1,1,0,1,1,0,1,
  1,0,1,0,1,1,0,
  1,1,1,0,0,1,1,
];

function ShowupLogo({ size = 30, light = false }) {
  const fill = light ? "#ffffff" : "#111318";
  const width = Math.round(size * 2.4);
  return (
    <svg
      width={width}
      height={size}
      viewBox="0 0 240 100"
      fill="none"
      aria-label="Showup logo"
      style={{ display: "block", flexShrink: 0 }}
    >
      <path
        d="M16 62.5C18.5 64.5 22 65.5 25.5 65.5C28.5 65.5 30 64.3 30 62.5C30 60.6 28 59.8 23.5 58.9C17.2 57.6 13 55.2 13 49.5C13 43.6 18.2 40 25.5 40C30.5 40 34.6 41.3 37.2 43.2L34.3 48.2C32 46.6 28.8 45.7 25.4 45.7C22.4 45.7 20.6 46.9 20.6 48.8C20.6 50.8 22.8 51.6 27.6 52.6C34 54 37.8 56.5 37.8 62.2C37.8 68.3 32.5 71.5 25.3 71.5C19.6 71.5 14.8 69.9 12 67.4L16 62.5Z"
        fill={fill}
      />
      <polygon points="52.5,14 44.5,27 60.5,27" fill={fill} />
      <rect x="49.2" y="25" width="6.6" height="45.5" rx="2" fill={fill} />
      <path
        d="M55.8 44.5C58.2 41.5 61.8 40 65.8 40C72.6 40 76.5 44.4 76.5 51.8V70.5H69.2V52.8C69.2 48.5 67.1 46.1 63.3 46.1C59.4 46.1 55.8 48.8 55.8 53.5V70.5H49.2V44.5H55.8Z"
        fill={fill}
      />
      <path
        fillRule="evenodd"
        clipRule="evenodd"
        d="M98.5 40C107.6 40 114.5 46.8 114.5 55.8C114.5 64.8 107.6 71.5 98.5 71.5C89.4 71.5 82.5 64.8 82.5 55.8C82.5 46.8 89.4 40 98.5 40ZM98.5 44.5C97.2 51.4 95.8 53.4 88.2 55.8C95.8 58.2 97.2 60.2 98.5 67.1C99.8 60.2 101.2 58.2 108.8 55.8C101.2 53.4 99.8 51.4 98.5 44.5Z"
        fill={fill}
      />
      <path
        d="M117 41H124.2L129.4 61.2L135.2 41H141.6L147.4 61.2L152.6 41H159.8L151.3 70.5H144.3L138.4 50.8L132.5 70.5H125.5L117 41Z"
        fill={fill}
      />
      <path
        d="M164.5 41H171.8V58.7C171.8 63 173.9 65.4 177.7 65.4C181.6 65.4 183.8 62.8 183.8 58.5V41H191.1V70.5H184.2V66.4C182 69.5 178.7 71.5 174.6 71.5C168.3 71.5 164.5 67.1 164.5 59.8V41Z"
        fill={fill}
      />
      <path
        fillRule="evenodd"
        clipRule="evenodd"
        d="M196.5 41H203.4V44.8C205.7 41.8 209.1 40 213.4 40C221.6 40 227.5 46.6 227.5 55.8C227.5 65 221.6 71.5 213.4 71.5C209.2 71.5 205.8 69.8 203.5 66.8V74H196.5V41ZM212.1 44.5C210.8 51.4 209.4 53.4 201.8 55.8C209.4 58.2 210.8 60.2 212.1 67.1C213.4 60.2 214.8 58.2 222.4 55.8C214.8 53.4 213.4 51.4 212.1 44.5Z"
        fill={fill}
      />
      <rect x="196.7" y="68" width="6.6" height="10" rx="2" fill={fill} />
      <polygon points="200,87 192,75 208,75" fill={fill} />
    </svg>
  );
}

function DefaultAvatarIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="12" cy="8" r="4" stroke="#5f6672" strokeWidth="1.8" />
      <path
        d="M4.5 20C5.8 16.6 8.6 15 12 15C15.4 15 18.2 16.6 19.5 20"
        stroke="#5f6672"
        strokeWidth="1.8"
        strokeLinecap="round"
      />
    </svg>
  );
}

function GithubMarkIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M12 1.5C6.2 1.5 1.5 6.2 1.5 12c0 4.64 3.01 8.57 7.18 9.96.52.1.72-.23.72-.5v-1.77c-2.92.64-3.54-1.41-3.54-1.41-.48-1.21-1.17-1.53-1.17-1.53-.95-.65.07-.64.07-.64 1.05.07 1.61 1.08 1.61 1.08.94 1.6 2.46 1.14 3.06.87.09-.68.37-1.14.67-1.4-2.33-.27-4.78-1.17-4.78-5.19 0-1.15.41-2.08 1.08-2.82-.11-.26-.47-1.33.1-2.78 0 0 .88-.28 2.89 1.08A10.05 10.05 0 0 1 12 6.84c.89 0 1.79.12 2.63.35 2.01-1.36 2.89-1.08 2.89-1.08.57 1.45.21 2.52.1 2.78.67.74 1.08 1.67 1.08 2.82 0 4.03-2.46 4.92-4.8 5.18.38.33.71.97.71 1.96v2.9c0 .28.19.61.72.5A10.51 10.51 0 0 0 22.5 12c0-5.8-4.7-10.5-10.5-10.5Z" />
    </svg>
  );
}

function normalizeEvents(data) {
  if (!Array.isArray(data) || data.length === 0) return INITIAL_EVENTS;
  return data.map((item, idx) => ({
    id: item.id ?? idx + 1,
    title: item.title || item.name || "COMMUNITY EVENT",
    venue: item.venue || item.location || "KIRTIPUR BANQUET",
    city: item.city || "Kirtipur, Kathmandu",
    dateLabel: item.day_label || item.day || "30",
    monthDay: item.month_day || item.date || "Dec · Wed",
    timeLabel: item.time_label || item.time || "2:30 PM",
    costType: item.cost_type === "paid" || item.cost === "paid" ? "paid" : "free",
    topic: (item.topic || "TECH").toUpperCase(),
    roles: Array.isArray(item.roles) && item.roles.length
      ? item.roles
      : ["Volunteers needed", "Speakers wanted", "Food provided"],
    certificate: Boolean(item.certificate ?? true),
    food: Boolean(item.food ?? true),
    snacksText: item.snacks_text || item.snacks || "Snacks provided",
  }));
}

export default 
function App() {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem("showup_user");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [token, setToken] = useState(() => localStorage.getItem("showup_token") || "");
  const [view, setView] = useState("login");

  const [selectedRole, setSelectedRole] = useState("finder");
  const [authMode, setAuthMode] = useState("login");
  const [authName, setAuthName] = useState("");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [termsAccepted, setTermsAccepted] = useState(true);
  const [authError, setAuthError] = useState("");
  const [authLoading, setAuthLoading] = useState(false);

  const [githubConfirmOpen, setGithubConfirmOpen] = useState(false);
const [logoutConfirmOpen, setLogoutConfirmOpen] = useState(false);

  const [events, setEvents] = useState(INITIAL_EVENTS);
  const [savedIds, setSavedIds] = useState([]);
  const [roleFilter, setRoleFilter] = useState("");
  const [keyword, setKeyword] = useState("");
  const [whenFilter, setWhenFilter] = useState("any");
  const [costFilter, setCostFilter] = useState("any");
  const [certOnly, setCertOnly] = useState(false);
  const [foodOnly, setFoodOnly] = useState(false);
  const [savedOnly, setSavedOnly] = useState(false);
  const [topicFilter, setTopicFilter] = useState("");
  const [cityFilter, setCityFilter] = useState("");
  const [distanceFilter, setDistanceFilter] = useState("any");
  const [openFaq, setOpenFaq] = useState(0);

  const handleDonateClick = (e) => {
    e.preventDefault();
    const el = document.getElementById("chiya-section");
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    if (!isAuthenticated) {
      setView("login");
    }
    setTimeout(() => {
      document.getElementById("chiya-section")?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }, 80);
  };

  const isAuthenticated = Boolean(user && (user.id || user.email));
  React.useEffect(() => {
    if (isAuthenticated && view === "login") {
      setView("home");
    }
  }, [isAuthenticated, view]);

  const activeView = !isAuthenticated
    ? (view === "login" ? "login" : "login")
    : (view === "login" ? "home" : view);

  useEffect(() => {
    let active = true;
    fetch(`${API_BASE}/api/events`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (active && data) {
          setEvents(normalizeEvents(data));
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const scrollToSection = (elementId) => {
    setTimeout(() => {
      const el = document.getElementById(elementId);
      if (el) {
        el.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    }, 30);
  };

  const navigateProtected = (targetView) => {
    if (!user) {
      setView("login");
      setAuthError("Please sign in first to access internal Showup pages.");
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    setView(targetView);
  };

  const completeAuthSession = (payload) => {
    if (!payload || !payload.user) return;
    setUser(payload.user);
    setToken(payload.token || "");
    localStorage.setItem("showup_user", JSON.stringify(payload.user));
    if (payload.token) {
      localStorage.setItem("showup_token", payload.token);
    }
    setAuthError("");
    if (payload.user.role === "organizer" || payload.user.role === "host") {
      setView("organizer");
    } else if (payload.user.role === "admin") {
      setView("admin");
    } else {
      setView("home");
    }
  };

  useEffect(() => {
    if (activeView !== "login") return;

    const renderGoogleBtn = () => {
      const btnEl = document.getElementById("google-signin-btn");
      if (!btnEl || !window.google?.accounts?.id) return;
      btnEl.innerHTML = "";
      try {
        window.google.accounts.id.initialize({
          client_id: GOOGLE_CLIENT_ID,
          callback: async (response) => {
            if (!termsAccepted) {
              setAuthError("Please accept the Terms & Conditions before continuing.");
              return;
            }
            setAuthLoading(true);
            setAuthError("");
            try {
              const res = await fetch(`${API_BASE}/api/auth/google`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                  credential: response.credential,
                  role: selectedRole,
                  terms_accepted: true,
                }),
              });
              const data = await res.json();
              if (!res.ok) {
                setAuthError(data.detail || "Google authentication failed.");
              } else {
                completeAuthSession(data);
              }
            } catch {
              setAuthError("Cannot reach backend on port 8000. Make sure Stage 1 backend is running.");
            } finally {
              setAuthLoading(false);
            }
          },
        });
        window.google.accounts.id.renderButton(btnEl, {
          theme: "outline",
          size: "large",
          width: 360,
          text: "continue_with",
        });
      } catch {
        setAuthError("Unable to initialize Google Sign-In button.");
      }
    };

    if (window.google?.accounts?.id) {
      renderGoogleBtn();
      return;
    }

    const existing = document.getElementById("google-gsi-script");
    if (!existing) {
      const script = document.createElement("script");
      script.id = "google-gsi-script";
      script.src = "https://accounts.google.com/gsi/client";
      script.async = true;
      script.defer = true;
      script.onload = renderGoogleBtn;
      document.body.appendChild(script);
    } else {
      existing.addEventListener("load", renderGoogleBtn);
      return () => existing.removeEventListener("load", renderGoogleBtn);
    }
  }, [activeView, selectedRole, termsAccepted]);

  const handleEmailAuthSubmit = async (e) => {
    e.preventDefault();
    setAuthError("");
    if (!termsAccepted) {
      setAuthError("Please accept the Terms & Conditions to continue.");
      return;
    }
    setAuthLoading(true);
    const endpoint = authMode === "register" ? "/api/auth/register" : "/api/auth/login";
    const body =
      authMode === "register"
        ? {
            name: authName.trim(),
            email: authEmail.trim(),
            password: authPassword,
            role: selectedRole,
            terms_accepted: true,
          }
        : {
            email: authEmail.trim(),
            password: authPassword,
            role: selectedRole,
          };

    try {
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      if (!res.ok) {
        setAuthError(data.detail || "Authentication failed. Check your credentials.");
      } else {
        completeAuthSession(data);
      }
    } catch {
      setAuthError("Cannot connect to backend (http://127.0.0.1:8000). Ensure Stage 1 server is running.");
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = () => {
    setLogoutConfirmOpen(false);
    setUser(null);
    setToken("");
    localStorage.removeItem("showup_user");
    localStorage.removeItem("showup_token");
    setAuthError("");
    setView("login");
  };

  const toggleSave = (id) => {
    setSavedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const resetFilters = () => {
    setRoleFilter("");
    setKeyword("");
    setWhenFilter("any");
    setCostFilter("any");
    setCertOnly(false);
    setFoodOnly(false);
    setSavedOnly(false);
    setTopicFilter("");
    setCityFilter("");
    setDistanceFilter("any");
  };

  const handleUseLocation = () => {
    setCityFilter("Kirtipur, Kathmandu");
    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        () => setDistanceFilter("10km"),
        () => setDistanceFilter("10km")
      );
    } else {
      setDistanceFilter("10km");
    }
  };

  const filteredEvents = useMemo(() => {
    return events.filter((ev) => {
      if (activeView === "saved" && !savedIds.includes(ev.id)) return false;
      if (savedOnly && !savedIds.includes(ev.id)) return false;
      if (certOnly && !ev.certificate) return false;
      if (foodOnly && !ev.food) return false;
      if (costFilter !== "any" && ev.costType !== costFilter) return false;
      if (topicFilter && ev.topic !== topicFilter) return false;
      if (
        cityFilter.trim() &&
        !`${ev.city} ${ev.venue}`.toLowerCase().includes(cityFilter.trim().toLowerCase())
      ) {
        return false;
      }
      if (roleFilter) {
        const joined = `${ev.roles.join(" ")} ${ev.title}`.toLowerCase();
        if (!joined.includes(roleFilter.toLowerCase())) return false;
      }
      if (keyword.trim()) {
        const hay = `${ev.title} ${ev.venue} ${ev.city} ${ev.topic}`.toLowerCase();
        if (!hay.includes(keyword.trim().toLowerCase())) return false;
      }
      return true;
    });
  }, [
    events,
    activeView,
    savedIds,
    savedOnly,
    certOnly,
    foodOnly,
    costFilter,
    topicFilter,
    cityFilter,
    roleFilter,
    keyword,
  ]);

  const renderAboutFaqAndChiyaSections = () => (
    <>
      <section id="about-section" className="faq-shell" style={{ marginTop: "36px" }}>
        <div className="faq-eyebrow">ABOUT SHOWUP</div>
        <h2 className="faq-title" style={{ fontSize: "40px" }}>
          Built for builders &amp; students
        </h2>
        <p
          className="faq-subtitle"
          style={{ fontSize: "18px", lineHeight: 1.65, maxWidth: "820px", margin: "0 auto" }}
        >
          Created by student developer Anshuman Paudel in Kirtipur, Kathmandu so students
          and builders can step up, take real roles, and gain practical experience.
        </p>

        <div className="about-story-grid">
          <div className="about-pillar">
            <div className="about-pillar-tag">01 · THE CAUSE</div>
            <h3 className="about-pillar-heading">Why Showup Started</h3>
            <p className="about-pillar-copy">
              Students and early builders often have energy and willingness to contribute,
              while local hackathons, workshops, and community events constantly need
              dependable volunteers, speakers, and hosts.
            </p>
          </div>

          <div className="about-pillar">
            <div className="about-pillar-tag">02 · THE PROBLEM</div>
            <h3 className="about-pillar-heading">Scattered Info &amp; Unclear Roles</h3>
            <p className="about-pillar-copy">
              Event calls are scattered across chats and posters without clear role details,
              food or certificate perks, location filters, or a straightforward way for
              organizers and attendees to coordinate.
            </p>
          </div>

          <div className="about-pillar">
            <div className="about-pillar-tag">03 · HOW WE SOLVE IT</div>
            <h3 className="about-pillar-heading">One Structured Role Hub</h3>
            <p className="about-pillar-copy">
              Showup separates Finder and Organizer workflows, filters events by role,
              topic, perks, city, and distance, and presents clear event details with
              maps and structured backend storage.
            </p>
          </div>

          <div className="about-pillar">
            <div className="about-pillar-tag">04 · WHAT THIS APP HAS SOLVED</div>
            <h3 className="about-pillar-heading">Real Impact for Students &amp; Hosts</h3>
            <p className="about-pillar-copy">
              It replaces guesswork with one searchable board where students find
              hands-on roles to build real experience and CV proof, while organizers
              publish clear opportunities in one place.
            </p>
          </div>
        </div>
      </section>

      <section id="faq-section" className="faq-shell" style={{ marginTop: "28px" }}>
        <div className="faq-eyebrow">HELP &amp; DETAILS</div>
        <h2 className="faq-title">Frequently Asked Questions</h2>
        <p className="faq-subtitle">
          Quick answers about roles, perks, location filters, and the SQLite backend.
        </p>

        {FAQ_ITEMS.map((item, idx) => {
          const isOpen = openFaq === idx;
          return (
            <div className="faq-item" key={item.q}>
              <button
                type="button"
                className="faq-trigger"
                onClick={() => setOpenFaq(isOpen ? -1 : idx)}
              >
                <span>{item.q}</span>
                <span>{isOpen ? "×" : "+"}</span>
              </button>
              {isOpen && <div className="faq-answer">{item.a}</div>}
            </div>
          );
        })}
      </section>
    </>
  );

  return (
    <div className="page-wrap">
      <header className="topbar-header">
        <div className="topbar-cluster">
          <nav className="top-nav" aria-label="Primary navigation">
            <a
              href="#top"
              className="nav-brand"
              onClick={(e) => {
                e.preventDefault();
                if (isAuthenticated) setView("home");
                else {
                  setView("login");
                  setAuthError("Please sign in first to access internal Showup pages.");
                }
              }}
            >
              <ShowupLogo />
            </a>

            <button
              type="button"
              className={`nav-btn ${activeView === "home" ? "active" : ""}`}
              onClick={() => {
                if (isAuthenticated) setView("home");
                else {
                  setView("login");
                  setAuthError("Please sign in first to access internal Showup pages.");
                }
              }}
            >
              Home
            </button>

            <button
              type="button"
              className={`nav-btn ${activeView === "saved" ? "active" : ""}`}
              onClick={() => {
                if (isAuthenticated) setView("saved");
                else {
                  setView("login");
                  setAuthError("Please sign in first to access internal Showup pages.");
                }
              }}
            >
              Saved
            </button>

            <a href="#faq-section" className="nav-btn">
              FAQ
            </a>

            <a href="#about-section" className="nav-btn">
              About
            </a>

            <button
              type="button"
              className="nav-btn"
              onClick={() => setGithubConfirmOpen(true)}
            >
              GitHub
            </button>

            <a href="#chiya-section" className="nav-cta" onClick={handleDonateClick}>
              Donate
            </a>

            {isAuthenticated && (
              <button
                type="button"
                className="nav-btn"
                onClick={() => setLogoutConfirmOpen(true)}
              >
                Logout
              </button>
            )}
          </nav>

          <button
            type="button"
            className="profile-chip"
            onClick={() => (isAuthenticated ? setView("account") : setView("login"))}
            title={isAuthenticated ? "Open Account & Preferences" : "Sign in required"}
          >
            <span className="avatar-circle">
              {isAuthenticated && user?.avatar_url ? (
                <img src={user.avatar_url} alt={user.name} />
              ) : (
                <DefaultAvatarIcon />
              )}
            </span>
            <span className="profile-meta">
              <span className="profile-name">
                {isAuthenticated
                  ? (user?.name || user?.username || "User")
                  : "Guest"}
              </span>
              <span className="profile-role-sub">
                {isAuthenticated
                  ? `.${(String(user?.role || "explorer").toLowerCase() === "host" ? "organizer" : String(user?.role || "explorer").toLowerCase())}`
                  : ".explorer"}
              </span>
            </span>
          </button>
        </div>
      </header>

      {activeView === "login" ? (
        <>
          <div className="stage-intro-hero">
            <div className="intro-pill-badge">
              <span className="intro-dot" />
              <span>showup.runtime · finder + organizer event hub</span>
            </div>
            <h1 className="intro-display-title">
              Ship real roles.
              <span className="intro-serif-line">The proof stays.</span>
            </h1>
            <p className="intro-lead-copy">
              Skip passive scrolling. Step into live hackathons, tech talks, and campus
              builds as a volunteer, speaker, or host—backed by SQLite and verified access.
            </p>
            <div className="mono-highlight-strip">
              <span className="mono-token">$ showup --mode</span>
              <span>[role: volunteer | speaker | host]</span>
              <span>·</span>
              <span>[certs + food + maps]</span>
              <span>·</span>
              <span>[sqlite + gsi]</span>
            </div>
          </div>

          <section id="login-container" className="auth-wrapper">
            <div className="auth-showcase">
              <div>
                <div className="auth-showcase-badge">
                  <ShowupLogo size={30} light />
                  <span>SHOWUP PLATFORM</span>
                </div>
                <h1>Show up, take a role, build real proof.</h1>
                <p>
                  Sign in to access internal pages. Finders discover events and apply to
                  volunteer, speak, or host. Organizers publish events and manage roles.
                </p>

                <div className="role-split-cards">
                  <div className="role-info-box">
                    <div className="role-info-title">1. Login as Finder</div>
                    <div className="role-info-desc">
                      Browse upcoming events, filter by location and perks, apply for open
                      positions, and download verified PDF entry tickets.
                    </div>
                  </div>
                  <div className="role-info-box">
                    <div className="role-info-title">2. Login as Organizer</div>
                    <div className="role-info-desc">
                      Publish detailed event listings, set volunteer/speaker certificates,
                      configure eSewa payments, and track participants.
                    </div>
                  </div>
                </div>
              </div>

              <div style={{ fontSize: "13px", color: "#98a2b3", marginTop: "26px" }}>
                Kirtipur, Kathmandu · Student Developer Initiative
              </div>
            </div>

            <div className="auth-panel">
              <div className="filter-label">STEP 1 · SELECT YOUR ROLE</div>
              <div className="role-selector-grid">
                <button
                  type="button"
                  className={`role-switch-btn ${selectedRole === "finder" ? "active" : ""}`}
                  onClick={() => {
                    setSelectedRole("finder");
                    setAuthError("");
                  }}
                >
                  Login as Finder
                </button>
                <button
                  type="button"
                  className={`role-switch-btn ${selectedRole === "organizer" ? "active" : ""}`}
                  onClick={() => {
                    setSelectedRole("organizer");
                    setAuthError("");
                  }}
                >
                  Login as Organizer
                </button>
              </div>

              <div className="mode-tabs">
                <button
                  type="button"
                  className={`mode-tab ${authMode === "login" ? "active" : ""}`}
                  onClick={() => {
                    setAuthMode("login");
                    setAuthError("");
                  }}
                >
                  Sign In
                </button>
                <button
                  type="button"
                  className={`mode-tab ${authMode === "register" ? "active" : ""}`}
                  onClick={() => {
                    setAuthMode("register");
                    setAuthError("");
                  }}
                >
                  Create Account
                </button>
              </div>

              {authError && <div className="error-banner">{authError}</div>}

              <div
                id="google-signin-btn"
                style={{ display: "flex", justifyContent: "center", marginBottom: "14px" }}
              />

              <div
                style={{
                  textAlign: "center",
                  fontSize: "12px",
                  color: "var(--muted)",
                  marginBottom: "12px",
                }}
              >
                OR CONTINUE WITH EMAIL ({selectedRole.toUpperCase()})
              </div>

              <form onSubmit={handleEmailAuthSubmit}>
                {authMode === "register" && (
                  <div className="filter-group">
                    <label className="filter-sublabel" htmlFor="auth-name">
                      Full Name
                    </label>
                    <input
                      id="auth-name"
                      className="input-box"
                      placeholder="Anshuman Paudel"
                      value={authName}
                      onChange={(e) => setAuthName(e.target.value)}
                      required
                    />
                  </div>
                )}

                <div className="filter-group">
                  <label className="filter-sublabel" htmlFor="auth-email">
                    Email Address
                  </label>
                  <input
                    id="auth-email"
                    type="email"
                    className="input-box"
                    placeholder="you@gmail.com"
                    value={authEmail}
                    onChange={(e) => setAuthEmail(e.target.value)}
                    required
                  />
                </div>

                <div className="filter-group">
                  <label className="filter-sublabel" htmlFor="auth-pass">
                    Password
                  </label>
                  <input
                    id="auth-pass"
                    type="password"
                    className="input-box"
                    placeholder="••••••••"
                    value={authPassword}
                    onChange={(e) => setAuthPassword(e.target.value)}
                    required
                  />
                </div>

                <label className="terms-box">
                  <input
                    type="checkbox"
                    checked={termsAccepted}
                    onChange={(e) => setTermsAccepted(e.target.checked)}
                  />
                  <span>
                    I agree to the Showup Terms &amp; Conditions. My email and profile
                    data will be saved in the database and may be used later for event
                    networking and platform purposes.
                  </span>
                </label>

                <button
                  type="submit"
                  className="primary-btn"
                  style={{ width: "100%" }}
                  disabled={authLoading}
                >
                  {authLoading
                    ? "Verifying..."
                    : authMode === "register"
                    ? `Register as ${selectedRole === "finder" ? "Finder" : "Organizer"}`
                    : `Sign in as ${selectedRole === "finder" ? "Finder" : "Organizer"}`}
                </button>
              </form>
            </div>
          </section>

          {renderAboutFaqAndChiyaSections()}
        </>
      ) : activeView === "account" ? (
        <>
          <section className="faq-shell" style={{ maxWidth: "580px", margin: "0 auto" }}>
            <div className="faq-eyebrow">USER PROFILE</div>
            <h1 className="faq-title" style={{ fontSize: "30px" }}>
              {user?.name}
            </h1>
            <p className="faq-subtitle">
              {user ? `${user.email} · Role: ${user.role.toUpperCase()}` : ""}
            </p>
            <div style={{ display: "flex", gap: "10px", justifyContent: "center" }}>
              <button
                type="button"
                className="primary-btn"
                onClick={() => setView((user?.role === "organizer" || user?.role === "host") ? "organizer" : "home")}
              >
                Back to Workspace
              </button>
              <button type="button" className="role-pill" onClick={handleLogout}>
                Log out
              </button>
            </div>
          </section>
          {renderAboutFaqAndChiyaSections()}
        </>
      ) : activeView === "organizer" ? (
        <>
          <section className="faq-shell">
            <div className="faq-eyebrow">ORGANIZER WORKSPACE</div>
            <h1 className="faq-title" style={{ fontSize: "32px" }}>
              Organizer Event Studio
            </h1>
            <p className="faq-subtitle">
              Welcome, {user?.name}. Detailed Organizer event creation form with eSewa
              payouts, Google Maps link, and role perks is queued for Stage 5.
            </p>
            <div style={{ textAlign: "center" }}>
              <button type="button" className="primary-btn" onClick={() => setView("home")}>
                Preview Finder Event Feed
              </button>
            </div>
          </section>
          {renderAboutFaqAndChiyaSections()}
        </>
      ) : activeView === "admin" ? (
        <>
          <section className="faq-shell">
            <div className="faq-eyebrow">ADMIN CONTROL</div>
            <h1 className="faq-title" style={{ fontSize: "32px" }}>
              Admin Dashboard
            </h1>
            <p className="faq-subtitle">
              Signed in with Admin privileges ({user?.email}). Full database audit table is
              queued for Stage 7.
            </p>
            <div style={{ textAlign: "center" }}>
              <button type="button" className="primary-btn" onClick={() => setView("home")}>
                View Live Events
              </button>
            </div>
          </section>
          {renderAboutFaqAndChiyaSections()}
        </>
      ) : (
        <>
          <header className="hero">
            <h1>
              Find events. Get
              <br />
              experience.
            </h1>
            <p>
              Every event below needs someone to volunteer, speak or host. Pick a role,
              show up, and add it to your CV.
            </p>
            <div className="role-row">
              {[
                { label: "I can volunteer", value: "volunteer" },
                { label: "I can speak", value: "speak" },
                { label: "I can host", value: "host" },
              ].map((btn) => (
                <button
                  key={btn.value}
                  type="button"
                  className={`role-pill ${roleFilter === btn.value ? "active" : ""}`}
                  onClick={() =>
                    setRoleFilter((prev) => (prev === btn.value ? "" : btn.value))
                  }
                >
                  {btn.label}
                </button>
              ))}
            </div>
          </header>

          <div className="main-grid">
            <aside className="filter-card">
              <div className="filter-head">
                <span>Filter by</span>
                <button type="button" className="link-btn" onClick={resetFilters}>
                  Reset
                </button>
              </div>

              <div className="filter-group">
                <label className="filter-label" htmlFor="kw-input">
                  KEYWORD
                </label>
                <input
                  id="kw-input"
                  className="input-box"
                  placeholder="Search by name, topic or venue"
                  value={keyword}
                  onChange={(e) => setKeyword(e.target.value)}
                />
              </div>

              <div className="filter-group">
                <div className="filter-label">WHEN &amp; COST</div>
                <label className="filter-sublabel" htmlFor="when-select">
                  When
                </label>
                <select
                  id="when-select"
                  className="select-box"
                  style={{ marginBottom: "8px" }}
                  value={whenFilter}
                  onChange={(e) => setWhenFilter(e.target.value)}
                >
                  <option value="any">Any date</option>
                  <option value="upcoming">Upcoming</option>
                </select>
<label className="filter-sublabel" htmlFor="cost-select">
                  Cost
                </label>
                <select
                  id="cost-select"
                  className="select-box"
                  value={costFilter}
                  onChange={(e) => setCostFilter(e.target.value)}
                >
                  <option value="any">Free or paid</option>
                  <option value="free">Free</option>
                  <option value="paid">Paid</option>
                </select>
              </div>

              <div className="filter-group">
                <div className="filter-label">PERKS &amp; SAVED</div>
                <label className="check-item">
                  <input
                    type="checkbox"
                    checked={certOnly}
                    onChange={(e) => setCertOnly(e.target.checked)}
                  />
                  E-certificate
                </label>
                <label className="check-item">
                  <input
                    type="checkbox"
                    checked={foodOnly}
                    onChange={(e) => setFoodOnly(e.target.checked)}
                  />
                  Food provided
                </label>
                <label className="check-item">
                  <input
                    type="checkbox"
                    checked={savedOnly}
                    onChange={(e) => setSavedOnly(e.target.checked)}
                  />
                  Saved only
                </label>
              </div>

              <div className="filter-group">
                <div className="filter-label">TOPICS</div>
                <div className="topic-row">
                  {["COMPUTER", "HACK", "TECH"].map((topic) => (
                    <button
                      key={topic}
                      type="button"
                      className={`topic-chip ${topicFilter === topic ? "active" : ""}`}
                      onClick={() =>
                        setTopicFilter((prev) => (prev === topic ? "" : topic))
                      }
                    >
                      {topic}
                    </button>
                  ))}
                </div>
              </div>

              <div className="filter-group">
                <label className="filter-sublabel" htmlFor="city-input">
                  City
                </label>
                <input
                  id="city-input"
                  className="input-box"
                  placeholder="e.g. Kirtipur, Kathmandu"
                  value={cityFilter}
                  onChange={(e) => setCityFilter(e.target.value)}
                />
              </div>

              <div className="filter-group" style={{ marginBottom: 0 }}>
                <label className="filter-sublabel" htmlFor="dist-select">
                  Within distance
                </label>
                <select
                  id="dist-select"
                  className="select-box"
                  value={distanceFilter}
                  onChange={(e) => setDistanceFilter(e.target.value)}
                >
                  <option value="any">Any distance</option>
                  <option value="5km">Within 5 km</option>
                  <option value="10km">Within 10 km</option>
                  <option value="25km">Within 25 km</option>
                </select>
                <button
                  type="button"
                  className="loc-btn"
                  onClick={handleUseLocation}
                >
                  Use my location
                </button>
              </div>
            </aside>

            <main>
              <div className="events-count">
                {filteredEvents.length}{" "}
                {filteredEvents.length === 1 ? "upcoming event" : "upcoming events"}
              </div>

              {filteredEvents.length === 0 ? (
                <div className="event-card">
                  <div>No matching events found.</div>
                </div>
              ) : (
                filteredEvents.map((ev) => {
                  const isSaved = savedIds.includes(ev.id);
                  return (
                    <article className="event-card" key={ev.id}>
                      <div className="date-col">
                        <div className="date-big">{ev.dateLabel}</div>
                        <div>{ev.monthDay}</div>
                        <div style={{ marginTop: "8px" }}>{ev.timeLabel}</div>
                      </div>

                      <div>
                        <div className="role-tags">
                          {ev.roles.map((r) => (
                            <span key={r} className="role-tag">
                              {r}
                            </span>
                          ))}
                        </div>
                        <h2 className="event-title">{ev.title}</h2>
                        <div className="event-venue">{ev.venue}</div>
                        <div className="event-perks">
                          {ev.certificate && <span>🎓 E-certificate</span>}
                          {ev.food && <span>🍽️ {ev.snacksText}</span>}
                        </div>
                      </div>

                      <button
                        type="button"
                        className="star-btn"
                        aria-label="Save event"
                        onClick={() => toggleSave(ev.id)}
                      >
                        {isSaved ? "★" : "☆"}
                      </button>
                    </article>
                  );
                })
              )}
            </main>
          </div>

          {renderAboutFaqAndChiyaSections()}
        </>
      )}

            <section id="chiya-section" className="chiya-shell" style={{ marginTop: "28px" }}>
        <div className="chiya-left">
          <div className="chiya-icon">☕</div>
          <div>
            <div className="section-eyebrow" style={{ marginBottom: "6px" }}>
              SUPPORT SHOWUP · STUDENT DEVELOPER PROJECT
            </div>
            <h2 style={{ margin: "0 0 6px", fontSize: "24px" }}>Buy me chiya</h2>
            <p style={{ margin: 0, fontSize: "14.5px", color: "var(--muted)", lineHeight: 1.55 }}>
              Built by student developer Anshuman Paudel to keep local hackathons, talks, and volunteer roles easy to find.
            </p>
          </div>
        </div>
        <div className="qr-card">
          <img src="/chiya-qr.png" alt="Buy me chiya QR code" />
          <div style={{ fontSize: "11px", fontWeight: 700, color: "var(--muted)", fontFamily: "var(--mono)" }}>
            Scan QR to donate
          </div>
        </div>
      </section>

      <footer className="footer-card">
        <div>
          <div style={{ fontWeight: 700, marginBottom: "8px" }}>About Showup</div>
          <p style={{ margin: 0, color: "var(--muted)", lineHeight: 1.55 }}>
            Built by student developer Anshuman Paudel to connect students and
            builders with hands-on volunteer, speaker, and host roles.
          </p>
        </div>

        <div>
          <div className="footer-col-title">EXPLORE</div>
          <button
            type="button"
            className="footer-link"
            onClick={() => navigateProtected("home")}
          >
            All events
          </button>
          <button
            type="button"
            className="footer-link"
            onClick={() => navigateProtected("saved")}
          >
            Saved roles
          </button>
        </div>

        <div>
          <div className="footer-col-title">PROJECT</div>
          <button
            type="button"
            className="footer-link"
            onClick={() => scrollToSection("about-section")}
          >
            About &amp; Story
          </button>
          <button
            type="button"
            className="footer-link"
            onClick={() => scrollToSection("faq-section")}
          >
            FAQ &amp; Support
          </button>
        </div>

        <div>
          <div className="footer-col-title">BASIC DETAILS</div>
          <div className="footer-link">Student Developer Project</div>
          <div className="footer-link">Base: Kirtipur, Kathmandu</div>
        </div>
      </footer>

      {logoutConfirmOpen && (
        <div
          className="modal-backdrop"
          onClick={() => setLogoutConfirmOpen(false)}
        >
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <h2 style={{ margin: "0 0 10px", fontSize: "19px" }}>
              Log out of Showup?
            </h2>
            <p style={{ margin: "0 0 18px", fontSize: "14px", color: "var(--muted)", lineHeight: 1.5 }}>
              Are you sure you want to log out of your current session? You will need to sign in again to access internal pages.
            </p>
            <div style={{ display: "flex", gap: "8px", justifyContent: "flex-end" }}>
              <button
                type="button"
                className="role-pill"
                onClick={() => setLogoutConfirmOpen(false)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="primary-btn"
                onClick={handleLogout}
              >
                Log out
              </button>
            </div>
          </div>
        </div>
      )}

      {githubConfirmOpen && (
        <div
          className="modal-backdrop"
          onClick={() => setGithubConfirmOpen(false)}
        >
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <h2 style={{ margin: "0 0 10px", fontSize: "19px" }}>
              External Redirect Notice
            </h2>
            <p style={{ margin: "0 0 12px", fontSize: "14px", color: "var(--muted)", lineHeight: 1.5 }}>
              You are being redirected outside Showup to the following link:
            </p>
            <div
              style={{
                background: "var(--pill)",
                border: "1px solid var(--border)",
                borderRadius: "8px",
                padding: "9px 11px",
                fontSize: "13px",
                fontFamily: "monospace",
                marginBottom: "16px",
              }}
            >
              "{GITHUB_REPO_URL}"
            </div>
            <div style={{ display: "flex", gap: "8px", justifyContent: "flex-end" }}>
              <button
                type="button"
                className="role-pill"
                onClick={() => setGithubConfirmOpen(false)}
              >
                Stay here
              </button>
              <a
                href={GITHUB_REPO_URL}
                target="_blank"
                rel="noreferrer"
                className="primary-btn"
                style={{ textDecoration: "none" }}
                onClick={() => setGithubConfirmOpen(false)}
              >
                Continue to GitHub
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

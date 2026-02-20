import { useEffect, useState } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { useAuthStore } from "../store/authStore";
import { Menu, X, LogOut, Home, LayoutDashboard } from "lucide-react";

export default function Navbar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { token, logout, user } = useAuthStore();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [style, setStyle] = useState({
    maxWidth: "1100px",
    backgroundColor: "rgba(30,30,30,0.85)",
  });

  const isHome = location.pathname === "/";
  const isDashboard = location.pathname.startsWith("/dashboard");

  useEffect(() => {
    if (!isHome) {
      setStyle({
        maxWidth: "100%",
        backgroundColor: "rgba(30,30,30,0.95)",
      });
      return;
    }

    const hero = document.getElementById("hero");

    const handleScroll = () => {
      if (!hero) return;

      const heroHeight = hero.offsetHeight;
      const scrollY = window.scrollY;

      const rawProgress = 1 - scrollY / heroHeight;
      const progress = Math.max(0, Math.min(rawProgress, 1));

      const maxWidth = 1100;
      const minWidth = 720;
      const width = minWidth + (maxWidth - minWidth) * progress;

      const maxOpacity = 0.85;
      const minOpacity = 0.25;
      const opacity =
        maxOpacity - (maxOpacity - minOpacity) * progress;

      setStyle({
        maxWidth: `${width}px`,
        backgroundColor: `rgba(30,30,30,${opacity})`,
      });
    };

    handleScroll();
    window.addEventListener("scroll", handleScroll, { passive: true });
    return () => window.removeEventListener("scroll", handleScroll);
  }, [isHome]);

  const handleLogout = () => {
    logout();
    localStorage.removeItem('token');
    setMobileMenuOpen(false);
    navigate('/');
  };

  const handleNavClick = (path) => {
    navigate(path);
    setMobileMenuOpen(false);
  };

  return (
    <nav
      style={style}
      className={`
        fixed top-0 left-0 right-0 z-50
        ${isHome ? 'top-4 left-1/2 -translate-x-1/2 rounded-xl w-[calc(100%-2rem)]' : 'top-0 left-0 w-full rounded-none'}
        backdrop-blur-xl
        transition-all duration-300 ease-out
        px-4 py-3
        will-change-[max-width,background-color]
      `}
    >
      <div className="flex items-center justify-between max-w-7xl mx-auto">
        {/* Logo */}
        <button
          onClick={() => navigate('/')}
          className="text-lg text-white italic font-semibold hover:text-yellow-400 transition flex items-center gap-2"
        >
          <Home className="w-5 h-5" />
          Kishan Seva
        </button>

        {/* Desktop Navigation - Home Page */}
        {isHome && (
          <>
            <ul className="hidden md:flex gap-6 text-sm text-gray-300">
              <li
                onClick={() => navigate('/')}
                className="hover:text-white font-semibold cursor-pointer transition"
              >
                Home
              </li>
              <li
                onClick={() => document.getElementById('features')?.scrollIntoView({ behavior: 'smooth' })}
                className="hover:text-white font-semibold cursor-pointer transition"
              >
                Features
              </li>
              <li
                onClick={() => navigate('/login')}
                className="hover:text-white font-semibold cursor-pointer transition"
              >
                Dashboard
              </li>
            </ul>

            <button
              onClick={() => {
                if (token) {
                  handleLogout();
                } else {
                  navigate("/login");
                }
              }}
              className="hidden md:block bg-white text-black text-sm px-4 py-2 rounded-lg hover:bg-gray-200 transition font-semibold"
            >
              {token ? 'Logout' : 'Get Started'}
            </button>
          </>
        )}

        {/* Desktop Navigation - Dashboard Page */}
        {isDashboard && (
          <>
            <ul className="hidden md:flex gap-2 text-sm text-gray-300">
              <li>
                <button
                  onClick={() => navigate('/')}
                  className="px-3 py-2 rounded-lg hover:bg-gray-700 transition flex items-center gap-1"
                >
                  <Home className="w-4 h-4" />
                  Home
                </button>
              </li>
            </ul>

            <div className="hidden md:flex items-center gap-4">
              {user && (
                <div className="text-sm text-gray-300 flex items-center gap-2">
                  <div>
                    <span className="font-semibold text-white block">{user.name || 'User'}</span>
                    <span className="text-xs text-gray-400">
                      {user.role === 'farmer' && '👨‍🌾 Farmer'}
                      {user.role === 'officer' && '👮 Officer'}
                      {user.role === 'admin' && '👨‍💼 Admin'}
                    </span>
                  </div>
                  <span className={`px-2 py-1 text-xs font-semibold rounded-full ${
                    user.role === 'admin' ? 'bg-red-500 text-white' :
                    user.role === 'officer' ? 'bg-blue-500 text-white' :
                    'bg-green-500 text-white'
                  }`}>
                    {user.role?.toUpperCase()}
                  </span>
                </div>
              )}
              <button
                onClick={handleLogout}
                className="flex items-center gap-2 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition text-sm font-semibold"
              >
                <LogOut className="w-4 h-4" />
                Logout
              </button>
            </div>
          </>
        )}

        {/* Mobile Menu Button */}
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          className="md:hidden flex flex-col gap-1.5 text-white"
        >
          {mobileMenuOpen ? (
            <X className="w-6 h-6" />
          ) : (
            <Menu className="w-6 h-6" />
          )}
        </button>
      </div>

      {/* Mobile Menu - Home Page */}
      {mobileMenuOpen && isHome && (
        <div className="md:hidden mt-4 pt-4 border-t border-white/10">
          <ul className="flex flex-col gap-3 text-sm text-gray-300">
            <li>
              <button
                onClick={() => handleNavClick('/')}
                className="w-full text-left px-3 py-2 rounded-lg hover:bg-gray-700 transition"
              >
                Home
              </button>
            </li>
            <li>
              <button
                onClick={() => {
                  document.getElementById('features')?.scrollIntoView({ behavior: 'smooth' });
                  setMobileMenuOpen(false);
                }}
                className="w-full text-left px-3 py-2 rounded-lg hover:bg-gray-700 transition"
              >
                Features
              </button>
            </li>
            <li>
              <button
                onClick={() => handleNavClick('/login')}
                className="w-full text-left px-3 py-2 rounded-lg hover:bg-gray-700 transition"
              >
                Dashboard
              </button>
            </li>
            <li>
              <button
                onClick={() => {
                  if (token) {
                    handleLogout();
                  } else {
                    handleNavClick("/login");
                  }
                }}
                className="mt-2 w-full bg-white text-black py-2 rounded-lg hover:bg-gray-200 transition font-semibold"
              >
                {token ? 'Logout' : 'Get Started'}
              </button>
            </li>
          </ul>
        </div>
      )}

      {/* Mobile Menu - Dashboard Page */}
      {mobileMenuOpen && isDashboard && (
        <div className="md:hidden mt-4 pt-4 border-t border-white/10">
          <ul className="flex flex-col gap-3 text-sm text-gray-300">
            <li>
              <button
                onClick={() => handleNavClick('/')}
                className="w-full text-left px-3 py-2 rounded-lg hover:bg-gray-700 transition flex items-center gap-2"
              >
                <Home className="w-4 h-4" />
                Home
              </button>
            </li>
            {user && (
              <li className="px-3 py-2 text-gray-400 text-xs flex flex-col gap-1">
                <div>Logged in as: <span className="text-white font-semibold">{user.name || 'User'}</span></div>
                <span className={`px-2 py-1 text-xs font-semibold rounded-full w-fit ${
                  user.role === 'admin' ? 'bg-red-500 text-white' :
                  user.role === 'officer' ? 'bg-blue-500 text-white' :
                  'bg-green-500 text-white'
                }`}>
                  {user.role === 'farmer' && '👨‍🌾 Farmer'}
                  {user.role === 'officer' && '👮 Officer'}
                  {user.role === 'admin' && '👨‍💼 Admin'}
                </span>
              </li>
            )}
            <li>
              <button
                onClick={handleLogout}
                className="w-full text-left px-3 py-2 rounded-lg hover:bg-red-700 transition flex items-center gap-2 text-red-400 hover:text-red-300"
              >
                <LogOut className="w-4 h-4" />
                Logout
              </button>
            </li>
          </ul>
        </div>
      )}
    </nav>
  );
}

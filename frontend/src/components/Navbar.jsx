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
    backgroundColor: "rgba(230, 215, 183, 0.95)",
  });

  const isHome = location.pathname === "/";
  const isDashboard = location.pathname.startsWith("/dashboard");

  useEffect(() => {
    setStyle({
      backgroundColor: "rgba(230, 215, 183, 0.95)",
    });
  }, []);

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
        fixed top-0 left-0 right-0 z-50 w-full
        backdrop-blur-md
        transition-all duration-300 ease-out
        px-4 py-3 border-b border-[#344128]/10
      `}
    >
      <div className="flex items-center justify-between max-w-7xl mx-auto">
        {/* Logo */}
        <button
          onClick={() => navigate('/')}
          className="text-lg text-[#344128] italic font-semibold hover:text-[#344128]/70 transition flex items-center gap-2"
        >
          Kishan Seva
        </button>

        {/* Desktop Navigation - Home Page */}
        {isHome && (
          <>
            <ul className="hidden md:flex gap-6 text-sm text-[#344128]/80">
              <li
                onClick={() => navigate('/')}
                className="hover:text-[#344128] font-semibold cursor-pointer transition"
              >
                Home
              </li>
              <li
                onClick={() => document.getElementById('features')?.scrollIntoView({ behavior: 'smooth' })}
                className="hover:text-[#344128] font-semibold cursor-pointer transition"
              >
                Features
              </li>
              <li
                onClick={() => navigate('/login')}
                className="hover:text-[#344128] font-semibold cursor-pointer transition"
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
              className="hidden md:block bg-[#344128] text-[#E6D7B7] text-sm px-4 py-2 rounded-lg hover:bg-[#344128]/80 transition font-semibold"
            >
              {token ? 'Logout' : 'Get Started'}
            </button>
          </>
        )}

        {/* Desktop Navigation - Dashboard Page */}
        {isDashboard && (
          <>
            <ul className="hidden md:flex gap-2 text-sm text-[#344128]/80">
              <li>
                <button
                  onClick={() => navigate('/')}
                  className="px-3 py-2 rounded-lg hover:bg-[#344128]/10 transition flex items-center gap-1 text-[#344128]"
                >
                  <Home className="w-4 h-4" />
                  Home
                </button>
              </li>
            </ul>

            <div className="hidden md:flex items-center gap-4">
              {user && (
                <div className="text-sm text-[#344128]/80 flex items-center gap-2">
                  <div>
                    <span className="font-semibold text-[#344128] block">{user.name || 'User'}</span>
                    <span className="text-xs text-[#344128]/60">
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
                className="flex items-center gap-2 px-4 py-2 bg-[#344128] text-[#E6D7B7] rounded-lg hover:bg-[#344128]/80 transition text-sm font-semibold"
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
          className="md:hidden flex flex-col gap-1.5 text-[#344128]"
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
        <div className="md:hidden mt-4 pt-4 border-t border-[#344128]/10">
          <ul className="flex flex-col gap-3 text-sm text-[#344128]/80">
            <li>
              <button
                onClick={() => handleNavClick('/')}
                className="w-full text-left px-3 py-2 rounded-lg hover:bg-[#344128]/10 transition"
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
                className="w-full text-left px-3 py-2 rounded-lg hover:bg-[#344128]/10 transition"
              >
                Features
              </button>
            </li>
            <li>
              <button
                onClick={() => handleNavClick('/login')}
                className="w-full text-left px-3 py-2 rounded-lg hover:bg-[#344128]/10 transition"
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
                className="mt-2 w-full bg-[#344128] text-[#E6D7B7] py-2 rounded-lg hover:bg-[#344128]/80 transition font-semibold"
              >
                {token ? 'Logout' : 'Get Started'}
              </button>
            </li>
          </ul>
        </div>
      )}

      {/* Mobile Menu - Dashboard Page */}
      {mobileMenuOpen && isDashboard && (
        <div className="md:hidden mt-4 pt-4 border-t border-[#344128]/10">
          <ul className="flex flex-col gap-3 text-sm text-[#344128]/80">
            <li>
              <button
                onClick={() => handleNavClick('/')}
                className="w-full text-left px-3 py-2 rounded-lg hover:bg-[#344128]/10 transition flex items-center gap-2"
              >
                <Home className="w-4 h-4" />
                Home
              </button>
            </li>
            {user && (
              <li className="px-3 py-2 text-[#344128]/60 text-xs flex flex-col gap-1">
                <div>Logged in as: <span className="text-[#344128] font-semibold">{user.name || 'User'}</span></div>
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
                className="w-full text-left px-3 py-2 rounded-lg hover:bg-red-500/10 transition flex items-center gap-2 text-red-600 hover:text-red-700"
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

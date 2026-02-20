import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { authAPI } from '../services/api';
import { useAuthStore } from '../store/authStore';
import toast from 'react-hot-toast';

export default function Login() {
  const navigate = useNavigate();
  const { setAuth } = useAuthStore();
  const [formData, setFormData] = useState({ email: '', password: '' });
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      const { data } = await authAPI.login(formData);
      setAuth(data.user, data.token);
      localStorage.setItem('token', data.token);
      toast.success('Login successful!');
      navigate('/dashboard');
    } catch (error) {
      toast.error(error.response?.data?.error || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  const containerVariants = {
    hidden: { opacity: 0 },
    visible: {
      opacity: 1,
      transition: {
        staggerChildren: 0.1,
        delayChildren: 0.2,
      },
    },
  };

  const itemVariants = {
    hidden: { opacity: 0, y: 20 },
    visible: {
      opacity: 1,
      y: 0,
      transition: { duration: 0.8, ease: "easeOut" },
    },
  };

  return (
    <div className="min-h-screen bg-[#0f0f0f] flex items-center justify-center px-4 pt-24">
      <motion.div
        className="max-w-md w-full"
        variants={containerVariants}
        initial="hidden"
        animate="visible"
      >
        {/* Card Container */}
        <motion.div
          className="bg-[#E6D7B7] rounded-2xl shadow-2xl p-8 md:p-10"
          variants={itemVariants}
          whileHover={{ boxShadow: "0 20px 60px rgba(244, 237, 221, 0.2)" }}
        >
          {/* Header */}
          <div className="text-center mb-8">
            <motion.h1
              className="text-5xl font-bold text-[#344128] mb-2"
              variants={itemVariants}
            >
              Kishan Seva
            </motion.h1>
            <motion.p className="text-[#344128]/70 text-sm font-medium" variants={itemVariants}>
              Your AI-Powered Farming Assistant
            </motion.p>
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} className="space-y-6">
            {/* Email Field */}
            <motion.div variants={itemVariants}>
              <label className="block text-sm font-semibold text-[#344128] mb-3">
                Email Address
              </label>
              <input
                type="email"
                required
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                className="w-full px-4 py-3 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128] placeholder-[#344128]/50"
                placeholder="farmer@example.com"
              />
            </motion.div>

            {/* Password Field */}
            <motion.div variants={itemVariants}>
              <label className="block text-sm font-semibold text-[#344128] mb-3">
                Password
              </label>
              <input
                type="password"
                required
                value={formData.password}
                onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                className="w-full px-4 py-3 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128] placeholder-[#344128]/50"
                placeholder="••••••••"
              />
            </motion.div>

            {/* Submit Button */}
            <motion.button
              type="submit"
              disabled={loading}
              className="w-full bg-[#344128] text-[#E6D7B7] py-3 px-4 rounded-lg hover:bg-[#344128]/90 transition-all font-semibold text-sm md:text-base disabled:opacity-50 disabled:cursor-not-allowed shadow-lg hover:shadow-xl"
              variants={itemVariants}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
            >
              {loading ? (
                <span className="flex items-center justify-center gap-2">
                  <div className="animate-spin">⏳</div> Logging in...
                </span>
              ) : (
                'Login'
              )}
            </motion.button>
          </form>

          {/* Register Link */}
          <motion.p className="mt-8 text-center text-sm text-[#344128]/70" variants={itemVariants}>
            Don't have an account?{' '}
            <Link
              to="/register"
              className="text-[#344128] hover:text-[#fec81d] font-semibold transition-colors"
            >
              Create one here
            </Link>
          </motion.p>
        </motion.div>

        {/* Back to Home */}
        <motion.button
          onClick={() => navigate('/')}
          className="mt-6 w-full text-center text-[#E6D7B7]/70 hover:text-[#E6D7B7] text-sm font-medium transition-colors"
          variants={itemVariants}
        >
          ← Back to Home
        </motion.button>
      </motion.div>
    </div>
  );
}

import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { authAPI } from '../services/api';
import { useAuthStore } from '../store/authStore';
import toast from 'react-hot-toast';

const DISTRICTS = [
  'Alappuzha', 'Ernakulam', 'Idukki', 'Kannur', 'Kasaragod',
  'Kollam', 'Kottayam', 'Kozhikode', 'Malappuram', 'Palakkad',
  'Pathanamthitta', 'Thiruvananthapuram', 'Thrissur', 'Wayanad'
];

export default function Register() {
  const navigate = useNavigate();
  const { setAuth } = useAuthStore();
  const [formData, setFormData] = useState({
    name: '',
    email: '',
    password: '',
    phone: '',
    district: '',
    role: 'farmer'
  });
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      const { data } = await authAPI.register(formData);
      setAuth(data.user, data.token);
      localStorage.setItem('token', data.token);
      toast.success('Registration successful!');
      navigate('/');
    } catch (error) {
      toast.error(error.response?.data?.error || 'Registration failed');
    } finally {
      setLoading(false);
    }
  };

  const containerVariants = {
    hidden: { opacity: 0 },
    visible: {
      opacity: 1,
      transition: {
        staggerChildren: 0.08,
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
    <div className="min-h-screen bg-[#0f0f0f] flex items-center justify-center px-4 py-8 pt-24">
      <motion.div
        className="max-w-md w-full"
        variants={containerVariants}
        initial="hidden"
        animate="visible"
      >
        {/* Card Container */}
        <motion.div
          className="bg-[#E6D7B7] rounded-2xl shadow-2xl p-8"
          variants={itemVariants}
          whileHover={{ boxShadow: "0 20px 60px rgba(244, 237, 221, 0.2)" }}
        >
          {/* Header */}
          <div className="text-center mb-6">
            <motion.h1
              className="text-4xl font-bold text-[#344128] mb-2"
              variants={itemVariants}
            >
              Kishan Seva
            </motion.h1>
            <motion.p className="text-[#344128]/70 text-sm font-medium" variants={itemVariants}>
              Create your farming account
            </motion.p>
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Name Field */}
            <motion.div variants={itemVariants}>
              <label className="block text-sm font-semibold text-[#344128] mb-2">Full Name</label>
              <input
                type="text"
                required
                value={formData.name}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                className="w-full px-4 py-2.5 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128] placeholder-[#344128]/50"
                placeholder="Your name"
              />
            </motion.div>

            {/* Email Field */}
            <motion.div variants={itemVariants}>
              <label className="block text-sm font-semibold text-[#344128] mb-2">Email Address</label>
              <input
                type="email"
                required
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                className="w-full px-4 py-2.5 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128] placeholder-[#344128]/50"
                placeholder="farmer@example.com"
              />
            </motion.div>

            {/* Password Field */}
            <motion.div variants={itemVariants}>
              <label className="block text-sm font-semibold text-[#344128] mb-2">Password</label>
              <input
                type="password"
                required
                minLength={6}
                value={formData.password}
                onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                className="w-full px-4 py-2.5 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128] placeholder-[#344128]/50"
                placeholder="••••••••"
              />
            </motion.div>

            {/* Phone Field */}
            <motion.div variants={itemVariants}>
              <label className="block text-sm font-semibold text-[#344128] mb-2">Phone Number</label>
              <input
                type="tel"
                value={formData.phone}
                onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                className="w-full px-4 py-2.5 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128] placeholder-[#344128]/50"
                placeholder="+91 XXXXXXXXXX"
              />
            </motion.div>

            {/* District Field */}
            <motion.div variants={itemVariants}>
              <label className="block text-sm font-semibold text-[#344128] mb-2">District</label>
              <select
                value={formData.district}
                onChange={(e) => setFormData({ ...formData, district: e.target.value })}
                className="w-full px-4 py-2.5 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128]"
              >
                <option value="">Select District</option>
                {DISTRICTS.map(district => (
                  <option key={district} value={district}>{district}</option>
                ))}
              </select>
            </motion.div>

            {/* Role Selection */}
            <motion.div variants={itemVariants}>
              <label className="block text-sm font-semibold text-[#344128] mb-3">Role</label>
              <div className="grid grid-cols-3 gap-2">
                {['farmer', 'officer', 'admin'].map((roleOption) => (
                  <label
                    key={roleOption}
                    className={`flex items-center justify-center py-2 px-3 rounded-lg cursor-pointer transition-all border-2 ${
                      formData.role === roleOption
                        ? 'bg-[#344128] border-[#344128] text-[#E6D7B7]'
                        : 'bg-[#F4EDDD] border-[#344128]/20 text-[#344128] hover:border-[#344128]/50'
                    }`}
                  >
                    <input
                      type="radio"
                      name="role"
                      value={roleOption}
                      checked={formData.role === roleOption}
                      onChange={(e) => setFormData({ ...formData, role: e.target.value })}
                      className="sr-only"
                    />
                    <span className="text-xs font-semibold capitalize">{roleOption}</span>
                  </label>
                ))}
              </div>
            </motion.div>

            {/* Submit Button */}
            <motion.button
              type="submit"
              disabled={loading}
              className="w-full bg-[#344128] text-[#E6D7B7] py-3 px-4 rounded-lg hover:bg-[#344128]/90 transition-all font-semibold text-sm disabled:opacity-50 disabled:cursor-not-allowed shadow-lg hover:shadow-xl mt-6"
              variants={itemVariants}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
            >
              {loading ? (
                <span className="flex items-center justify-center gap-2">
                  <div className="animate-spin">⏳</div> Registering...
                </span>
              ) : (
                'Create Account'
              )}
            </motion.button>
          </form>

          {/* Login Link */}
          <motion.p className="mt-6 text-center text-sm text-[#344128]/70" variants={itemVariants}>
            Already have an account?{' '}
            <Link
              to="/login"
              className="text-[#344128] hover:text-[#fec81d] font-semibold transition-colors"
            >
              Sign in
            </Link>
          </motion.p>
        </motion.div>
      </motion.div>
    </div>
  );
}

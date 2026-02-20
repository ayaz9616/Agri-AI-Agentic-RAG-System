import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import { profileAPI } from '../services/api';
import toast from 'react-hot-toast';

const DISTRICTS = [
  'Alappuzha', 'Ernakulam', 'Idukki', 'Kannur', 'Kasaragod',
  'Kollam', 'Kottayam', 'Kozhikode', 'Malappuram', 'Palakkad',
  'Pathanamthitta', 'Thiruvananthapuram', 'Thrissur', 'Wayanad'
];

export default function Profile() {
  const queryClient = useQueryClient();
  const [formData, setFormData] = useState({
    farmSize: '',
    farmingExperience: '',
    primaryCrops: [],
    irrigationType: '',
    soilType: '',
    farmingType: 'conventional',
    preferredLanguage: 'en'
  });

  const { data: profileData } = useQuery({
    queryKey: ['profile'],
    queryFn: () => profileAPI.get()
  });

  const updateMutation = useMutation({
    mutationFn: profileAPI.update,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['profile'] });
      toast.success('Profile updated successfully!');
    },
    onError: (error) => {
      toast.error(error.response?.data?.error || 'Failed to update profile');
    }
  });

  useEffect(() => {
    if (profileData?.data?.data) {
      setFormData(prev => ({ ...prev, ...profileData.data.data }));
    }
  }, [profileData]);

  const handleSubmit = (e) => {
    e.preventDefault();
    updateMutation.mutate(formData);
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
    <motion.div
      className="max-w-3xl mx-auto"
      variants={containerVariants}
      initial="hidden"
      animate="visible"
    >
      <motion.h1 className="text-4xl font-bold text-[#344128] mb-8" variants={itemVariants}>
        Farm Profile Settings
      </motion.h1>

      <motion.form
        onSubmit={handleSubmit}
        className="bg-[#E6D7B7] p-8 rounded-2xl shadow-xl border border-[#344128]/10 space-y-6"
        variants={itemVariants}
      >
        {/* Farm Size & Experience */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <motion.div variants={itemVariants}>
            <label className="block text-sm font-semibold text-[#344128] mb-3">Farm Size (acres)</label>
            <input
              type="number"
              step="0.01"
              value={formData.farmSize}
              onChange={(e) => setFormData({ ...formData, farmSize: e.target.value })}
              className="w-full px-4 py-3 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128]"
              placeholder="Enter farm size"
            />
          </motion.div>

          <motion.div variants={itemVariants}>
            <label className="block text-sm font-semibold text-[#344128] mb-3">Farming Experience (years)</label>
            <input
              type="number"
              value={formData.farmingExperience}
              onChange={(e) => setFormData({ ...formData, farmingExperience: e.target.value })}
              className="w-full px-4 py-3 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128]"
              placeholder="Years of experience"
            />
          </motion.div>
        </div>

        {/* Irrigation & Soil Type */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <motion.div variants={itemVariants}>
            <label className="block text-sm font-semibold text-[#344128] mb-3">Irrigation Type</label>
            <select
              value={formData.irrigationType}
              onChange={(e) => setFormData({ ...formData, irrigationType: e.target.value })}
              className="w-full px-4 py-3 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128]"
            >
              <option value="">Select Irrigation Type</option>
              <option value="rainfed">Rainfed</option>
              <option value="drip">Drip</option>
              <option value="sprinkler">Sprinkler</option>
              <option value="flood">Flood</option>
              <option value="mixed">Mixed</option>
            </select>
          </motion.div>

          <motion.div variants={itemVariants}>
            <label className="block text-sm font-semibold text-[#344128] mb-3">Soil Type</label>
            <select
              value={formData.soilType}
              onChange={(e) => setFormData({ ...formData, soilType: e.target.value })}
              className="w-full px-4 py-3 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128]"
            >
              <option value="">Select Soil Type</option>
              <option value="clay">Clay</option>
              <option value="loam">Loam</option>
              <option value="sandy">Sandy</option>
              <option value="laterite">Laterite</option>
              <option value="alluvial">Alluvial</option>
              <option value="mixed">Mixed</option>
            </select>
          </motion.div>
        </div>

        {/* Farming Type & Language */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <motion.div variants={itemVariants}>
            <label className="block text-sm font-semibold text-[#344128] mb-3">Farming Type</label>
            <select
              value={formData.farmingType}
              onChange={(e) => setFormData({ ...formData, farmingType: e.target.value })}
              className="w-full px-4 py-3 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128]"
            >
              <option value="organic">Organic</option>
              <option value="conventional">Conventional</option>
              <option value="mixed">Mixed</option>
            </select>
          </motion.div>

          <motion.div variants={itemVariants}>
            <label className="block text-sm font-semibold text-[#344128] mb-3">Preferred Language</label>
            <select
              value={formData.preferredLanguage}
              onChange={(e) => setFormData({ ...formData, preferredLanguage: e.target.value })}
              className="w-full px-4 py-3 bg-[#F4EDDD] border-2 border-[#344128]/20 rounded-lg focus:outline-none focus:border-[#344128] focus:ring-2 focus:ring-[#344128]/10 transition-all text-[#344128]"
            >
              <option value="en">English</option>
              <option value="ml">Malayalam</option>
              <option value="hi">Hindi</option>
            </select>
          </motion.div>
        </div>

        {/* Submit Button */}
        <motion.button
          type="submit"
          disabled={updateMutation.isPending}
          className="w-full bg-[#344128] text-[#E6D7B7] py-3 px-4 rounded-lg hover:bg-[#344128]/90 transition-all font-semibold text-sm disabled:opacity-50 disabled:cursor-not-allowed shadow-lg hover:shadow-xl mt-8"
          variants={itemVariants}
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
        >
          {updateMutation.isPending ? (
            <span className="flex items-center justify-center gap-2">
              <div className="animate-spin">⏳</div> Saving...
            </span>
          ) : (
            'Save Profile'
          )}
        </motion.button>
      </motion.form>
    </motion.div>
  );
}

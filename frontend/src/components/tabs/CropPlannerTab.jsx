import { useState } from 'react';
import { Calendar, MapPin, Sprout, Bell, Loader2, CheckCircle, Clock } from 'lucide-react';
import axios from 'axios';
import toast from 'react-hot-toast';
import { pythonAPI_endpoints } from '../../services/api';

const KERALA_DISTRICTS = [
  "Thiruvananthapuram", "Kollam", "Pathanamthitta", "Alappuzha",
  "Kottayam", "Idukki", "Ernakulam", "Thrissur", "Palakkad",
  "Malappuram", "Kozhikode", "Wayanad", "Kannur", "Kasaragod"
];

const CropPlannerTab = ({ onAskQuestion }) => {
  const [viewMode, setViewMode] = useState('create'); // create, plans, analytics
  const [loading, setLoading] = useState(false);
  const [planCreated, setPlanCreated] = useState(false);
  const [createdCropName, setCreatedCropName] = useState('');
  const [formData, setFormData] = useState({
    userPhone: '',
    state: 'Kerala',
    district: 'Thiruvananthapuram',
    cropType: 'Paddy-I (Kharif)',
    variety: '',
    areaValue: 1.0,
    areaUnit: 'hectares',
    plantingDate: new Date().toISOString().split('T')[0],
    currentStage: '',
    lastActivityDate: new Date().toISOString().split('T')[0],
    soilType: '',
    irrigationType: '',
    enableNotifications: true,
    sendOnDay: true,
    reminder3Day: true,
    reminder1Day: true,
    notificationTime: '08:00',
    notificationLanguage: 'en'
  });

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : value
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!formData.userPhone || !formData.currentStage) {
      toast.error('Please fill in Phone Number and Current Stage');
      return;
    }

    setLoading(true);
    try {
      const reminderDays = [];
      if (formData.reminder3Day) reminderDays.push(3);
      if (formData.reminder1Day) reminderDays.push(1);

      // Match the Python backend's CreateCropPlanRequest model
      const payload = {
        user_id: formData.userPhone,   // user_id = phone number
        state: formData.state,
        district: formData.district,
        crops: [
          {
            crop_name: formData.cropType,
            variety: formData.variety || null,
            area_value: parseFloat(formData.areaValue),
            area_unit: formData.areaUnit,
            planting_date: formData.plantingDate,
            current_stage: formData.currentStage,
            last_activity_date: formData.lastActivityDate || null,
            soil_type: formData.soilType || null,
            irrigation_type: formData.irrigationType || null
          }
        ],
        notification_preferences: {
          enabled: formData.enableNotifications,
          send_on_activity_day: formData.sendOnDay,
          reminder_days_before: reminderDays,
          notification_time: formData.notificationTime,
          language: formData.notificationLanguage
        }
      };

      const response = await pythonAPI_endpoints.createCropPlan(payload);

      setPlanCreated(true);
      setCreatedCropName(formData.cropType);
      toast.success('🎉 Crop plan created successfully!');
    } catch (error) {
      console.error('Plan creation error:', error);
      toast.error('Failed to create plan: ' + (error.response?.data?.detail || error.message));
    } finally {
      setLoading(false);
    }
  };

  const suggestions = [
    `What are the best fertilizers for ${createdCropName} during ${formData.currentStage}?`,
    `How should I manage irrigation during ${formData.currentStage} of ${createdCropName}?`,
    `What pests and diseases should I watch out for in ${createdCropName} at this stage?`,
    `What are the weather considerations for ${createdCropName} in ${formData.district}?`,
    `How can I improve the yield of my ${createdCropName} crop?`,
    `What are the upcoming activities I should prepare for after ${formData.currentStage}?`
  ];

  return (
    <div className="p-6">
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-[#344128] flex items-center gap-2">
          <Calendar className="w-7 h-7 text-[#344128]" />
          Crop Activity Planner (AI-Powered)
        </h2>
        <p className="text-[#344128]/60 mt-2">
          Create personalized crop plans with automated activity scheduling and proactive notifications.
        </p>
      </div>

      {/* View Selector */}
      <div className="flex gap-2 mb-6">
        <button
          onClick={() => setViewMode('create')}
          className={`px-4 py-2 rounded-lg transition-colors ${
            viewMode === 'create'
              ? 'bg-[#344128] text-white'
              : 'bg-[#344128]/10 text-[#344128] hover:bg-[#344128]/20'
          }`}
        >
          ➕ Create New Plan
        </button>
        <button
          onClick={() => setViewMode('plans')}
          className={`px-4 py-2 rounded-lg transition-colors ${
            viewMode === 'plans'
              ? 'bg-[#344128] text-white'
              : 'bg-[#344128]/10 text-[#344128] hover:bg-[#344128]/20'
          }`}
        >
          📋 My Active Plans
        </button>
        <button
          onClick={() => setViewMode('analytics')}
          className={`px-4 py-2 rounded-lg transition-colors ${
            viewMode === 'analytics'
              ? 'bg-[#344128] text-white'
              : 'bg-[#344128]/10 text-[#344128] hover:bg-[#344128]/20'
          }`}
        >
          📊 Plan Analytics
        </button>
      </div>

      {/* Create New Plan View */}
      {viewMode === 'create' && (
        <>
          {planCreated && (
            <div className="mb-6 space-y-4">
            <div className="bg-[#344128]/10 border border-[#344128]/20 rounded-lg p-4">
              <p className="text-[#344128] font-semibold flex items-center gap-2">
                  <CheckCircle className="w-5 h-5" />
                  🎉 Your crop plan has been created successfully!
                </p>
              </div>

              <div className="bg-[#344128]/10 border border-[#344128]/20 rounded-lg p-4">
                <h3 className="font-semibold text-[#344128] mb-3">💡 Suggested Next Steps</h3>
                <p className="text-sm text-[#344128]/60 mb-3">Click on any question below to get expert guidance in the chat:</p>
                
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {suggestions.map((question, idx) => (
                    <button
                      key={idx}
                      onClick={() => onAskQuestion(question)}
                      className="text-left px-3 py-2 bg-white border border-[#344128]/20 rounded-lg hover:bg-[#344128]/10 transition-colors text-sm"
                    >
                      ❓ {question}
                    </button>
                  ))}
                </div>
              </div>

              <button
                onClick={() => setPlanCreated(false)}
                className="w-full px-4 py-2 bg-[#344128] text-white rounded-lg hover:bg-[#344128]/80 transition-colors"
              >
                ✅ Continue Planning
              </button>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-6">
            {/* Basic Info */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-[#344128] mb-2">
                  📱 Phone Number (with country code) *
                </label>
                <input
                  type="text"
                  name="userPhone"
                  value={formData.userPhone}
                  onChange={handleChange}
                  placeholder="+91XXXXXXXXXX"
                  required
                  className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-[#344128] mb-2">
                  📍 District *
                </label>
                <select
                  name="district"
                  value={formData.district}
                  onChange={handleChange}
                  className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
                >
                  {KERALA_DISTRICTS.map(dist => (
                    <option key={dist} value={dist}>{dist}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-[#344128] mb-2">
                  🌾 Crop Type *
                </label>
                <select
                  name="cropType"
                  value={formData.cropType}
                  onChange={handleChange}
                  className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
                >
                  <option>Paddy-I (Kharif)</option>
                  <option>Paddy-II (Rabi)</option>
                  <option>Coconut</option>
                  <option>Black Pepper</option>
                  <option>Banana</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-[#344128] mb-2">
                  🌱 Variety (optional)
                </label>
                <input
                  type="text"
                  name="variety"
                  value={formData.variety}
                  onChange={handleChange}
                  placeholder="e.g., Jaya, Basmati"
                  className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-[#344128] mb-2">
                  📏 Land Area
                </label>
                <div className="flex gap-2">
                  <input
                    type="number"
                    name="areaValue"
                    value={formData.areaValue}
                    onChange={handleChange}
                    min="0.1"
                    step="0.1"
                    className="flex-1 px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
                  />
                  <select
                    name="areaUnit"
                    value={formData.areaUnit}
                    onChange={handleChange}
                    className="w-32 px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
                  >
                    <option value="hectares">hectares</option>
                    <option value="acres">acres</option>
                    <option value="square_meters">sq meters</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-[#344128] mb-2">
                  📅 Planting/Start Date *
                </label>
                <input
                  type="date"
                  name="plantingDate"
                  value={formData.plantingDate}
                  onChange={handleChange}
                  required
                  className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-[#344128] mb-2">
                  🔄 Current Stage *
                </label>
                <input
                  type="text"
                  name="currentStage"
                  value={formData.currentStage}
                  onChange={handleChange}
                  placeholder="e.g., Land Preparation, Sowing"
                  required
                  className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-[#344128] mb-2">
                  📆 Last Activity Date *
                </label>
                <input
                  type="date"
                  name="lastActivityDate"
                  value={formData.lastActivityDate}
                  onChange={handleChange}
                  required
                  className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
                />
              </div>
            </div>

            <hr className="border-[#344128]/20" />

            {/* Notification Preferences */}
            <div>
              <h3 className="text-lg font-semibold text-[#344128] mb-4 flex items-center gap-2">
                <Bell className="w-5 h-5 text-[#344128]" />
                🔔 Notification Preferences
              </h3>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      name="enableNotifications"
                      checked={formData.enableNotifications}
                      onChange={handleChange}
                      className="w-4 h-4 text-[#344128] rounded focus:ring-[#344128]"
                    />
                    <span className="text-sm text-[#344128]">Enable SMS Notifications</span>
                  </label>

                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      name="sendOnDay"
                      checked={formData.sendOnDay}
                      onChange={handleChange}
                      className="w-4 h-4 text-[#344128] rounded focus:ring-[#344128]"
                    />
                    <span className="text-sm text-[#344128]">Send notification on activity day</span>
                  </label>

                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      name="reminder3Day"
                      checked={formData.reminder3Day}
                      onChange={handleChange}
                      className="w-4 h-4 text-[#344128] rounded focus:ring-[#344128]"
                    />
                    <span className="text-sm text-[#344128]">3 days before reminder</span>
                  </label>

                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      name="reminder1Day"
                      checked={formData.reminder1Day}
                      onChange={handleChange}
                      className="w-4 h-4 text-[#344128] rounded focus:ring-[#344128]"
                    />
                    <span className="text-sm text-[#344128]">1 day before reminder</span>
                  </label>
                </div>

                <div className="space-y-3">
                  <div>
                    <label className="block text-sm font-medium text-[#344128] mb-2">
                      ⏰ Notification Time
                    </label>
                    <input
                      type="time"
                      name="notificationTime"
                      value={formData.notificationTime}
                      onChange={handleChange}
                      className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-[#344128] mb-2">
                      🌐 Notification Language
                    </label>
                    <select
                      name="notificationLanguage"
                      value={formData.notificationLanguage}
                      onChange={handleChange}
                      className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
                    >
                      <option value="en">English</option>
                      <option value="ml">Malayalam</option>
                      <option value="hi">Hindi</option>
                    </select>
                  </div>
                </div>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full px-6 py-3 bg-[#344128] text-white rounded-lg hover:bg-[#344128]/80 disabled:opacity-50 transition-colors flex items-center justify-center gap-2 text-lg font-semibold"
            >
              {loading ? (
                <>
                  <Loader2 className="w-5 h-5 animate-spin" />
                  Generating Plan...
                </>
              ) : (
                '✨ Generate Crop Plan'
              )}
            </button>
          </form>
        </>
      )}

      {/* My Active Plans View */}
      {viewMode === 'plans' && (
        <div className="text-center py-12">
          <Clock className="w-16 h-16 text-[#344128]/20 mx-auto mb-4" />
          <p className="text-[#344128]/70">Your active crop plans will appear here</p>
        </div>
      )}

      {/* Analytics View */}
      {viewMode === 'analytics' && (
        <div className="text-center py-12">
          <Sprout className="w-16 h-16 text-[#344128]/20 mx-auto mb-4" />
          <p className="text-[#344128]/70">Plan analytics and insights will be shown here</p>
        </div>
      )}
    </div>
  );
};

export default CropPlannerTab;

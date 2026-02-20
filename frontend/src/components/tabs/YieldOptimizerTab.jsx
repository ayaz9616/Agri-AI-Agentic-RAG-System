import { useState, useRef } from 'react';
import { TrendingUp, Upload, MapPin, Loader2, Camera, Sparkles } from 'lucide-react';
import toast from 'react-hot-toast';
import { pythonAPI_endpoints } from '../../services/api';

const KERALA_DISTRICTS = [
  "Thiruvananthapuram", "Kollam", "Pathanamthitta", "Alappuzha",
  "Kottayam", "Idukki", "Ernakulam", "Thrissur", "Palakkad",
  "Malappuram", "Kozhikode", "Wayanad", "Kannur", "Kasaragod"
];

const KERALA_CROPS = [
  "Rice (Paddy)", "Coconut", "Banana", "Rubber", "Tea", "Coffee",
  "Black Pepper", "Cardamom", "Cassava (Tapioca)", "Sweet Potato",
  "Arecanut", "Cashew", "Ginger", "Turmeric", "Pineapple",
  "Jackfruit", "Mango", "Vegetables (Mixed)", "Sugarcane", "Maize",
  "Wheat", "Cotton", "Soybean", "Groundnut"
];

const KERALA_SOIL_MAP = {
  "Thiruvananthapuram": "Laterite", "Kollam": "Laterite", "Pathanamthitta": "Laterite",
  "Alappuzha": "Alluvial", "Kottayam": "Laterite", "Idukki": "Red Soil",
  "Ernakulam": "Alluvial", "Thrissur": "Laterite", "Palakkad": "Loamy",
  "Malappuram": "Laterite", "Kozhikode": "Laterite", "Wayanad": "Red Soil",
  "Kannur": "Laterite", "Kasaragod": "Laterite"
};

const SOIL_TYPES = ["Loamy", "Sandy Loam", "Clay", "Laterite", "Red Soil", "Black Soil", "Alluvial"];

const YieldOptimizerTab = () => {
  const [formData, setFormData] = useState({
    crop: KERALA_CROPS[0],
    currentYield: 15.0,
    area: 2.0,
    season: "Kharif (Jun–Nov)",
    district: KERALA_DISTRICTS[0],
    soilType: "Loamy",
    irrigation: "Rainfed",
    fertilizers: "Urea, DAP"
  });

  const [soilOption, setSoilOption] = useState("manual");
  const [soilImage, setSoilImage] = useState(null);
  const [soilImagePreview, setSoilImagePreview] = useState(null);
  const [soilDetectionResult, setSoilDetectionResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [detectingsoil, setDetectingSoil] = useState(false);
  const [report, setReport] = useState(null);
  const [expandedRec, setExpandedRec] = useState([0, 1, 2]);
  const fileInputRef = useRef(null);

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
  };

  const handleSoilImageUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setSoilImage(file);
    setSoilImagePreview(URL.createObjectURL(file));
    
    setDetectingSoil(true);
    try {
      const formDataImg = new FormData();
      formDataImg.append('image', file);
      
      const response = await pythonAPI_endpoints.detectSoil(formDataImg);
      
      setSoilDetectionResult(response.data);
      setFormData(prev => ({ ...prev, soilType: response.data.soilType }));
      toast.success('Soil type detected successfully!');
    } catch (error) {
      console.error('Soil detection error:', error);
      toast.error('Failed to detect soil type. Using default.');
    } finally {
      setDetectingSoil(false);
    }
  };

  const handleAutoDetect = () => {
    const detectedSoil = KERALA_SOIL_MAP[formData.district] || "Loamy";
    setFormData(prev => ({ ...prev, soilType: detectedSoil }));
    toast.success(`Auto-detected: ${detectedSoil} soil for ${formData.district}`);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      const payload = {
        crop_name: formData.crop,
        current_yield: parseFloat(formData.currentYield),
        area_acres: parseFloat(formData.area),
        state: "Kerala",
        district: formData.district,
        soil_type: formData.soilType,
        irrigation_type: formData.irrigation,
        fertilizers_used: formData.fertilizers,
        season: formData.season,
        user_id: "guest"
      };

      const response = await pythonAPI_endpoints.getYieldOptimization(payload);
      setReport(response.data);
      toast.success('Optimization report generated successfully!');

    } catch (error) {
      console.error('Yield optimizer error:', error);
      const errorMsg = error.response?.data?.detail || error.message;
      toast.error('Failed to generate report: ' + errorMsg);
    } finally {
      setLoading(false);
    }
  };

  const toggleRecommendation = (index) => {
    setExpandedRec(prev => 
      prev.includes(index) 
        ? prev.filter(i => i !== index)
        : [...prev, index]
    );
  };

  const getPriorityColor = (priority) => {
    switch (priority) {
      case 'High': return 'text-red-600 bg-red-50';
      case 'Medium': return 'text-amber-600 bg-amber-50';
      case 'Low': return 'text-green-600 bg-green-50';
      default: return 'text-[#344128]/60 bg-[#344128]/10';
    }
  };

  const getCategoryIcon = (category) => {
    const icons = {
      "Seeds": "🌱",
      "Fertilizer": "🧪",
      "Irrigation": "💧",
      "Pest Management": "🐛",
      "Timing": "📅",
      "Other": "📌"
    };
    return icons[category] || "📌";
  };

  return (
    <div className="p-6">
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-[#344128] flex items-center gap-2">
          <Sparkles className="w-7 h-7 text-[#344128]" />
          Yield Optimizer
        </h2>
        <p className="text-[#344128]/60 mt-2">
          Get a personalized yield improvement plan based on your farm details.
        </p>
      </div>

      {/* Soil Type Selection */}
      <div className="bg-white border border-[#344128]/20 rounded-lg p-6 mb-6">
        <h3 className="text-xl font-semibold text-[#344128] mb-4">🪱 Soil Type</h3>
        
        <div className="mb-4">
          <label className="block text-sm font-medium text-[#344128] mb-2">
            How would you like to provide soil information?
          </label>
          <div className="flex gap-3 flex-wrap">
            <button
              type="button"
              onClick={() => setSoilOption('manual')}
              className={`px-4 py-2 rounded-lg transition-colors ${
                soilOption === 'manual' 
                  ? 'bg-[#344128] text-[#E6D7B7]' 
                  : 'bg-[#344128]/10 text-[#344128] hover:bg-[#344128]/20'
              }`}
            >
              I know my soil type
            </button>
            <button
              type="button"
              onClick={() => setSoilOption('image')}
              className={`px-4 py-2 rounded-lg transition-colors flex items-center gap-2 ${
                soilOption === 'image' 
                  ? 'bg-[#344128] text-[#E6D7B7]' 
                  : 'bg-[#344128]/10 text-[#344128] hover:bg-[#344128]/20'
              }`}
            >
              <Camera className="w-4 h-4" />
              Upload soil photo (AI Detection)
            </button>
            <button
              type="button"
              onClick={() => {
                setSoilOption('auto');
                handleAutoDetect();
              }}
              className={`px-4 py-2 rounded-lg transition-colors flex items-center gap-2 ${
                soilOption === 'auto' 
                  ? 'bg-[#344128] text-[#E6D7B7]' 
                  : 'bg-[#344128]/10 text-[#344128] hover:bg-[#344128]/20'
              }`}
            >
              <MapPin className="w-4 h-4" />
              Auto-detect from district
            </button>
          </div>
        </div>

        {soilOption === 'manual' && (
          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">Select Soil Type</label>
            <select
              name="soilType"
              value={formData.soilType}
              onChange={handleInputChange}
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
            >
              {SOIL_TYPES.map(type => (
                <option key={type} value={type}>{type}</option>
              ))}
            </select>
          </div>
        )}

        {soilOption === 'image' && (
          <div>
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleSoilImageUpload}
              accept="image/jpeg,image/png,image/jpg"
              className="hidden"
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={detectingsoil}
              className="px-4 py-2 bg-[#344128] text-white rounded-lg hover:bg-[#344128]/80 disabled:opacity-50 flex items-center gap-2"
            >
              {detectingsoil ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Detecting...
                </>
              ) : (
                <>
                  <Upload className="w-4 h-4" />
                  Upload Soil Photo
                </>
              )}
            </button>
            
            {soilImagePreview && (
              <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <img src={soilImagePreview} alt="Soil" className="w-full rounded-lg shadow-md" />
                </div>
                {soilDetectionResult && (
                  <div className="bg-[#344128]/10 border border-[#344128]/20 p-4 rounded-lg">
                    <p className="font-semibold text-[#344128]">
                      ✅ Detected: {soilDetectionResult.soilType}
                    </p>
                    <p className="text-sm text-[#344128]/70 mt-2">
                      Confidence: {soilDetectionResult.confidence}
                    </p>
                    <p className="text-sm text-[#344128]/60 mt-2">
                      {soilDetectionResult.reason}
                    </p>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {soilOption === 'auto' && (
          <div className="bg-[#344128]/10 border border-[#344128]/20 p-4 rounded-lg">
            <p className="text-[#344128]">
              ✅ Estimated soil for <strong>{formData.district}</strong>: <strong>{formData.soilType}</strong>
            </p>
            <p className="text-sm text-[#344128]/60 mt-2">
              Based on Kerala district soil profiles. Upload a photo for higher accuracy.
            </p>
          </div>
        )}

        <div className="mt-4 p-3 bg-[#344128]/10 border border-[#344128]/20 rounded-lg">
          <p className="text-sm font-medium text-[#344128]">
            🪱 Soil type for analysis: <span className="font-bold">{formData.soilType}</span>
          </p>
        </div>
      </div>

      {/* Farm Details Form */}
      <form onSubmit={handleSubmit} className="bg-white border border-[#344128]/20 rounded-lg p-6 mb-6">
        <h3 className="text-xl font-semibold text-[#344128] mb-4">📋 Your Farm Details</h3>
        
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              🌾 Crop
            </label>
            <select
              name="crop"
              value={formData.crop}
              onChange={handleInputChange}
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
              required
            >
              {KERALA_CROPS.map(crop => (
                <option key={crop} value={crop}>{crop}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              📍 District
            </label>
            <select
              name="district"
              value={formData.district}
              onChange={handleInputChange}
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
              required
            >
              {KERALA_DISTRICTS.map(district => (
                <option key={district} value={district}>{district}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              📦 Current Yield (quintals/acre)
            </label>
            <input
              type="number"
              name="currentYield"
              value={formData.currentYield}
              onChange={handleInputChange}
              min="0.1"
              max="500"
              step="0.5"
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              🌍 Farm Area (acres)
            </label>
            <input
              type="number"
              name="area"
              value={formData.area}
              onChange={handleInputChange}
              min="0.1"
              max="1000"
              step="0.5"
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              🌤️ Season
            </label>
            <select
              name="season"
              value={formData.season}
              onChange={handleInputChange}
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
              required
            >
              <option value="Kharif (Jun–Nov)">Kharif (Jun–Nov)</option>
              <option value="Rabi (Nov–Apr)">Rabi (Nov–Apr)</option>
              <option value="Zaid (Apr–Jun)">Zaid (Apr–Jun)</option>
              <option value="Year-round">Year-round</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              💧 Irrigation Type
            </label>
            <select
              name="irrigation"
              value={formData.irrigation}
              onChange={handleInputChange}
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
              required
            >
              <option value="Rainfed">Rainfed</option>
              <option value="Drip Irrigation">Drip Irrigation</option>
              <option value="Flood Irrigation">Flood Irrigation</option>
              <option value="Sprinkler">Sprinkler</option>
              <option value="Canal">Canal</option>
              <option value="Well/Borewell">Well/Borewell</option>
            </select>
          </div>

          <div className="md:col-span-2">
            <label className="block text-sm font-medium text-[#344128] mb-2">
              🧪 Fertilizers Currently Used
            </label>
            <input
              type="text"
              name="fertilizers"
              value={formData.fertilizers}
              onChange={handleInputChange}
              placeholder="e.g. Urea, DAP, Potash, Organic manure"
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
              required
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="mt-6 w-full bg-[#344128] text-white py-3 px-6 rounded-lg font-semibold hover:bg-[#344128]/80 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <Loader2 className="w-5 h-5 animate-spin" />
              Analyzing...
            </>
          ) : (
            '🚀 Get Optimization Plan'
          )}
        </button>
      </form>

      {/* Optimization Report */}
      {report && report.report && (
        <div className="bg-white border border-[#344128]/20 rounded-lg p-6 mb-6">
          <h2 className="text-2xl font-bold text-[#344128] mb-6">
            📊 Yield Optimization Report — {report.crop}
          </h2>

          {/* Metrics */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
            <div className="bg-[#344128]/10 border border-[#344128]/20 p-4 rounded-lg">
              <p className="text-sm text-[#344128]/60 mb-1">Current Yield</p>
              <p className="text-2xl font-bold text-[#344128]">
                {formData.currentYield} q/acre
              </p>
            </div>
            <div className="bg-green-50 border border-green-200 p-4 rounded-lg">
              <p className="text-sm text-green-600 mb-1">Target Yield</p>
              <p className="text-2xl font-bold text-green-800">
                {report.report.target_yield_min}–{report.report.target_yield_max} q/acre
              </p>
              <p className="text-sm text-green-600">+{report.report.yield_gap_percent}%</p>
            </div>
            <div className="bg-purple-50 border border-purple-200 p-4 rounded-lg">
              <p className="text-sm text-purple-600 mb-1">Revenue/Acre Now</p>
              <p className="text-2xl font-bold text-purple-800">
                ₹{report.report.financial_impact?.current_revenue_per_acre?.toLocaleString() || 0}
              </p>
            </div>
            <div className="bg-amber-50 border border-amber-200 p-4 rounded-lg">
              <p className="text-sm text-amber-600 mb-1">Expected Revenue/Acre</p>
              <p className="text-2xl font-bold text-amber-800">
                ₹{report.report.financial_impact?.expected_revenue_per_acre?.toLocaleString() || 0}
              </p>
              <p className="text-sm text-green-600">
                +₹{report.report.financial_impact?.net_gain_per_acre?.toLocaleString() || 0}
              </p>
            </div>
          </div>

          {/* Recommendations */}
          {report.report.recommendations && report.report.recommendations.length > 0 && (
            <div className="mb-8">
              <h3 className="text-xl font-semibold text-[#344128] mb-4">📌 Top Recommendations</h3>
              {report.report.recommendations.map((rec, index) => (
                <div key={index} className="mb-4 border border-[#344128]/20 rounded-lg overflow-hidden">
                  <button
                    type="button"
                    onClick={() => toggleRecommendation(index)}
                    className="w-full px-4 py-3 bg-[#344128]/10 hover:bg-[#344128]/20 text-left flex items-center justify-between transition-colors"
                  >
                    <span className="flex items-center gap-2 flex-1 flex-wrap">
                      <span>{getCategoryIcon(rec.category)}</span>
                      <span className="font-medium text-[#344128]">{index + 1}. {rec.title}</span>
                      <span className={`px-2 py-1 rounded text-xs ${getPriorityColor(rec.priority)}`}>
                        {rec.priority} Priority
                      </span>
                      <span className="text-sm text-green-600">+{rec.expected_yield_gain_percent}% yield</span>
                      <span className="text-sm text-[#344128]/60">
                        💸 ₹{rec.cost_inr_min?.toLocaleString()} – ₹{rec.cost_inr_max?.toLocaleString()} {rec.cost_unit}
                      </span>
                    </span>
                    <span className="text-[#344128]">{expandedRec.includes(index) ? '−' : '+'}</span>
                  </button>
                  
                  {expandedRec.includes(index) && (
                    <div className="p-4 bg-white grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div>
                        <p className="text-sm text-[#344128] mb-2"><strong>Category:</strong> {rec.category}</p>
                        <p className="text-sm text-[#344128] mb-2"><strong>Current Practice:</strong> {rec.current_practice}</p>
                        <p className="text-sm text-[#344128] mb-2"><strong>Cost Level:</strong> {rec.cost_estimate}</p>
                        {rec.cost_inr_min && rec.cost_inr_max && (
                          <p className="text-sm text-[#344128] mb-2">
                            <strong>Estimated Cost:</strong> ₹{rec.cost_inr_min.toLocaleString()} – ₹{rec.cost_inr_max.toLocaleString()} <em>{rec.cost_unit}</em>
                          </p>
                        )}
                        {rec.cost_breakup && (
                          <p className="text-xs text-[#344128]/60">💡 {rec.cost_breakup}</p>
                        )}
                      </div>
                      <div>
                        <p className="text-sm font-semibold text-[#344128] mb-2">Recommended Action:</p>
                        <div className="bg-[#344128]/10 border border-[#344128]/20 p-3 rounded mb-3">
                          <p className="text-sm text-[#344128]">{rec.recommended_action}</p>
                        </div>
                        {rec.implementation_steps && rec.implementation_steps.length > 0 && (
                          <>
                            <p className="text-sm font-semibold text-[#344128] mb-2">Steps:</p>
                            <ol className="list-decimal list-inside text-sm text-[#344128] space-y-1">
                              {rec.implementation_steps.map((step, idx) => (
                                <li key={idx}>{step}</li>
                              ))}
                            </ol>
                          </>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              ))}

              {/* Total Investment Summary */}
              {report.report.recommendations.some(r => r.cost_inr_min) && (
                <div className="mt-6 bg-amber-50 border border-amber-200 p-6 rounded-lg">
                  <h4 className="text-lg font-semibold text-[#344128] mb-4">💸 Total Investment Required for All Recommendations</h4>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div>
                      <p className="text-sm text-[#344128]/60 mb-1">Min Investment (full farm)</p>
                      <p className="text-xl font-bold text-[#344128]">
                        ₹{(report.report.recommendations.reduce((sum, r) => sum + (r.cost_inr_min || 0), 0) * formData.area).toLocaleString()}
                      </p>
                      <p className="text-xs text-[#344128]/60">
                        ₹{report.report.recommendations.reduce((sum, r) => sum + (r.cost_inr_min || 0), 0).toLocaleString()}/acre
                      </p>
                    </div>
                    <div>
                      <p className="text-sm text-[#344128]/60 mb-1">Max Investment (full farm)</p>
                      <p className="text-xl font-bold text-[#344128]">
                        ₹{(report.report.recommendations.reduce((sum, r) => sum + (r.cost_inr_max || 0), 0) * formData.area).toLocaleString()}
                      </p>
                      <p className="text-xs text-[#344128]/60">
                        ₹{report.report.recommendations.reduce((sum, r) => sum + (r.cost_inr_max || 0), 0).toLocaleString()}/acre
                      </p>
                    </div>
                    {report.report.financial_impact?.roi_percent && (
                      <div>
                        <p className="text-sm text-[#344128]/60 mb-1">Expected ROI</p>
                        <p className="text-xl font-bold text-green-800">
                          {report.report.financial_impact.roi_percent.toFixed(0)}%
                        </p>
                        <p className="text-xs text-[#344128]/60">on total investment</p>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Quick Wins and Best Varieties */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
            {report.report.quick_wins && report.report.quick_wins.length > 0 && (
              <div>
                <h3 className="text-lg font-semibold text-[#344128] mb-3">⚡ Quick Wins</h3>
                {report.report.quick_wins.map((win, idx) => (
                  <div key={idx} className="bg-green-50 border border-green-200 p-3 rounded mb-2">
                    <p className="text-sm text-green-800">✔ {win}</p>
                  </div>
                ))}
              </div>
            )}

            {report.report.best_varieties && report.report.best_varieties.length > 0 && (
              <div>
                <h3 className="text-lg font-semibold text-[#344128] mb-3">🌾 Recommended Varieties</h3>
                <ul className="space-y-2">
                  {report.report.best_varieties.map((variety, idx) => (
                    <li key={idx} className="text-sm text-[#344128]">- <strong>{variety}</strong></li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {/* Government Schemes */}
          {report.report.government_schemes && report.report.government_schemes.length > 0 && (
            <div className="mb-8">
              <h3 className="text-lg font-semibold text-[#344128] mb-3">🏛️ Applicable Government Schemes</h3>
              <div className="space-y-2">
                {report.report.government_schemes.map((scheme, idx) => (
                  <div key={idx} className="bg-[#344128]/10 border border-[#344128]/20 p-3 rounded flex items-center justify-between">
                    <span className="text-sm text-[#344128]">📜 {scheme}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Financial Summary */}
          {report.report.financial_impact && (
            <div className="bg-gradient-to-r from-green-50 to-blue-50 border border-[#344128]/20 p-6 rounded-lg">
              <h3 className="text-lg font-semibold text-[#344128] mb-4">💰 Financial Impact Summary</h3>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div>
                  <p className="text-sm text-[#344128]/60 mb-1">Current Total Revenue</p>
                  <p className="text-xl font-bold text-[#344128]">
                    ₹{((report.report.financial_impact.current_revenue_per_acre || 0) * formData.area).toLocaleString()}
                  </p>
                </div>
                <div>
                  <p className="text-sm text-[#344128]/60 mb-1">Expected Total Revenue</p>
                  <p className="text-xl font-bold text-blue-800">
                    ₹{((report.report.financial_impact.expected_revenue_per_acre || 0) * formData.area).toLocaleString()}
                  </p>
                </div>
                <div>
                  <p className="text-sm text-[#344128]/60 mb-1">Total Net Gain 🎯</p>
                  <p className="text-xl font-bold text-green-800">
                    ₹{(report.report.financial_impact.total_gain_for_farm || (report.report.financial_impact.net_gain_per_acre * formData.area)).toLocaleString()}
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default YieldOptimizerTab;

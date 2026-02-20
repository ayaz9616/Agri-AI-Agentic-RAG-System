import { useState } from 'react';
import { Sprout, Cloud, MessageSquare, Loader2, ImageIcon } from 'lucide-react';
import axios from 'axios';
import toast from 'react-hot-toast';
import { pythonAPI_endpoints } from '../../services/api';

const KERALA_DISTRICTS = [
  "Thiruvananthapuram", "Kollam", "Pathanamthitta", "Alappuzha",
  "Kottayam", "Idukki", "Ernakulam", "Thrissur", "Palakkad",
  "Malappuram", "Kozhikode", "Wayanad", "Kannur", "Kasaragod"
];

const KERALA_DISTRICT_COORDS = {
  "Thiruvananthapuram": [8.5241, 76.9366],
  "Kollam": [8.8932, 76.6141],
  "Pathanamthitta": [9.2648, 76.7870],
  "Alappuzha": [9.4981, 76.3388],
  "Kottayam": [9.5916, 76.5222],
  "Idukki": [9.9186, 77.1025],
  "Ernakulam": [9.9816, 76.2999],
  "Thrissur": [10.5276, 76.2144],
  "Palakkad": [10.7867, 76.6548],
  "Malappuram": [11.0510, 76.0711],
  "Kozhikode": [11.2588, 75.7804],
  "Wayanad": [11.6854, 76.1320],
  "Kannur": [11.8745, 75.3704],
  "Kasaragod": [12.4996, 74.9869]
};

const CropRecommenderTab = ({ onAskAboutCrop }) => {
  const [formData, setFormData] = useState({
    n: 90,
    p: 45,
    k: 45,
    ph: 6.5,
    temperature: 25.5,
    humidity: 75.0,
    rainfall: 200.0
  });
  const [district, setDistrict] = useState('Thiruvananthapuram');
  const [loading, setLoading] = useState(false);
  const [fetchingWeather, setFetchingWeather] = useState(false);
  const [ocrProcessing, setOcrProcessing] = useState(false);
  const [recommendedCrop, setRecommendedCrop] = useState(null);
  const [soilCardImage, setSoilCardImage] = useState(null);
  const [showOcr, setShowOcr] = useState(false);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: parseFloat(value) || 0
    }));
  };

  const fetchWeatherData = async () => {
    const apiKey = import.meta.env.VITE_OPENWEATHER_API_KEY;
    
    if (!apiKey || apiKey === 'your_openweather_api_key_here') {
      toast.error('OpenWeather API key not configured');
      return;
    }

    setFetchingWeather(true);
    try {
      const coords = KERALA_DISTRICT_COORDS[district];
      const response = await axios.get(
        `https://api.openweathermap.org/data/2.5/forecast?lat=${coords[0]}&lon=${coords[1]}&appid=${apiKey}&units=metric`
      );

      const forecast = response.data.list.slice(0, 8);
      const current = forecast[0];
      
      let totalRainfall = 0;
      forecast.forEach(period => {
        totalRainfall += period.rain?.['3h'] || 0;
      });

      setFormData(prev => ({
        ...prev,
        temperature: Math.round(current.main.temp * 10) / 10,
        humidity: Math.round(current.main.humidity * 10) / 10,
        rainfall: Math.round(totalRainfall * 10) / 10
      }));

      toast.success('Weather data fetched successfully!');
    } catch (error) {
      console.error('Weather fetch error:', error);
      toast.error('Failed to fetch weather data');
    } finally {
      setFetchingWeather(false);
    }
  };

  const predictCrop = async () => {
    setLoading(true);
    try {
      const response = await pythonAPI_endpoints.predictCrop(formData);
      setRecommendedCrop(response.data.prediction);
      toast.success(`Recommended crop: ${response.data.prediction}`);
    } catch (error) {
      console.error('Prediction error:', error);
      toast.error('Failed to predict crop: ' + (error.response?.data?.detail || error.message));
    } finally {
      setLoading(false);
    }
  };

  const handleAskAboutCrop = () => {
    if (recommendedCrop) {
      const question = `The model recommended I grow '${recommendedCrop}'. Can you give me a guide on how to cultivate it in Kerala?`;
      onAskAboutCrop(question);
    }
  };

  const handleSoilCardUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) return;

    setSoilCardImage({
      file,
      preview: URL.createObjectURL(file)
    });
  };

  const extractSoilDataFromCard = async () => {
    if (!soilCardImage) {
      toast.error('Please select a soil health card image');
      return;
    }

    setOcrProcessing(true);
    try {
      const formData = new FormData();
      formData.append('file', soilCardImage.file);

      // Call Python API for OCR extraction
      const response = await axios.post(
        'http://127.0.0.1:8000/extract-soil-card',
        formData,
        { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 30000 }
      );

      const extractedData = response.data;
      if (extractedData.nitrogen !== null) {
        setFormData(prev => ({ ...prev, n: extractedData.nitrogen }));
        toast.success(`✓ Nitrogen: ${extractedData.nitrogen}% extracted`);
      }
      if (extractedData.phosphorus !== null) {
        setFormData(prev => ({ ...prev, p: extractedData.phosphorus }));
        toast.success(`✓ Phosphorus: ${extractedData.phosphorus}% extracted`);
      }
      if (extractedData.potassium !== null) {
        setFormData(prev => ({ ...prev, k: extractedData.potassium }));
        toast.success(`✓ Potassium: ${extractedData.potassium}% extracted`);
      }
      if (extractedData.ph !== null) {
        setFormData(prev => ({ ...prev, ph: extractedData.ph }));
        toast.success(`✓ pH: ${extractedData.ph} extracted`);
      }
      setShowOcr(false);
    } catch (error) {
      console.error('OCR error:', error);
      toast.error('Failed to extract data: ' + (error.response?.data?.detail || error.message));
    } finally {
      setOcrProcessing(false);
    }
  };

  return (
    <div className="p-6">
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-[#344128] flex items-center gap-2">
          <Sprout className="w-7 h-7 text-[#344128]" />
          Find the Best Crop for Your Land
        </h2>
        <p className="text-[#344128]/60 mt-2">Enter your soil and environmental conditions below to get a crop recommendation.</p>
      </div>

      {/* Weather Fetch Button */}
      <div className="mb-6">
        <button
          onClick={fetchWeatherData}
          disabled={fetchingWeather}
          className="w-full px-4 py-3 bg-[#344128] text-white rounded-lg hover:bg-[#344128]/80 disabled:opacity-50 transition-colors flex items-center justify-center gap-2"
        >
          {fetchingWeather ? (
            <>
              <Loader2 className="w-5 h-5 animate-spin" />
              Fetching Weather...
            </>
          ) : (
            <>
              <Cloud className="w-5 h-5" />
              Fetch Live Weather Data for {district}
            </>
          )}
        </button>
      </div>

      <hr className="mb-6 border-[#344128]/20" />

      {/* Soil Health Card OCR Section */}
      <div className="mb-6 p-4 bg-[#344128]/10 rounded-lg border border-[#344128]/20">
        <button
          onClick={() => setShowOcr(!showOcr)}
          className="w-full px-4 py-2 text-left font-semibold text-[#344128] hover:bg-[#344128]/10 rounded transition-colors flex items-center gap-2"
        >
          <ImageIcon className="w-5 h-5" />
          📄 Option 1: Upload Soil Health Card (OCR Extraction)
        </button>

        {showOcr && (
          <div className="mt-4 space-y-3">
            <label className="block">
              <input
                type="file"
                accept="image/*"
                onChange={handleSoilCardUpload}
                className="hidden"
              />
              <div className="border-2 border-dashed border-[#344128]/20 rounded-lg p-6 hover:border-[#344128] transition-colors cursor-pointer bg-white">
                <div className="text-center">
                  <p className="text-sm text-[#344128]/60">Click to upload soil health card image</p>
                  <p className="text-xs text-[#344128]/70 mt-1">JPG, PNG (max 5MB)</p>
                </div>
              </div>
            </label>

            {soilCardImage && (
              <div className="space-y-3">
                <img src={soilCardImage.preview} alt="Soil card" className="w-full h-auto rounded-lg border border-[#344128]/20" />
                <button
                  onClick={extractSoilDataFromCard}
                  disabled={ocrProcessing}
                  className="w-full px-4 py-2 bg-[#344128] text-white rounded-lg hover:bg-[#344128]/80 disabled:opacity-50 transition-colors flex items-center justify-center gap-2"
                >
                  {ocrProcessing ? (
                    <>
                      <Loader2 className="w-5 h-5 animate-spin" />
                      Extracting...
                    </>
                  ) : (
                    <>
                      🔍 Extract Data from Card
                    </>
                  )}
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      <div className="mb-6 text-center ">
        <p className="text-sm text-[#344128]/60 font-semibold">OR</p>
      </div>

      {/* Input Form */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left Column */}
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              District
            </label>
            <select
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
            >
              {KERALA_DISTRICTS.map(dist => (
                <option key={dist} value={dist}>{dist}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              Nitrogen (N) Ratio in Soil (kg/ha)
            </label>
            <input
              type="number"
              name="n"
              value={formData.n}
              onChange={handleChange}
              min="0"
              max="150"
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              Phosphorous (P) Ratio in Soil (kg/ha)
            </label>
            <input
              type="number"
              name="p"
              value={formData.p}
              onChange={handleChange}
              min="0"
              max="150"
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              Potassium (K) Ratio in Soil (kg/ha)
            </label>
            <input
              type="number"
              name="k"
              value={formData.k}
              onChange={handleChange}
              min="0"
              max="210"
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              Soil pH Value (0-14)
            </label>
            <input
              type="number"
              name="ph"
              value={formData.ph}
              onChange={handleChange}
              min="0"
              max="14"
              step="0.1"
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
            />
          </div>
        </div>

        {/* Right Column */}
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              Temperature (°C): {formData.temperature}
            </label>
            <input
              type="range"
              name="temperature"
              value={formData.temperature}
              onChange={handleChange}
              min="0"
              max="50"
              step="0.1"
              className="w-full"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              Relative Humidity (%): {formData.humidity}
            </label>
            <input
              type="range"
              name="humidity"
              value={formData.humidity}
              onChange={handleChange}
              min="0"
              max="100"
              step="0.1"
              className="w-full"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              Seasonal Rainfall (mm)
            </label>
            <input
              type="number"
              name="rainfall"
              value={formData.rainfall}
              onChange={handleChange}
              min="0"
              max="400"
              step="0.1"
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
            />
            <p className="text-xs text-[#344128]/70 mt-1">Enter the average rainfall for the entire crop season in mm</p>
          </div>
        </div>
      </div>

      <hr className="my-6 border-[#344128]/20" />

      {/* Predict Button */}
      <button
        onClick={predictCrop}
        disabled={loading}
        className="w-full px-6 py-3 bg-[#344128] text-white rounded-lg hover:bg-[#344128]/80 disabled:opacity-50 transition-colors flex items-center justify-center gap-2 text-lg font-semibold"
      >
        {loading ? (
          <>
            <Loader2 className="w-5 h-5 animate-spin" />
            Predicting...
          </>
        ) : (
          <>
            🌾 Predict Best Crop
          </>
        )}
      </button>

      {/* Results */}
      {recommendedCrop && (
        <div className="mt-6 space-y-4">
          <div className="bg-[#344128]/10 border-2 border-[#344128] rounded-lg p-6 text-center">
            <h3 className="text-xl font-semibold text-[#344128] mb-2">
              The recommended crop for these conditions is:
            </h3>
            <p className="text-3xl font-bold text-[#344128] capitalize">{recommendedCrop}</p>
          </div>

          <button
            onClick={handleAskAboutCrop}
            className="w-full px-4 py-3 bg-[#344128] text-white rounded-lg hover:bg-[#344128]/80 transition-colors flex items-center justify-center gap-2"
          >
            <MessageSquare className="w-5 h-5" />
            💬 Ask about growing {recommendedCrop}
          </button>
        </div>
      )}
    </div>
  );
};

export default CropRecommenderTab;

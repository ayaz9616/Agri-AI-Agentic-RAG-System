import { useState } from 'react';
import { Sprout, Cloud, MessageSquare, Loader2 } from 'lucide-react';
import axios from 'axios';
import toast from 'react-hot-toast';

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
  const [recommendedCrop, setRecommendedCrop] = useState(null);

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
      const PYTHON_API = 'http://127.0.0.1:8000';
      const response = await axios.post(
        `${PYTHON_API}/api/predict-crop/`,
        formData,
        { timeout: 30000 }
      );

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

  return (
    <div className="p-6">
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-gray-800 flex items-center gap-2">
          <Sprout className="w-7 h-7 text-green-600" />
          Find the Best Crop for Your Land
        </h2>
        <p className="text-gray-600 mt-2">Enter your soil and environmental conditions below to get a crop recommendation.</p>
      </div>

      {/* Weather Fetch Button */}
      <div className="mb-6">
        <button
          onClick={fetchWeatherData}
          disabled={fetchingWeather}
          className="w-full px-4 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors flex items-center justify-center gap-2"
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

      <hr className="mb-6 border-gray-200" />

      {/* Input Form */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left Column */}
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              District
            </label>
            <select
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500"
            >
              {KERALA_DISTRICTS.map(dist => (
                <option key={dist} value={dist}>{dist}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Nitrogen (N) Ratio in Soil (kg/ha)
            </label>
            <input
              type="number"
              name="n"
              value={formData.n}
              onChange={handleChange}
              min="0"
              max="150"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Phosphorous (P) Ratio in Soil (kg/ha)
            </label>
            <input
              type="number"
              name="p"
              value={formData.p}
              onChange={handleChange}
              min="0"
              max="150"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Potassium (K) Ratio in Soil (kg/ha)
            </label>
            <input
              type="number"
              name="k"
              value={formData.k}
              onChange={handleChange}
              min="0"
              max="210"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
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
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500"
            />
          </div>
        </div>

        {/* Right Column */}
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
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
            <label className="block text-sm font-medium text-gray-700 mb-2">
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
            <label className="block text-sm font-medium text-gray-700 mb-2">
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
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500"
            />
            <p className="text-xs text-gray-500 mt-1">Enter the average rainfall for the entire crop season in mm</p>
          </div>
        </div>
      </div>

      <hr className="my-6 border-gray-200" />

      {/* Predict Button */}
      <button
        onClick={predictCrop}
        disabled={loading}
        className="w-full px-6 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 transition-colors flex items-center justify-center gap-2 text-lg font-semibold"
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
          <div className="bg-green-50 border-2 border-green-500 rounded-lg p-6 text-center">
            <h3 className="text-xl font-semibold text-gray-800 mb-2">
              The recommended crop for these conditions is:
            </h3>
            <p className="text-3xl font-bold text-green-700 capitalize">{recommendedCrop}</p>
          </div>

          <button
            onClick={handleAskAboutCrop}
            className="w-full px-4 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors flex items-center justify-center gap-2"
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

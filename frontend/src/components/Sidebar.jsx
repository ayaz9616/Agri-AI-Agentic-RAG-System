import { useState, useEffect } from 'react';
import { Cloud, CloudRain, Wind, Sun, AlertTriangle, MessageSquare } from 'lucide-react';
import axios from 'axios';

const KERALA_DISTRICTS = {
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

const SidebarComponent = ({ onThreadSelect, currentThreadId, onNewChat }) => {
  const [district, setDistrict] = useState('Thiruvananthapuram');
  const [weather, setWeather] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [threads, setThreads] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchWeather();
    fetchThreads();
  }, [district]);

  const fetchWeather = async () => {
    const coords = KERALA_DISTRICTS[district];
    const apiKey = import.meta.env.VITE_OPENWEATHER_API_KEY;
    
    if (!apiKey || apiKey === 'your_openweather_api_key_here') {
      console.log('OpenWeather API key not configured - skipping weather fetch');
      return;
    }

    try {
      setLoading(true);
      const response = await axios.get(
        `https://api.openweathermap.org/data/2.5/forecast?lat=${coords[0]}&lon=${coords[1]}&appid=${apiKey}&units=metric`
      );

      const forecast = response.data.list.slice(0, 8); // Next 24 hours
      const current = forecast[0];
      
      let totalRainfall = 0;
      let maxTemp = -100;
      let maxWind = 0;

      forecast.forEach(period => {
        totalRainfall += period.rain?.['3h'] || 0;
        maxTemp = Math.max(maxTemp, period.main.temp_max);
        maxWind = Math.max(maxWind, period.wind.speed);
      });

      const weatherData = {
        temperature: current.main.temp,
        humidity: current.main.humidity,
        totalRainfall,
        maxTemp,
        windSpeed: maxWind * 3.6 // m/s to km/h
      };

      setWeather(weatherData);
      generateAlerts(weatherData);
    } catch (error) {
      console.error('Weather fetch error:', error);
    } finally {
      setLoading(false);
    }
  };

  const generateAlerts = (weatherData) => {
    const newAlerts = [];

    if (weatherData.totalRainfall > 10) {
      newAlerts.push({
        type: 'warning',
        message: `Heavy Rain Warning: ${weatherData.totalRainfall.toFixed(1)} mm expected in 24 hours. Ensure proper drainage.`
      });
    }

    if (weatherData.maxTemp > 35) {
      newAlerts.push({
        type: 'error',
        message: `Heat Stress Alert: Temperature may reach ${weatherData.maxTemp.toFixed(1)}°C. Provide irrigation to crops.`
      });
    }

    if (weatherData.windSpeed > 20) {
      newAlerts.push({
        type: 'warning',
        message: `High Wind Advisory: Wind speeds may reach ${weatherData.windSpeed.toFixed(1)} km/h. Protect vulnerable plants.`
      });
    }

    setAlerts(newAlerts);
  };

  const fetchThreads = async () => {
    try {
      const token = localStorage.getItem('token');
      // Mock threads - would fetch from backend
      setThreads([currentThreadId]);
    } catch (error) {
      console.error('Failed to fetch threads:', error);
    }
  };

  return (
    <div className="w-80 bg-white border-r border-gray-200 p-4 overflow-y-auto">
      <div className="space-y-6">
        {/* Controls */}
        <div>
          <h2 className="text-lg font-bold text-gray-800 mb-3">⚙️ Controls</h2>
          <button
            onClick={onNewChat}
            className="w-full px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors flex items-center justify-center gap-2"
          >
            <MessageSquare className="w-4 h-4" />
            ➕ New Chat
          </button>
        </div>

        <hr className="border-gray-200" />

        {/* Weather Data */}
        <div>
          <h3 className="text-md font-semibold text-gray-800 mb-2">🌦️ Weather Data</h3>
          <select
            value={district}
            onChange={(e) => setDistrict(e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500"
          >
            {Object.keys(KERALA_DISTRICTS).map(dist => (
              <option key={dist} value={dist}>{dist}</option>
            ))}
          </select>

          {weather && (
            <div className="mt-3 space-y-2">
              <div className="flex items-center justify-between text-sm">
                <span className="flex items-center gap-1">
                  <Sun className="w-4 h-4 text-yellow-500" />
                  Temp:
                </span>
                <span className="font-semibold">{weather.temperature.toFixed(1)}°C</span>
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="flex items-center gap-1">
                  <Cloud className="w-4 h-4 text-blue-500" />
                  Humidity:
                </span>
                <span className="font-semibold">{weather.humidity}%</span>
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="flex items-center gap-1">
                  <CloudRain className="w-4 h-4 text-blue-600" />
                  Rainfall:
                </span>
                <span className="font-semibold">{weather.totalRainfall.toFixed(1)} mm</span>
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="flex items-center gap-1">
                  <Wind className="w-4 h-4 text-gray-500" />
                  Wind:
                </span>
                <span className="font-semibold">{weather.windSpeed.toFixed(1)} km/h</span>
              </div>
            </div>
          )}
        </div>

        <hr className="border-gray-200" />

        {/* Proactive Alerts */}
        <div>
          <h3 className="text-md font-semibold text-gray-800 mb-2">🚨 Proactive Alerts</h3>
          {loading ? (
            <p className="text-sm text-gray-500">Loading weather alerts...</p>
          ) : alerts.length === 0 ? (
            <div className="bg-green-50 border border-green-200 rounded-lg p-3">
              <p className="text-sm text-green-700">✅ Conditions look good. No alerts.</p>
            </div>
          ) : (
            <div className="space-y-2">
              {alerts.map((alert, idx) => (
                <div
                  key={idx}
                  className={`border rounded-lg p-3 flex items-start gap-2 ${
                    alert.type === 'error'
                      ? 'bg-red-50 border-red-200'
                      : 'bg-yellow-50 border-yellow-200'
                  }`}
                >
                  <AlertTriangle
                    className={`w-4 h-4 mt-0.5 flex-shrink-0 ${
                      alert.type === 'error' ? 'text-red-500' : 'text-yellow-500'
                    }`}
                  />
                  <p className="text-xs text-gray-700">{alert.message}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <hr className="border-gray-200" />

        {/* Conversations */}
        <div>
          <h3 className="text-md font-semibold text-gray-800 mb-2">My Conversations</h3>
          <div className="space-y-1">
            {threads.slice(0, 10).map((threadId, idx) => (
              <button
                key={idx}
                onClick={() => onThreadSelect(threadId)}
                className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors ${
                  threadId === currentThreadId
                    ? 'bg-green-100 text-green-800'
                    : 'bg-gray-100 hover:bg-gray-200 text-gray-700'
                }`}
              >
                💬 {threadId.substring(0, 15)}...
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default SidebarComponent;

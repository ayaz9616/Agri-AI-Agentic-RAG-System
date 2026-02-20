import { useState } from 'react';
import { TrendingUp, Search, Loader2, DollarSign } from 'lucide-react';
import axios from 'axios';
import toast from 'react-hot-toast';

const KERALA_DISTRICTS = [
  "Thiruvananthapuram", "Kollam", "Pathanamthitta", "Alappuzha",
  "Kottayam", "Idukki", "Ernakulam", "Thrissur", "Palakkad",
  "Malappuram", "Kozhikode", "Wayanad", "Kannur", "Kasaragod"
];

const KERALA_CROPS = [
  "Paddy", "Coconut", "Pepper", "Banana", "Rubber", "Cashew",
  "Tapioca", "Arecanut", "Cardamom", "Ginger", "Turmeric", "Coffee"
];

const MandiPricesTab = () => {
  const [district, setDistrict] = useState('Thiruvananthapuram');
  const [crop, setCrop] = useState('Paddy');
  const [date, setDate] = useState(new Date().toISOString().split('T')[0]);
  const [market, setMarket] = useState('');
  const [loading, setLoading] = useState(false);
  const [priceData, setPriceData] = useState([]);

  const fetchPrices = async () => {
    if (!crop) {
      toast.error('Please select a crop');
      return;
    }

    setLoading(true);
    try {
      const PYTHON_API = 'http://127.0.0.1:8000';
      const params = {
        arrival_date: date,
        district: district,
        commodity: crop
      };
      
      if (market) {
        params.market = market;
      }

      const response = await axios.get(
        `${PYTHON_API}/mandi-prices`,
        { params, timeout: 20000 }
      );

      if (response.data.data && response.data.data.length > 0) {
        setPriceData(response.data.data);
        toast.success(response.data.message || 'Prices fetched successfully');
      } else {
        setPriceData([]);
        toast.info(response.data.message || 'No price data found for the selected criteria');
      }
    } catch (error) {
      console.error('Fetch prices error:', error);
      if (error.response?.status === 503) {
        toast.error('Government data portal is currently unavailable. This could be due to network issues or the API being down. Please try again later.');
      } else {
        const errorMsg = error.response?.data?.detail || error.message;
        toast.error('Failed to fetch prices: ' + errorMsg);
      }
      setPriceData([]);
    } finally {
      setLoading(false);
    }
  };

  const avgModalPrice = priceData.length > 0
    ? priceData.reduce((sum, item) => sum + (item.modal_price || 0), 0) / priceData.length
    : 0;

  const maxPriceItem = priceData.length > 0
    ? priceData.reduce((max, item) => 
        (item.max_price || 0) > (max.max_price || 0) ? item : max
      , priceData[0])
    : null;

  return (
    <div className="p-6">
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-gray-800 flex items-center gap-2">
          <TrendingUp className="w-7 h-7 text-green-600" />
          Real-Time Mandi Price Lookup
        </h2>
        <p className="text-gray-600 mt-2">
          Select your district, crop, and date to get the latest market prices from Agmarknet.
        </p>
      </div>

      {/* Filter Section */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              1. Select Your District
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
              2. Select Your Crop
            </label>
            <select
              value={crop}
              onChange={(e) => setCrop(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500"
            >
              {KERALA_CROPS.map(c => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              3. Select Date
            </label>
            <input
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              4. Enter Market Name (Optional)
            </label>
            <input
              type="text"
              value={market}
              onChange={(e) => setMarket(e.target.value)}
              placeholder="e.g., Koduvayoor"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500"
            />
          </div>
        </div>
      </div>

      {/* Fetch Button */}
      <button
        onClick={fetchPrices}
        disabled={loading}
        className="w-full px-6 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 transition-colors flex items-center justify-center gap-2 text-lg font-semibold mb-6"
      >
        {loading ? (
          <>
            <Loader2 className="w-5 h-5 animate-spin" />
            Fetching Prices...
          </>
        ) : (
          <>
            <Search className="w-5 h-5" />
            🔍 Fetch Market Prices
          </>
        )}
      </button>

      {/* Results Section */}
      {priceData.length > 0 && (
        <div className="space-y-6">
          <hr className="border-gray-200" />

          <h3 className="text-xl font-semibold text-gray-800">
            Prices for '{crop}' in {district} on {new Date(date).toLocaleDateString('en-US', { 
              day: 'numeric', 
              month: 'long', 
              year: 'numeric' 
            })}
          </h3>

          {/* Key Metrics */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <p className="text-sm text-gray-600 mb-1">Average Modal Price (per Quintal)</p>
              <p className="text-3xl font-bold text-blue-800">
                ₹ {avgModalPrice.toFixed(2)}
              </p>
            </div>

            {maxPriceItem && (
              <div className="bg-green-50 border border-green-200 rounded-lg p-4">
                <p className="text-sm text-gray-600 mb-1">Highest Price Found</p>
                <p className="text-3xl font-bold text-green-800">
                  ₹ {(maxPriceItem.max_price || 0).toFixed(2)}
                </p>
                <p className="text-xs text-gray-500 mt-1">
                  In {maxPriceItem.market} market
                </p>
              </div>
            )}
          </div>

          {/* Data Table */}
          <div className="bg-white border border-gray-200 rounded-lg overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-50 border-b border-gray-200">
                  <tr>
                    <th className="px-4 py-3 text-left text-sm font-semibold text-gray-700">Market</th>
                    <th className="px-4 py-3 text-right text-sm font-semibold text-gray-700">Min Price</th>
                    <th className="px-4 py-3 text-right text-sm font-semibold text-gray-700">Max Price</th>
                    <th className="px-4 py-3 text-right text-sm font-semibold text-gray-700">Modal Price</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {priceData.map((item, idx) => (
                    <tr key={idx} className="hover:bg-gray-50">
                      <td className="px-4 py-3 text-sm text-gray-800">{item.market}</td>
                      <td className="px-4 py-3 text-sm text-gray-800 text-right">
                        ₹ {(item.min_price || 0).toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-sm text-gray-800 text-right">
                        ₹ {(item.max_price || 0).toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-sm text-gray-800 text-right font-semibold">
                        ₹ {(item.modal_price || 0).toFixed(2)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Price Comparison Chart */}
          <div>
            <h4 className="text-lg font-semibold text-gray-800 mb-3">
              Price Comparison Across Markets
            </h4>
            <div className="space-y-3">
              {priceData.map((item, idx) => (
                <div key={idx} className="space-y-1">
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-700 font-medium">{item.market}</span>
                    <span className="text-gray-600">₹ {(item.modal_price || 0).toFixed(2)}</span>
                  </div>
                  <div className="w-full bg-gray-200 rounded-full h-3">
                    <div
                      className="bg-green-600 h-3 rounded-full transition-all duration-300"
                      style={{
                        width: `${avgModalPrice > 0 ? ((item.modal_price || 0) / avgModalPrice) * 50 : 0}%`
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {!loading && priceData.length === 0 && (
        <div className="text-center py-12">
          <DollarSign className="w-16 h-16 text-gray-300 mx-auto mb-4" />
          <p className="text-gray-500">Select filters and click "Fetch Market Prices" to see data</p>
        </div>
      )}
    </div>
  );
};

export default MandiPricesTab;

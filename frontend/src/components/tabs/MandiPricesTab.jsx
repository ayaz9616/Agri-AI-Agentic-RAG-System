import { useState } from 'react';
import { TrendingUp, Search, Loader2, DollarSign } from 'lucide-react';
import axios from 'axios';
import toast from 'react-hot-toast';
import { pythonAPI_endpoints } from '../../services/api';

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
      const params = {
        arrival_date: date,
        district: district,
        commodity: crop
      };
      
      if (market) {
        params.market = market;
      }

      const response = await pythonAPI_endpoints.getMandiPrices(params);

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
        toast.error('Government data portal is currently unavailable. Please try again later.');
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
        <h2 className="text-2xl font-bold text-[#344128] flex items-center gap-2">
          <TrendingUp className="w-7 h-7 text-[#344128]" />
          Real-Time Mandi Price Lookup
        </h2>
        <p className="text-[#344128]/60 mt-2">
          Select your district, crop, and date to get the latest market prices from Agmarknet.
        </p>
      </div>

      {/* Filter Section */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              1. Select Your District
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
              2. Select Your Crop
            </label>
            <select
              value={crop}
              onChange={(e) => setCrop(e.target.value)}
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
            >
              {KERALA_CROPS.map(c => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              3. Select Date
            </label>
            <input
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-[#344128] mb-2">
              4. Enter Market Name (Optional)
            </label>
            <input
              type="text"
              value={market}
              onChange={(e) => setMarket(e.target.value)}
              placeholder="e.g., Koduvayoor"
              className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128]"
            />
          </div>
        </div>
      </div>

      {/* Fetch Button */}
      <button
        onClick={fetchPrices}
        disabled={loading}
        className="w-full px-6 py-3 bg-[#344128] text-white rounded-lg hover:bg-[#344128]/80 disabled:opacity-50 transition-colors flex items-center justify-center gap-2 text-lg font-semibold mb-6"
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
          <hr className="border-[#344128]/20" />

          <h3 className="text-xl font-semibold text-[#344128]">
            Prices for '{crop}' in {district} on {new Date(date).toLocaleDateString('en-US', { 
              day: 'numeric', 
              month: 'long', 
              year: 'numeric' 
            })}
          </h3>

          {/* Key Metrics */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-[#344128]/10 border border-[#344128]/20 rounded-lg p-4">
              <p className="text-sm text-[#344128]/60 mb-1">Average Modal Price (per Quintal)</p>
              <p className="text-3xl font-bold text-[#344128]">
                ₹ {avgModalPrice.toFixed(2)}
              </p>
            </div>

            {maxPriceItem && (
              <div className="bg-[#344128]/10 border border-[#344128]/20 rounded-lg p-4">
                <p className="text-sm text-[#344128]/60 mb-1">Highest Price Found</p>
                <p className="text-3xl font-bold text-[#344128]">
                  ₹ {(maxPriceItem.max_price || 0).toFixed(2)}
                </p>
                <p className="text-xs text-[#344128]/70 mt-1">
                  In {maxPriceItem.market} market
                </p>
              </div>
            )}
          </div>

          {/* Data Table */}
          <div className="bg-white border border-[#344128]/20 rounded-lg overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-[#344128]/10 border-b border-[#344128]/20">
                  <tr>
                    <th className="px-4 py-3 text-left text-sm font-semibold text-[#344128]">Market</th>
                    <th className="px-4 py-3 text-right text-sm font-semibold text-[#344128]">Min Price</th>
                    <th className="px-4 py-3 text-right text-sm font-semibold text-[#344128]">Max Price</th>
                    <th className="px-4 py-3 text-right text-sm font-semibold text-[#344128]">Modal Price</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#344128]/20">
                  {priceData.map((item, idx) => (
                    <tr key={idx} className="hover:bg-[#344128]/10">
                      <td className="px-4 py-3 text-sm text-[#344128]">{item.market}</td>
                      <td className="px-4 py-3 text-sm text-[#344128] text-right">
                        ₹ {(item.min_price || 0).toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-sm text-[#344128] text-right\">
                        ₹ {(item.max_price || 0).toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-sm text-[#344128] text-right font-semibold">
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
            <h4 className="text-lg font-semibold text-[#344128] mb-3">
              Price Comparison Across Markets
            </h4>
            <div className="space-y-3">
              {priceData.map((item, idx) => (
                <div key={idx} className="space-y-1">
                  <div className="flex justify-between text-sm">
                    <span className="text-[#344128]/80 font-medium">{item.market}</span>
                    <span className="text-[#344128]/60">₹ {(item.modal_price || 0).toFixed(2)}</span>
                  </div>
                  <div className="w-full bg-[#344128]/20 rounded-full h-3">
                    <div
                      className="bg-[#344128] h-3 rounded-full transition-all duration-300"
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
          <DollarSign className="w-16 h-16 text-[#344128]/20 mx-auto mb-4" />
          <p className="text-[#344128]/70">Select filters and click "Fetch Market Prices" to see data</p>
        </div>
      )}
    </div>
  );
};

export default MandiPricesTab;

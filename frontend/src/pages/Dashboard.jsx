import { useQuery } from '@tanstack/react-query';
import { cropAPI } from '../services/api';
import { useAuthStore } from '../store/authStore';
import { Sprout, Calendar, TrendingUp } from 'lucide-react';

export default function Dashboard() {
  const { user } = useAuthStore();
  const { data: cropsData } = useQuery({
    queryKey: ['crops'],
    queryFn: () => cropAPI.getAll()
  });

  const crops = cropsData?.data?.data || [];
  const activeCrops = crops.filter(c => c.status === 'active');

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-gray-900">Welcome, {user?.name}!</h1>
        <p className="text-gray-600 mt-1">Here's your farm overview</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white p-6 rounded-lg shadow-sm border border-gray-200">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-gray-600">Active Crops</p>
              <p className="text-3xl font-bold text-green-600 mt-2">{activeCrops.length}</p>
            </div>
            <Sprout className="w-12 h-12 text-green-500 opacity-20" />
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow-sm border border-gray-200">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-gray-600">Total Area</p>
              <p className="text-3xl font-bold text-blue-600 mt-2">
                {crops.reduce((sum, c) => sum + (c.areaAcres || 0), 0).toFixed(1)} acres
              </p>
            </div>
            <TrendingUp className="w-12 h-12 text-blue-500 opacity-20" />
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow-sm border border-gray-200">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-gray-600">District</p>
              <p className="text-2xl font-bold text-purple-600 mt-2">{user?.district || 'Not set'}</p>
            </div>
            <Calendar className="w-12 h-12 text-purple-500 opacity-20" />
          </div>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <h2 className="text-xl font-semibold mb-4">Recent Crops</h2>
        {crops.length === 0 ? (
          <p className="text-gray-500">No crops added yet. Add your first crop!</p>
        ) : (
          <div className="space-y-3">
            {crops.slice(0, 5).map(crop => (
              <div key={crop._id} className="flex items-center justify-between p-4 bg-gray-50 rounded-md">
                <div>
                  <h3 className="font-medium text-gray-900">{crop.cropName}</h3>
                  <p className="text-sm text-gray-600">
                    Planted: {new Date(crop.plantingDate).toLocaleDateString()} • {crop.areaAcres} acres
                  </p>
                </div>
                <span className={`px-3 py-1 rounded-full text-xs font-medium ${
                  crop.status === 'active' ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-700'
                }`}>
                  {crop.currentStage}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

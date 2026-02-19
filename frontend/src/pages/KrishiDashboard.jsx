import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { LogOut, User } from 'lucide-react';
import Sidebar from '../components/Sidebar';
import ChatTab from '../components/tabs/ChatTab';
import DiseaseDetectionTab from '../components/tabs/DiseaseDetectionTab';
import CropRecommenderTab from '../components/tabs/CropRecommenderTab';
import CropPlannerTab from '../components/tabs/CropPlannerTab';
import MandiPricesTab from '../components/tabs/MandiPricesTab';
import { useAuthStore } from '../store/authStore';
import toast from 'react-hot-toast';
import { v4 as uuidv4 } from 'uuid';

const KrishiDashboard = () => {
  const navigate = useNavigate();
  const { user, logout } = useAuthStore();
  const [activeTab, setActiveTab] = useState('chat');
  const [threadId, setThreadId] = useState(() => `user_${user?._id || uuidv4()}`);
  const [pendingChatMessage, setPendingChatMessage] = useState('');

  const handleLogout = () => {
    logout();
    toast.success('Logged out successfully');
    navigate('/login');
  };

  const handleNewChat = () => {
    setThreadId(`user_${user?._id}_${Date.now()}`);
    toast.success('New conversation started');
  };

  const handleThreadSelect = (newThreadId) => {
    setThreadId(newThreadId);
    setActiveTab('chat');
  };

  const handleSwitchToChatWithQuestion = (question) => {
    setPendingChatMessage(question);
    setActiveTab('chat');
    toast.success('Question ready in chat!');
  };

  const tabs = [
    { id: 'chat', label: '💬 Ask Expert', icon: '💬' },
    { id: 'disease', label: '🌿 Crop Disease Detection', icon: '🌿' },
    { id: 'recommender', label: '📊 Crop Recommender', icon: '📊' },
    { id: 'planner', label: '🗓️ Crop Schedule Planner', icon: '🗓️' },
    { id: 'mandi', label: '📈 Mandi Prices', icon: '📈' }
  ];

  return (
    <div className="flex h-screen bg-gray-50">
      {/* Sidebar */}
      <Sidebar
        onThreadSelect={handleThreadSelect}
        currentThreadId={threadId}
        onNewChat={handleNewChat}
      />

      {/* Main Content */}
      <div className="flex-1 flex flex-col">
        {/* Header */}
        <header className="bg-white border-b border-gray-200 px-6 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-gray-800">
                🌾 Digital Krishi Officer - കൃഷി സഹായി
              </h1>
              <p className="text-sm text-gray-600">AI-powered farming assistant for Kerala farmers</p>
            </div>
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-2">
                <User className="w-5 h-5 text-gray-600" />
                <span className="text-sm text-gray-700">{user?.name || 'User'}</span>
              </div>
              <button
                onClick={handleLogout}
                className="flex items-center gap-2 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors"
              >
                <LogOut className="w-4 h-4" />
                Logout
              </button>
            </div>
          </div>
        </header>

        {/* Tabs */}
        <div className="bg-white border-b border-gray-200 px-6">
          <div className="flex gap-1 overflow-x-auto">
            {tabs.map(tab => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`px-4 py-3 text-sm font-medium whitespace-nowrap transition-colors border-b-2 ${
                  activeTab === tab.id
                    ? 'border-green-600 text-green-600'
                    : 'border-transparent text-gray-600 hover:text-gray-800 hover:border-gray-300'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {/* Tab Content */}
        <div className="flex-1 overflow-hidden bg-gray-50">
          {activeTab === 'chat' && (
            <ChatTab 
              threadId={threadId}
              pendingMessage={pendingChatMessage}
              onMessageSent={() => setPendingChatMessage('')}
            />
          )}
          {activeTab === 'disease' && (
            <DiseaseDetectionTab 
              onAskAboutPrediction={handleSwitchToChatWithQuestion}
            />
          )}
          {activeTab === 'recommender' && (
            <CropRecommenderTab 
              onAskAboutCrop={handleSwitchToChatWithQuestion}
            />
          )}
          {activeTab === 'planner' && (
            <CropPlannerTab 
              onAskQuestion={handleSwitchToChatWithQuestion}
            />
          )}
          {activeTab === 'mandi' && <MandiPricesTab />}
        </div>
      </div>
    </div>
  );
};

export default KrishiDashboard;

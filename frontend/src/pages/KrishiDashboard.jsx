import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { MessageCircle, Leaf, Lightbulb, Calendar, TrendingUp, Globe } from 'lucide-react';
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
  const [responseLanguage, setResponseLanguage] = useState('en');

  const handleLogout = () => {
    logout();
    localStorage.removeItem('token');
    toast.success('Logged out successfully');
    navigate('/');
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
    { id: 'chat', label: 'Ask Expert', icon: <MessageCircle className="w-4 h-4" />, description: '💬' },
    { id: 'disease', label: 'Disease Detection', icon: <Leaf className="w-4 h-4" />, description: '🌿' },
    { id: 'recommender', label: 'Crop Recommender', icon: <Lightbulb className="w-4 h-4" />, description: '📊' },
    { id: 'planner', label: 'Crop Planner', icon: <Calendar className="w-4 h-4" />, description: '🗓️' },
    { id: 'mandi', label: 'Mandi Prices', icon: <TrendingUp className="w-4 h-4" />, description: '📈' }
  ];

  return (
    <div className="flex h-screen bg-gray-50">
      {/* Sidebar */}
      <Sidebar
        onThreadSelect={handleThreadSelect}
        currentThreadId={threadId}
        onNewChat={handleNewChat}
        responseLanguage={responseLanguage}
        setResponseLanguage={setResponseLanguage}
        onVoiceQuery={handleSwitchToChatWithQuestion}
      />

      {/* Main Content */}
      <div className="flex-1 flex flex-col">
        {/* Navigation Tabs & Language Selector */}
        <div className="bg-white border-b-2 border-gray-200 px-6 shadow-sm sticky z-40" style={{ top: '64px' }}>
          <div className="flex items-center justify-between py-3 gap-4">
            {/* Tabs */}
            <div className="flex gap-2 overflow-x-auto flex-1">
              {tabs.map(tab => (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`
                    flex items-center gap-2 px-4 py-2 rounded-lg font-medium 
                    whitespace-nowrap transition-all duration-200
                    ${
                      activeTab === tab.id
                        ? 'bg-green-100 text-green-700 shadow-md'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                    }
                  `}
                >
                  {tab.icon}
                  <span>{tab.label}</span>
                </button>
              ))}
            </div>

            {/* Response Language Selector */}
            <div className="flex items-center gap-2 pl-4 border-l border-gray-300">
              <Globe className="w-4 h-4 text-blue-600" />
              <label className="text-xs font-semibold text-gray-700">Response:</label>
              <select
                value={responseLanguage}
                onChange={(e) => {
                  setResponseLanguage(e.target.value);
                  toast.success(`Response language changed to ${e.target.options[e.target.selectedIndex].text}`);
                }}
                className="px-2 py-1 text-xs border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white cursor-pointer"
              >
                <option value="en">🇬🇧 English</option>
                <option value="ml">🇮🇳 Malayalam</option>
                <option value="hi">🇮🇳 Hindi</option>
                <option value="te">🇮🇳 Telugu</option>
                <option value="ta">🇮🇳 Tamil</option>
              </select>
            </div>
          </div>
        </div>

        {/* Tab Content */}
        <div className="flex-1 overflow-y-auto bg-gray-50">
          {activeTab === 'chat' && (
            <ChatTab 
              threadId={threadId}
              pendingMessage={pendingChatMessage}
              onMessageSent={() => setPendingChatMessage('')}
              responseLanguage={responseLanguage}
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

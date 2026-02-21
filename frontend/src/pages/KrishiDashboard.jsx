import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { MessageCircle, Leaf, Lightbulb, Calendar, TrendingUp, Sparkles, Mic, ShieldCheck } from 'lucide-react';
import Sidebar from '../components/Sidebar';
import ChatTab from '../components/tabs/ChatTab';
import DiseaseDetectionTab from '../components/tabs/DiseaseDetectionTab';
import CropRecommenderTab from '../components/tabs/CropRecommenderTab';
import CropPlannerTab from '../components/tabs/CropPlannerTab';
import MandiPricesTab from '../components/tabs/MandiPricesTab';
import YieldOptimizerTab from '../components/tabs/YieldOptimizerTab';
import VoiceAssistantTab from '../components/tabs/VoiceAssistantTab';
import OfficerPanelTab from '../components/tabs/OfficerPanelTab';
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
    { id: 'chat',       label: 'Ask Expert',       icon: <MessageCircle className="w-4 h-8" />, description: 'Chat' },
    { id: 'disease',    label: 'Disease Detection', icon: <Leaf          className="w-4 h-8" />, description: 'Detection' },
    { id: 'recommender',label: 'Crop Recommender',  icon: <Lightbulb     className="w-4 h-8" />, description: 'Recommender' },
    { id: 'planner',    label: 'Crop Planner',      icon: <Calendar      className="w-4 h-8" />, description: 'Planner' },
    { id: 'yield',      label: 'Yield Optimizer',   icon: <Sparkles      className="w-4 h-8" />, description: 'Yield' },
    { id: 'mandi',      label: 'Mandi Prices',      icon: <TrendingUp    className="w-4 h-8" />, description: 'Prices' },
    { id: 'voice',      label: 'Voice Assistant',   icon: <Mic           className="w-4 h-8" />, description: 'Voice' },
    // Officer / Admin only
    ...(user?.role === 'officer' || user?.role === 'admin' ? [
      { id: 'officer', label: '👮 Officer Panel', icon: <ShieldCheck className="w-4 h-8" />, description: 'Officer' }
    ] : [])
  ];

  return (
    <div className="flex h-screen bg-[#E6D7B7]" style={{ marginTop: '65px' }}>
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
        <div className="bg-[#E6D7B7] border-b border-[#344128]/20 px-2 sticky z-20" style={{ top: '0px' }}>
          <div className="flex items-center justify-between py-1 gap-0.5">
            {/* Tabs */}
            <div className="flex gap-0.5 overflow-x-auto flex-1">
              {tabs.map(tab => (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`
                    flex items-center gap-1 px-2.5 py-1 rounded text-xs font-medium 
                    whitespace-nowrap transition-all duration-200
                    ${
                      activeTab === tab.id
                        ? 'bg-[#344128] text-[#E6D7B7] shadow-md'
                        : 'bg-[#344128]/10 text-[#344128] hover:bg-[#344128]/20'
                    }
                  `}
                >
                  {tab.icon}
                  <span>{tab.label}</span>
                </button>
              ))}
            </div>

            {/* Response Language Selector */}
            <select
              value={responseLanguage}
              onChange={(e) => {
                setResponseLanguage(e.target.value);
                toast.success(`Language changed to ${e.target.options[e.target.selectedIndex].text}`);
              }}
              className="px-1.5 py-0.5 text-xs border border-[#344128]/20 rounded focus:outline-none focus:ring-1 focus:ring-[#344128] bg-white cursor-pointer text-[#344128]"
              title="Response language"
            >
              <option value="en">En</option>
              <option value="ml">Ml</option>
              <option value="hi">Hi</option>
              <option value="te">Te</option>
              <option value="ta">Ta</option>
            </select>
          </div>
        </div>

        {/* Tab Content */}
        <div className="flex-1 overflow-y-auto bg-[#E6D7B7]/50">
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
          {activeTab === 'yield' && <YieldOptimizerTab />}
          {activeTab === 'mandi' && <MandiPricesTab />}
          {activeTab === 'voice' && <VoiceAssistantTab />}
          {activeTab === 'officer' && (user?.role === 'officer' || user?.role === 'admin') && <OfficerPanelTab />}
        </div>
      </div>
    </div>
  );
};

export default KrishiDashboard;

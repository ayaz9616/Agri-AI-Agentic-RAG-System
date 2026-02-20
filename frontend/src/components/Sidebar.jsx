import { useState, useEffect } from 'react';
import { Cloud, CloudRain, Wind, Sun, AlertTriangle, MessageSquare, Volume2, Mic, BookOpen, Download, Trash2 } from 'lucide-react';
import axios from 'axios';
import toast from 'react-hot-toast';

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

const SidebarComponent = ({ onThreadSelect, currentThreadId, onNewChat, responseLanguage, setResponseLanguage, onVoiceQuery }) => {
  const [district, setDistrict] = useState('Thiruvananthapuram');
  const [weather, setWeather] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [threads, setThreads] = useState([]);
  const [loading, setLoading] = useState(false);
  const [voiceLoading, setVoiceLoading] = useState(false);
  
  // Voice Settings
  const [voiceLanguage, setVoiceLanguage] = useState('en');
  const [voiceSpeed, setVoiceSpeed] = useState(1);
  const [isRecording, setIsRecording] = useState(false);
  
  // Knowledge Base
  const [knowledgeBase, setKnowledgeBase] = useState([]);
  const [uploadingFile, setUploadingFile] = useState(false);
  const [showKBUpload, setShowKBUpload] = useState(false);

  useEffect(() => {
    fetchWeather();
    fetchThreads();
    
    // Auto-refresh threads every 5 seconds to get new ones
    const interval = setInterval(fetchThreads, 5000);
    return () => clearInterval(interval);
  }, [currentThreadId]);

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
      const PYTHON_API = 'http://127.0.0.1:8000';
      
      // Fetch all thread IDs
      const threadsResponse = await axios.get(`${PYTHON_API}/threads`, { timeout: 5000 });
      let threadIds = threadsResponse.data.threads || [];
      
      // Sort threads - most recent first
      threadIds = threadIds.sort().reverse();
      
      // Fetch preview data for each thread (first message)
      const threadsWithData = await Promise.all(
        threadIds.slice(0, 20).map(async (threadId) => {
          try {
            const messagesResponse = await axios.get(`${PYTHON_API}/load_thread/${threadId}`, { timeout: 5000 });
            const messages = messagesResponse.data || [];
            
            // Get first user message as preview
            const firstUserMsg = messages.find(m => m.role === 'user')?.content || 'Chat history';
            const preview = firstUserMsg.substring(0, 40) + (firstUserMsg.length > 40 ? '...' : '');
            
            // Extract timestamp from thread ID if available
            const getRelativeTime = (threadId) => {
              // If thread ID contains timestamp info, parse it
              if (threadId.includes('_')) {
                const parts = threadId.split('_');
                const timeStr = parts[parts.length - 1];
                const num = parseInt(timeStr);
                if (!isNaN(num)) {
                  const diff = Date.now() - num;
                  if (diff < 60000) return 'Just now';
                  if (diff < 3600000) return Math.floor(diff / 60000) + 'm ago';
                  if (diff < 86400000) return Math.floor(diff / 3600000) + 'h ago';
                  return Math.floor(diff / 86400000) + 'd ago';
                }
              }
              return 'Unknown';
            };
            
            return {
              id: threadId,
              preview,
              messageCount: messages.length,
              timestamp: getRelativeTime(threadId)
            };
          } catch (error) {
            return {
              id: threadId,
              preview: 'Unable to load',
              messageCount: 0,
              timestamp: ''
            };
          }
        })
      );
      
      setThreads(threadsWithData);
    } catch (error) {
      console.error('Failed to fetch threads:', error);
      // Keep current thread visible
      setThreads([{
        id: currentThreadId,
        preview: 'Current chat',
        messageCount: 0,
        timestamp: 'Now'
      }]);
    }
  };

  // Helper function to convert raw PCM audio to WAV format
  const encodeWAV = (samples, sampleRate = 16000) => {
    const numChannels = 1; // Mono
    const bitsPerSample = 16;
    const bytesPerSample = bitsPerSample / 8;
    const blockAlign = numChannels * bytesPerSample;

    // WAV file header
    const WAV_HEADER_SIZE = 44;
    const dataLength = samples.length * bytesPerSample;
    const fileLength = WAV_HEADER_SIZE + dataLength;

    const arrayBuffer = new ArrayBuffer(fileLength);
    const view = new DataView(arrayBuffer);

    // Write WAV header
    const writeString = (offset, string) => {
      for (let i = 0; i < string.length; i++) {
        view.setUint8(offset + i, string.charCodeAt(i));
      }
    };

    writeString(0, 'RIFF');
    view.setUint32(4, fileLength - 8, true);
    writeString(8, 'WAVE');
    writeString(12, 'fmt ');
    view.setUint32(16, 16, true); // fmt chunk size
    view.setUint16(20, 1, true); // PCM format
    view.setUint16(22, numChannels, true);
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * blockAlign, true);
    view.setUint16(32, blockAlign, true);
    view.setUint16(34, bitsPerSample, true);
    writeString(36, 'data');
    view.setUint32(40, dataLength, true);

    // Write audio data
    let index = WAV_HEADER_SIZE;
    for (let i = 0; i < samples.length; i++) {
      view.setInt16(index, samples[i], true);
      index += 2;
    }

    return new Blob([arrayBuffer], { type: 'audio/wav' });
  };

  const handleVoiceInput = async () => {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      toast.error('Voice input not supported in your browser');
      return;
    }

    if (isRecording) {
      setIsRecording(false);
      return;
    }
    
    setIsRecording(true);
    toast.loading('Recording...', { id: 'voice-recording' });
    
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const audioContext = new (window.AudioContext || window.webkitAudioContext)();
      const source = audioContext.createMediaStreamSource(stream);
      const processor = audioContext.createScriptProcessor(4096, 1, 1);
      
      let audioData = [];
      const sampleRate = audioContext.sampleRate;

      processor.onaudioprocess = (e) => {
        const inputData = e.inputBuffer.getChannelData(0);
        // Convert float32 to int16
        const int16Data = new Int16Array(inputData.length);
        for (let i = 0; i < inputData.length; i++) {
          int16Data[i] = Math.max(-32768, Math.min(32767, inputData[i] * 32768));
        }
        audioData.push(...Array.from(int16Data));
      };

      source.connect(processor);
      processor.connect(audioContext.destination);

      let recordingTimeout;
      
      const stopRecording = () => {
        clearTimeout(recordingTimeout);
        setIsRecording(false);
        source.disconnect();
        processor.disconnect();
        stream.getTracks().forEach(t => t.stop());
        audioContext.close();

        // Send the audio data
        if (audioData.length > 0) {
          const wavBlob = encodeWAV(audioData, sampleRate);
          sendVoiceQuery(wavBlob);
        } else {
          toast.error('No audio recorded');
        }
      };

      // Auto-stop after 30 seconds
      recordingTimeout = setTimeout(stopRecording, 30000);
      
      // Store stop function for manual stop
      window.stopVoiceRecording = stopRecording;
    } catch (error) {
      console.error('Voice input error:', error);
      toast.error('Microphone access denied');
      setIsRecording(false);
    }
  };

  const sendVoiceQuery = async (audioBlob) => {
    try {
      setVoiceLoading(true);
      toast.dismiss('voice-recording');
      toast.loading('⏳ Transcribing audio...', { id: 'voice-transcribe' });
      
      const formData = new FormData();
      formData.append('file', audioBlob, 'voice_query.wav');
      formData.append('language', voiceLanguage);

      const PYTHON_API = 'http://127.0.0.1:8000';
      const response = await axios.post(
        `${PYTHON_API}/voice_query`,
        formData,
        {
          headers: { 'Content-Type': 'multipart/form-data' },
          timeout: 30000
        }
      );

      const transcription = response.data.transcription;
      
      if (transcription && transcription.trim()) {
        toast.dismiss('voice-transcribe');
        toast.success('Transcribed: ' + transcription.substring(0, 50));
        
        // Call the parent callback to send as chat message
        if (onVoiceQuery) {
          onVoiceQuery(transcription);
        }
      } else {
        toast.error('No speech detected');
      }
    } catch (error) {
      console.error('Voice transcription error:', error);
      toast.dismiss('voice-transcribe');
      const errorMsg = error.response?.data?.detail || 'Failed to transcribe audio';
      toast.error(errorMsg);
    } finally {
      setVoiceLoading(false);
    }
  };

  const handleKBUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploadingFile(true);
    try {
      const formData = new FormData();
      formData.append('file', file);

      // Mock upload - would send to backend
      const newDoc = {
        id: Date.now(),
        name: file.name,
        size: (file.size / 1024).toFixed(2),
        uploadedAt: new Date().toLocaleDateString()
      };
      
      setKnowledgeBase([...knowledgeBase, newDoc]);
      setShowKBUpload(false);
    } catch (error) {
      console.error('File upload error:', error);
      alert('Failed to upload file');
    } finally {
      setUploadingFile(false);
    }
  };

  const deleteKBDoc = (id) => {
    setKnowledgeBase(knowledgeBase.filter(doc => doc.id !== id));
  };

  return (
    <div className="w-80 h-[90%] bg-[#E6D7B7]/40 border-r border-[#344128]/20 p-4 overflow-y-auto">
      <div className="space-y-6">
        {/* Controls */}
        <div>
          <h2 className="text-lg font-bold text-[#344128] mb-3">Controls</h2>
          <button
            onClick={onNewChat}
            className="w-full px-4 py-2 bg-[#344128] text-[#E6D7B7] rounded-lg hover:bg-[#344128]/80 transition-colors flex items-center justify-center gap-2"
          >
            <MessageSquare className="w-4 h-4" />
            New Chat
          </button>
        </div>

        <hr className="border-[#344128]/10" />

        {/* Weather Data */}
        <div>
          <h3 className="text-md font-semibold text-[#344128] mb-2">Weather Data</h3>
          <select
            value={district}
            onChange={(e) => setDistrict(e.target.value)}
            className="w-full px-3 py-2 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128] bg-white text-[#344128]"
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

        <hr className="border-[#344128]/10" />

        {/* Proactive Alerts */}
        <div>
          <h3 className="text-md font-semibold text-[#344128] mb-2">Proactive Alerts</h3>
          {loading ? (
            <p className="text-sm text-[#344128]/60">Loading weather alerts...</p>
          ) : alerts.length === 0 ? (
            <div className="bg-[#344128]/10 border border-[#344128]/20 rounded-lg p-3">
              <p className="text-sm text-[#344128]">Conditions look good. No alerts.</p>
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
                  <p className="text-xs text-[#344128]">{alert.message}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <hr className="border-[#344128]/10" />

        {/* Conversations */}
        <div>
          <h3 className="text-md font-semibold text-[#344128] mb-2">Chat History</h3>
          <div className="space-y-2 max-h-48 overflow-y-auto">
            {threads.length === 0 ? (
              <p className="text-xs text-[#344128]/60 text-center py-3">No conversations yet</p>
            ) : (
              threads.map((thread) => (
                <button
                  key={thread.id}
                  onClick={() => onThreadSelect(thread.id)}
                  className={`w-full text-left px-3 py-2 rounded-lg text-xs transition-colors border ${
                    thread.id === currentThreadId
                      ? 'bg-[#344128] text-[#E6D7B7] border-[#344128]'
                      : 'bg-[#344128]/10 hover:bg-[#344128]/20 text-[#344128] border-[#344128]/20 hover:border-[#344128]/30'
                  }`}
                >
                  <p className="font-semibold truncate">{thread.preview}</p>
                  <div className="flex justify-between items-center mt-1 text-[#344128]/60 text-xs">
                    <span>{thread.messageCount} messages</span>
                    <span>{thread.timestamp}</span>
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        <hr className="border-[#344128]/10" />

        {/* Voice Settings */}
        <div>
          <h3 className="text-md font-semibold text-[#344128] mb-3 flex items-center gap-2">
            <Volume2 className="w-4 h-4" />
            Voice Settings
          </h3>
          
          <div className="space-y-3">
            {/* Language Selection */}
            <div>
              <label className="block text-xs font-semibold text-[#344128] mb-1">Input Language</label>
              <select
                value={voiceLanguage}
                onChange={(e) => setVoiceLanguage(e.target.value)}
                className="w-full px-2 py-1 text-sm border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128] bg-white text-[#344128]"
              >
                <option value="en">English</option>
                <option value="ml">Malayalam</option>
                <option value="hi">Hindi</option>
                <option value="te">Telugu</option>
                <option value="ta">Tamil</option>
              </select>
            </div>

            {/* Response Language Selection */}
            <div>
              <label className="block text-xs font-semibold text-[#344128] mb-1">Response Language</label>
              <select
                value={responseLanguage}
                onChange={(e) => setResponseLanguage(e.target.value)}
                className="w-full px-2 py-1 text-sm border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128] bg-white text-[#344128]"
              >
                <option value="en">English</option>
                <option value="ml">Malayalam</option>
                <option value="hi">Hindi</option>
                <option value="te">Telugu</option>
                <option value="ta">Tamil</option>
              </select>
            </div>

            {/* Voice Speed */}
            <div>
              <label className="block text-xs font-semibold text-[#344128] mb-1">
                Speech Speed: {voiceSpeed.toFixed(1)}x
              </label>
              <input
                type="range"
                min="0.5"
                max="2"
                step="0.1"
                value={voiceSpeed}
                onChange={(e) => setVoiceSpeed(parseFloat(e.target.value))}
                className="w-full h-2 bg-[#344128]/20 rounded-lg appearance-none cursor-pointer accent-[#344128]"
              />
            </div>

            {/* Voice Input Button */}
            <button
              onClick={() => {
                if (isRecording && window.stopVoiceRecording) {
                  window.stopVoiceRecording();
                } else {
                  handleVoiceInput();
                }
              }}
              className={`w-full px-3 py-2 rounded-lg text-sm font-medium transition-colors flex items-center justify-center gap-2 ${
                isRecording
                  ? 'bg-red-600 text-white hover:bg-red-700 animate-pulse'
                  : 'bg-[#344128] text-[#E6D7B7] hover:bg-[#344128]/80'
              }`}
            >
              <Mic className="w-4 h-4" />
              {isRecording ? 'Stop Recording' : 'Start Recording'}
            </button>
          </div>
        </div>

        <hr className="border-[#344128]/10" />

        {/* Knowledge Base */}
        <div>
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-md font-semibold text-[#344128] flex items-center gap-2">
              <BookOpen className="w-4 h-4" />
              Knowledge Base
            </h3>
            <span className="text-xs bg-[#344128]/20 text-[#344128] px-2 py-1 rounded-full">
              {knowledgeBase.length}
            </span>
          </div>

          <div className="space-y-2">
            {/* Upload Button */}
            <button
              onClick={() => setShowKBUpload(!showKBUpload)}
              className="w-full px-3 py-2 bg-[#344128] text-[#E6D7B7] text-sm rounded-lg hover:bg-[#344128]/80 transition-colors flex items-center justify-center gap-2"
            >
              <Download className="w-4 h-4" />
              {showKBUpload ? 'Cancel' : 'Upload Document'}
            </button>

            {/* File Upload Input */}
            {showKBUpload && (
              <div className="border-2 border-dashed border-[#344128]/20 rounded-lg p-3">
                <input
                  type="file"
                  onChange={handleKBUpload}
                  disabled={uploadingFile}
                  className="w-full text-xs"
                  accept=".pdf,.doc,.docx,.txt"
                />
                {uploadingFile && <p className="text-xs text-[#344128]/60 mt-1">Uploading...</p>}
              </div>
            )}

            {/* Knowledge Base Documents */}
            <div className="max-h-48 overflow-y-auto space-y-1">
              {knowledgeBase.length === 0 ? (
                <p className="text-xs text-[#344128]/60 text-center py-3">No documents added</p>
              ) : (
                knowledgeBase.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex items-center justify-between bg-[#344128]/10 p-2 rounded-lg text-xs"
                  >
                    <div className="flex-1 min-w-0">
                      <p className="font-medium text-[#344128] truncate">{doc.name}</p>
                      <p className="text-[#344128]/60">{doc.size} KB • {doc.uploadedAt}</p>
                    </div>
                    <button
                      onClick={() => deleteKBDoc(doc.id)}
                      className="flex-shrink-0 ml-2 p-1 text-red-500 hover:bg-red-50 rounded transition-colors"
                      title="Delete document"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default SidebarComponent;

import { useState, useRef, useEffect } from 'react';
import { Send, ThumbsUp, ThumbsDown, Volume2, Paperclip, FileImage, FileText, Loader2 } from 'lucide-react';
import axios from 'axios';
import toast from 'react-hot-toast';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

const ChatTab = ({ threadId, pendingMessage, onMessageSent, responseLanguage = 'en' }) => {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [threadLoading, setThreadLoading] = useState(false);
  const [feedback, setFeedback] = useState({});
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    // Only scroll when a new message is added, not on initial load
    if (messages.length > 0) {
      scrollToBottom();
    }
  }, [messages]);

  useEffect(() => {
    loadThread();
  }, [threadId]);

  useEffect(() => {
    if (pendingMessage) {
      setInput(pendingMessage);
      // Automatically send the pending message
      handleSend(pendingMessage);
      onMessageSent?.();
    }
  }, [pendingMessage]);

  const loadThread = async () => {
    try {
      setThreadLoading(true);
      const PYTHON_API = 'http://127.0.0.1:8000';
      const response = await axios.get(`${PYTHON_API}/load_thread/${threadId}`, { timeout: 10000 });
      setMessages(response.data || []);
      toast.success('✅ Conversation loaded', { position: 'top-right', duration: 2000 });
    } catch (error) {
      console.error('Failed to load thread:', error);
      // Start with empty messages if thread doesn't exist
      setMessages([]);
      if (error.response?.status !== 404) {
        toast.error('⚠️ Could not load conversation', { position: 'top-right', duration: 2000 });
      }
    } finally {
      setThreadLoading(false);
    }
  };

  const handleSend = async (messageText = input) => {
    if (!messageText.trim() && uploadedFiles.length === 0) return;

    const userMessage = {
      role: 'user',
      content: messageText || '📎 See attached files',
      attachedFiles: uploadedFiles.map(f => ({
        filename: f.name,
        fileType: f.type,
        preview: f.preview
      }))
    };

    setMessages(prev => [...prev, userMessage]);
    setInput('');
    setLoading(true);

    try {
      const token = localStorage.getItem('token');
      const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:3000/api';
      
      const response = await axios.post(
        `${API_URL}/chat`,
        { 
          message: messageText,
          responseLanguage: responseLanguage
        },
        {
          headers: {
            Authorization: `Bearer ${token}`
          }
        }
      );

      const aiMessage = {
        role: 'assistant',
        content: response.data.message,
        followUpQuestions: response.data.followUpQuestions || []
      };

      setMessages(prev => [...prev, aiMessage]);
      setUploadedFiles([]);
    } catch (error) {
      console.error('Chat error:', error);
      toast.error('Failed to send message: ' + (error.response?.data?.message || error.message));
    } finally {
      setLoading(false);
    }
  };

  const handleFileUpload = async (event) => {
    const files = Array.from(event.target.files);
    
    for (const file of files) {
      // Preview for images
      if (file.type.startsWith('image/')) {
        const reader = new FileReader();
        reader.onload = (e) => {
          setUploadedFiles(prev => [...prev, {
            name: file.name,
            type: file.type,
            preview: e.target.result
          }]);
        };
        reader.readAsDataURL(file);
      } else {
        setUploadedFiles(prev => [...prev, {
          name: file.name,
          type: file.type
        }]);
      }
    }
    toast.success(`${files.length} file(s) attached`);
  };

  const handleFeedback = async (messageIndex, rating) => {
    const key = `feedback_${messageIndex}`;
    setFeedback(prev => ({ ...prev, [key]: rating }));
    
    try {
      const PYTHON_API = 'http://127.0.0.1:8000';
      await axios.post(`${PYTHON_API}/log-feedback`, {
        thread_id: threadId,
        message_index: messageIndex,
        rating
      });
    } catch (error) {
      console.error('Failed to log feedback:', error);
    }
  };

  const handleFollowUpClick = (question) => {
    setInput(question);
    handleSend(question);
  };

  const readAloud = (text) => {
    if ('speechSynthesis' in window) {
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = 'en-US';
      window.speechSynthesis.speak(utterance);
      toast.success('Reading message aloud...');
    } else {
      toast.error('Text-to-speech not supported in this browser');
    }
  };

  return (
    <div className="flex flex-col h-[90%]">
      {/* Messages Container */}
      <div className="flex-1 overflow-y-auto px-4 py-2 space-y-4">
        {threadLoading && (
          <div className="flex items-center justify-center py-8">
            <div className="text-center">
              <Loader2 className="w-8 h-8 animate-spin text-[#344128] mx-auto mb-2" />
              <p className="text-sm text-[#344128]/60">Loading conversation history...</p>
            </div>
          </div>
        )}
        
        {!threadLoading && messages.length === 0 && (
          <div className="flex items-center justify-center py-4">
            <p className="text-[#344128]/60 text-center">
              No messages yet.<br />Start a conversation to begin!
            </p>
          </div>
        )}
        
        {messages.map((msg, idx) => (
          <div
            key={idx}
            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`max-w-3xl rounded-lg p-4 ${
                msg.role === 'user'
                  ? 'bg-[#344128] text-[#E6D7B7]'
                  : 'bg-[#344128]/10 text-[#344128]'
              }`}
            >
              <div className={`prose prose-sm max-w-none ${
                msg.role === 'user' 
                  ? 'prose-invert prose-headings:text-[#E6D7B7] prose-p:text-[#E6D7B7] prose-strong:text-[#E6D7B7] prose-code:text-[#E6D7B7] prose-pre:bg-[#344128]/30 prose-li:text-[#E6D7B7]' 
                  : 'prose-headings:text-[#344128] prose-p:text-[#344128] prose-strong:text-[#344128] prose-code:bg-[#344128]/20 prose-code:text-[#344128] prose-pre:bg-[#344128]/10 prose-li:text-[#344128]'
              }`}>
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {msg.content}
                </ReactMarkdown>
              </div>

              {/* Attached Files */}
              {msg.attachedFiles && msg.attachedFiles.length > 0 && (
                <div className="mt-3 space-y-2">
                  {msg.attachedFiles.map((file, fileIdx) => (
                    <div key={fileIdx} className="flex items-center gap-2 text-sm opacity-90">
                      {file.fileType?.startsWith('image/') ? (
                        <FileImage className="w-4 h-4" />
                      ) : (
                        <FileText className="w-4 h-4" />
                      )}
                      <span>{file.filename}</span>
                      {file.preview && (
                        <img src={file.preview} alt={file.filename} className="h-20 rounded mt-2" />
                      )}
                    </div>
                  ))}
                </div>
              )}

              {/* Assistant Message Actions */}
              {msg.role === 'assistant' && (
                <div className="mt-3 flex items-center gap-2">
                  <button
                    onClick={() => readAloud(msg.content)}
                    className="p-1.5 rounded hover:bg-[#344128]/20 transition-colors"
                    title="Read aloud"
                  >
                    <Volume2 className="w-4 h-4 text-[#344128]" />
                  </button>
                  
                  <button
                    onClick={() => handleFeedback(idx, 1)}
                    className={`p-1.5 rounded transition-colors ${
                      feedback[`feedback_${idx}`] === 1
                        ? 'bg-green-200'
                        : 'hover:bg-[#344128]/20'
                    }`}
                    disabled={!!feedback[`feedback_${idx}`]}
                    title="Helpful"
                  >
                    <ThumbsUp className="w-4 h-4 text-[#344128]" />
                  </button>
                  
                  <button
                    onClick={() => handleFeedback(idx, -1)}
                    className={`p-1.5 rounded transition-colors ${
                      feedback[`feedback_${idx}`] === -1
                        ? 'bg-red-200'
                        : 'hover:bg-[#344128]/20'
                    }`}
                    disabled={!!feedback[`feedback_${idx}`]}
                    title="Not helpful"
                  >
                    <ThumbsDown className="w-4 h-4 text-[#344128]" />
                  </button>

                  {feedback[`feedback_${idx}`] === 1 && (
                    <span className="text-xs text-[#344128]/60 ml-2">Thanks for your feedback!</span>
                  )}
                </div>
              )}

              {/* Follow-up Questions */}
              {msg.followUpQuestions && msg.followUpQuestions.length > 0 && idx === messages.length - 1 && (
                <div className="mt-4 space-y-2">
                  <p className="text-sm font-semibold">💡 Related questions:</p>
                  {msg.followUpQuestions.map((question, qIdx) => (
                    <button
                      key={qIdx}
                      onClick={() => handleFollowUpClick(question)}
                      className="block w-full text-left text-sm bg-[#344128]/5 text-[#344128] px-3 py-2 rounded hover:bg-[#344128]/10 transition-colors border border-[#344128]/20"
                    >
                      ❓ {question}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="bg-[#344128]/10 rounded-lg p-4 flex items-center gap-2">
              <Loader2 className="w-5 h-5 animate-spin text-[#344128]" />
              <span className="text-[#344128]/60">Thinking...</span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* File Upload Preview */}
      {uploadedFiles.length > 0 && (
        <div className=" bg-[#344128]/10 border-t border-[#344128]/20">
          <div className="flex items-center gap-2 flex-wrap">
            {uploadedFiles.map((file, idx) => (
              <div key={idx} className="flex items-center gap-2 bg-white px-3 py-2 rounded-lg border border-[#344128]/20">
                {file.type?.startsWith('image/') ? (
                  <FileImage className="w-4 h-4 text-blue-500" />
                ) : (
                  <FileText className="w-4 h-4 text-[#344128]/60" />
                )}
                <span className="text-sm text-[#344128]">{file.name}</span>
                <button
                  onClick={() => setUploadedFiles(prev => prev.filter((_, i) => i !== idx))}
                  className="text-red-500 hover:text-red-700"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Input Area */}
      <div className="border-t border-[#344128]/20 px-4 py-2 bg-[#E6D7B7]/30 pb-0">
        <div className="flex gap-2">
          <input
            type="file"
            ref={fileInputRef}
            onChange={handleFileUpload}
            multiple
            accept="image/*,.pdf,.txt,.csv,.docx"
            className="hidden"
          />
          
          <button
            onClick={() => fileInputRef.current?.click()}
            className="p-3 rounded-lg bg-[#344128]/10 hover:bg-[#344128]/20 transition-colors"
            title="Attach files"
          >
            <Paperclip className="w-5 h-5 text-[#344128]" />
          </button>

          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={(e) => e.key === 'Enter' && !e.shiftKey && handleSend()}
            placeholder="Type your message here..."
            className="flex-1 px-4 py-3 border border-[#344128]/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#344128] bg-white text-[#344128] placeholder-[#344128]/40"
            disabled={loading}
          />

          <button
            onClick={() => handleSend()}
            disabled={loading || (!input.trim() && uploadedFiles.length === 0)}
            className="px-6 py-3 bg-[#344128] text-[#E6D7B7] rounded-lg hover:bg-[#344128]/80 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center gap-2"
          >
            {loading ? (
              <Loader2 className="w-5 h-5 animate-spin" />
            ) : (
              <Send className="w-5 h-5" />
            )}
            Send
          </button>
        </div>
      </div>
    </div>
  );
};

export default ChatTab;

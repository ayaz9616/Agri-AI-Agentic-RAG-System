import { useState, useEffect } from 'react';
import { Loader2, ChevronDown, ChevronUp, Send, CheckCircle, Clock, LayoutList } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { chatAPI } from '../../services/api';
import toast from 'react-hot-toast';
import { useAuthStore } from '../../store/authStore';

const STATUS_COLORS = {
  pending:   'bg-orange-100 text-orange-700 border-orange-200',
  responded: 'bg-green-100 text-green-700 border-green-200'
};

const OfficerPanelTab = () => {
  const { user } = useAuthStore();
  const [reports, setReports]         = useState([]);
  const [loading, setLoading]         = useState(true);
  const [expandedId, setExpandedId]   = useState(null);
  const [detail, setDetail]           = useState({}); // id -> full report
  const [detailLoading, setDetailLoading] = useState({});
  const [responses, setResponses]     = useState({}); // id -> text
  const [submitting, setSubmitting]   = useState({});

  useEffect(() => { loadReports(); }, []);

  const loadReports = async () => {
    setLoading(true);
    try {
      const res = await chatAPI.getFeedbackReports();
      setReports(res.data?.data || []);
    } catch (e) {
      toast.error('Failed to load reports: ' + (e.response?.data?.error || e.message));
    } finally {
      setLoading(false);
    }
  };

  const toggleExpand = async (id) => {
    if (expandedId === id) { setExpandedId(null); return; }
    setExpandedId(id);
    if (detail[id]) return; // already loaded
    setDetailLoading(prev => ({ ...prev, [id]: true }));
    try {
      const res = await chatAPI.getFeedbackReportById(id);
      setDetail(prev => ({ ...prev, [id]: res.data.data }));
    } catch (e) {
      toast.error('Failed to load conversation details');
    } finally {
      setDetailLoading(prev => ({ ...prev, [id]: false }));
    }
  };

  const handleRespond = async (id) => {
    const text = responses[id]?.trim();
    if (!text) return toast.error('Please write a response first.');
    setSubmitting(prev => ({ ...prev, [id]: true }));
    try {
      await chatAPI.respondToReport(id, text);
      toast.success('✅ Response sent to farmer!');
      setReports(prev => prev.map(r => r._id === id ? { ...r, status: 'responded' } : r));
      setDetail(prev => ({
        ...prev,
        [id]: { ...(prev[id] || {}), officerResponse: text, status: 'responded' }
      }));
      setResponses(prev => ({ ...prev, [id]: '' }));
    } catch (e) {
      toast.error('Failed to send response: ' + (e.response?.data?.error || e.message));
    } finally {
      setSubmitting(prev => ({ ...prev, [id]: false }));
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-40">
        <Loader2 className="w-7 h-7 animate-spin text-[#344128] mr-2" />
        <span className="text-[#344128]/60">Loading reports…</span>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-[#344128] flex items-center gap-2">
            <LayoutList className="w-6 h-6" />
            Farmer Feedback Reports
          </h2>
          <p className="text-[#344128]/60 text-sm mt-1">
            District: <strong>{user?.district || 'All'}</strong> — Disliked responses escalated for officer review
          </p>
        </div>
        <button
          onClick={loadReports}
          className="px-4 py-2 text-sm rounded-lg bg-[#344128] text-[#E6D7B7] hover:bg-[#344128]/80"
        >
          🔄 Refresh
        </button>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
        {[
          { label: 'Total Reports',  value: reports.length,                           color: 'bg-blue-50 border-blue-200 text-blue-700' },
          { label: 'Pending',        value: reports.filter(r=>r.status==='pending').length,   color: 'bg-orange-50 border-orange-200 text-orange-700' },
          { label: 'Responded',      value: reports.filter(r=>r.status==='responded').length, color: 'bg-green-50 border-green-200 text-green-700' }
        ].map(s => (
          <div key={s.label} className={`rounded-xl border p-4 ${s.color}`}>
            <p className="text-xs font-medium">{s.label}</p>
            <p className="text-3xl font-bold">{s.value}</p>
          </div>
        ))}
      </div>

      {/* Report list */}
      {reports.length === 0 ? (
        <div className="text-center py-16 text-[#344128]/40">
          <CheckCircle className="w-12 h-12 mx-auto mb-3 opacity-30" />
          <p>No disliked reports in your district yet!</p>
        </div>
      ) : (
        <div className="space-y-3">
          {reports.map(report => (
            <div
              key={report._id}
              className="bg-white border border-[#344128]/20 rounded-xl overflow-hidden shadow-sm"
            >
              {/* Summary row */}
              <div
                className="flex items-center justify-between px-5 py-4 cursor-pointer hover:bg-[#344128]/5 transition"
                onClick={() => toggleExpand(report._id)}
              >
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1 flex-wrap">
                    <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${STATUS_COLORS[report.status]}`}>
                      {report.status === 'pending' ? '⏳ Pending' : '✅ Responded'}
                    </span>
                    <span className="text-xs text-[#344128]/50">
                      {new Date(report.createdAt).toLocaleDateString('en-IN', { day:'numeric', month:'short', year:'numeric' })}
                    </span>
                  </div>
                  <p className="text-sm font-semibold text-[#344128] truncate">
                    👨‍🌾 {report.farmerName || 'Unknown Farmer'} — {report.farmerDistrict || '—'}
                  </p>
                  <p className="text-xs text-[#344128]/50 truncate mt-0.5">
                    "{report.dislikedMessage?.slice(0, 100)}…"
                  </p>
                </div>
                <div className="ml-4 flex-shrink-0">
                  {expandedId === report._id
                    ? <ChevronUp className="w-5 h-5 text-[#344128]/40" />
                    : <ChevronDown className="w-5 h-5 text-[#344128]/40" />
                  }
                </div>
              </div>

              {/* Expanded detail */}
              {expandedId === report._id && (
                <div className="border-t border-[#344128]/10 px-5 py-4 space-y-5">
                  {detailLoading[report._id] ? (
                    <div className="flex items-center gap-2 text-[#344128]/50 text-sm py-4">
                      <Loader2 className="w-4 h-4 animate-spin" /> Loading conversation…
                    </div>
                  ) : detail[report._id] ? (
                    <>
                      {/* Farmer info */}
                      <div className="flex flex-wrap gap-4 text-xs text-[#344128]/60 bg-[#344128]/5 rounded-lg p-3">
                        <span>📞 {detail[report._id].farmerPhone || 'N/A'}</span>
                        <span>📍 {detail[report._id].farmerDistrict || 'N/A'}</span>
                        <span>🕒 {new Date(detail[report._id].createdAt).toLocaleString('en-IN')}</span>
                      </div>

                      {/* AI Summary */}
                      <div>
                        <h4 className="text-sm font-bold text-[#344128] mb-2">🤖 AI-Generated Summary (for officer)</h4>
                        <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-sm max-h-60 overflow-y-auto">
                          <div className="prose prose-sm max-w-none prose-headings:text-[#344128] prose-p:text-[#344128]/80">
                            <ReactMarkdown remarkPlugins={[remarkGfm]}>
                              {detail[report._id].summary || 'No summary available.'}
                            </ReactMarkdown>
                          </div>
                        </div>
                      </div>

                      {/* Full conversation */}
                      <div>
                        <h4 className="text-sm font-bold text-[#344128] mb-2">💬 Full Conversation</h4>
                        <div className="space-y-2 max-h-64 overflow-y-auto bg-[#344128]/5 rounded-xl p-3">
                          {(detail[report._id].messages || []).map((m, i) => (
                            <div
                              key={i}
                              className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
                            >
                              <div className={`max-w-[85%] px-3 py-2 rounded-lg text-xs ${
                                m.role === 'user'
                                  ? 'bg-[#344128] text-[#E6D7B7]'
                                  : i === detail[report._id].dislikedMessageIndex
                                    ? 'bg-red-100 border border-red-300 text-red-800'
                                    : 'bg-white border border-[#344128]/10 text-[#344128]'
                              }`}>
                                {i === detail[report._id].dislikedMessageIndex && (
                                  <span className="text-red-500 font-semibold block mb-1">👎 Disliked response</span>
                                )}
                                {m.content}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>

                      {/* Officer response section */}
                      {detail[report._id].status === 'responded' ? (
                        <div className="bg-green-50 border border-green-200 rounded-xl p-4">
                          <p className="text-xs font-bold text-green-700 mb-1">✅ Your response (sent to farmer)</p>
                          <p className="text-sm text-green-800">{detail[report._id].officerResponse}</p>
                        </div>
                      ) : (
                        <div>
                          <h4 className="text-sm font-bold text-[#344128] mb-2">📝 Reply to Farmer</h4>
                          <textarea
                            rows={4}
                            value={responses[report._id] || ''}
                            onChange={e => setResponses(prev => ({ ...prev, [report._id]: e.target.value }))}
                            placeholder="Write a helpful response for the farmer. This will be shown in their chat panel…"
                            className="w-full px-4 py-3 border border-[#344128]/20 rounded-xl text-sm text-[#344128] focus:outline-none focus:ring-2 focus:ring-[#344128] resize-none"
                          />
                          <button
                            onClick={() => handleRespond(report._id)}
                            disabled={submitting[report._id] || !responses[report._id]?.trim()}
                            className="mt-2 flex items-center gap-2 px-5 py-2 bg-[#344128] text-[#E6D7B7] rounded-lg text-sm font-semibold hover:bg-[#344128]/80 disabled:opacity-50"
                          >
                            {submitting[report._id]
                              ? <Loader2 className="w-4 h-4 animate-spin" />
                              : <Send className="w-4 h-4" />
                            }
                            Send Response to Farmer
                          </button>
                        </div>
                      )}
                    </>
                  ) : null}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default OfficerPanelTab;

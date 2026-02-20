import { useState } from 'react';
import { Upload, Image as ImageIcon, Loader2, MessageSquare, BarChart3 } from 'lucide-react';
import axios from 'axios';
import toast from 'react-hot-toast';

const DiseaseDetectionTab = ({ onAskAboutPrediction }) => {
  const [selectedImage, setSelectedImage] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [results, setResults] = useState(null);

  const handleImageSelect = (event) => {
    const file = event.target.files[0];
    if (file) {
      setSelectedImage(file);
      const reader = new FileReader();
      reader.onloadend = () => {
        setImagePreview(reader.result);
      };
      reader.readAsDataURL(file);
    }
  };

  const analyzeImage = async () => {
    if (!selectedImage) {
      toast.error('Please select an image first');
      return;
    }

    setAnalyzing(true);
    try {
      const formData = new FormData();
      formData.append('file', selectedImage);

      const PYTHON_API = 'http://127.0.0.1:8000';
      const response = await axios.post(
        `${PYTHON_API}/api/predict-disease/`,
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data'
          },
          timeout: 60000
        }
      );

      setResults(response.data);
      toast.success('Analysis complete!');
    } catch (error) {
      console.error('Analysis error:', error);
      toast.error('Analysis failed: ' + (error.response?.data?.detail || error.message));
    } finally {
      setAnalyzing(false);
    }
  };

  const handleAskChat = () => {
    if (results?.prediction) {
      const question = `I just received a disease prediction of '${results.prediction}' from an uploaded image. Can you tell me more about this condition and its remedies?`;
      onAskAboutPrediction(question);
    }
  };

  return (
    <div className="p-6">
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-[#344128] flex items-center gap-2">
          <ImageIcon className="w-7 h-7 text-[#344128]" />
          Disease Prediction from Medical Images
        </h2>
        <p className="text-[#344128]/60 mt-2">Upload a medical image for AI-powered disease prediction</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Upload Column */}
        <div className="space-y-4">
          <h3 className="text-lg font-semibold text-[#344128]">Upload Image</h3>
          
          {/* File Upload Area */}
          <label className="block">
            <input
              type="file"
              accept="image/*"
              onChange={handleImageSelect}
              className="hidden"
            />
            <div className="border-2 border-dashed border-[#344128]/20 rounded-lg p-8 hover:border-[#344128] transition-colors cursor-pointer bg-[#344128]/10">
              <div className="text-center">
                <Upload className="w-12 h-12 text-[#344128]/40 mx-auto mb-3" />
                <p className="text-sm text-[#344128]/60">
                  Choose a medical image
                </p>
                <p className="text-xs text-[#344128]/70 mt-1">
                  Supported formats: JPG, JPEG, PNG
                </p>
              </div>
            </div>
          </label>

          {/* Image Preview */}
          {imagePreview && (
            <div className="rounded-lg border border-[#344128]/20 overflow-hidden">
              <img
                src={imagePreview}
                alt="Preview"
                className="w-full h-auto"
              />
            </div>
          )}

          {/* Analyze Button */}
          <button
            onClick={analyzeImage}
            disabled={!selectedImage || analyzing}
            className="w-full px-6 py-3 bg-[#344128] text-white rounded-lg hover:bg-[#344128]/80 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2 font-semibold"
          >
            {analyzing ? (
              <>
                <Loader2 className="w-5 h-5 animate-spin" />
                Analyzing...
              </>
            ) : (
              <>
                🔍 Analyze Image
              </>
            )}
          </button>
        </div>

        {/* Results Column */}
        <div className="space-y-4">
          <h3 className="text-lg font-semibold text-[#344128]">Analysis Results</h3>

          {!results ? (
            <div className="bg-[#344128]/10 rounded-lg p-8 text-center">
              <BarChart3 className="w-16 h-16 text-[#344128]/20 mx-auto mb-3" />
              <p className="text-[#344128]/70">Upload and analyze an image to see results</p>
            </div>
          ) : (
            <div className="space-y-4">
              {/* Predicted Disease */}
              <div className="bg-[#344128]/10 border border-[#344128]/20 rounded-lg p-4">
                <p className="text-sm text-[#344128]/60 mb-1">Predicted Disease</p>
                <p className="text-2xl font-bold text-[#344128]">{results.prediction || 'No prediction'}</p>
              </div>

              {/* Confidence */}
              {results.probabilities && results.probabilities.length > 0 && (
                <div className="bg-[#344128]/10 border border-[#344128]/20 rounded-lg p-4">
                  <p className="text-sm text-[#344128]/60 mb-1">Confidence</p>
                  <p className="text-2xl font-bold text-[#344128]">
                    {(Math.max(...results.probabilities) * 100).toFixed(1)}%
                  </p>
                </div>
              )}

              {/* Probability Distribution */}
              {results.probabilities && results.probabilities.length > 1 && (
                <>
                  <hr className="border-[#344128]/20" />
                  <div>
                    <h4 className="font-semibold text-[#344128] mb-3">Probability Distribution</h4>
                    <div className="space-y-2">
                      {results.probabilities
                        .map((prob, idx) => ({ class: `Class ${idx}`, prob }))
                        .sort((a, b) => b.prob - a.prob)
                        .slice(0, 5)
                        .map((item, idx) => (
                          <div key={idx} className="space-y-1">
                            <div className="flex justify-between text-sm">
                              <span className="text-[#344128]/80 font-medium">{item.class}</span>
                              <span className="text-[#344128]/60">{(item.prob * 100).toFixed(1)}%</span>
                            </div>
                            <div className="w-full bg-[#344128]/20 rounded-full h-2">
                              <div
                                className="bg-[#344128] h-2 rounded-full transition-all duration-300"
                                style={{ width: `${item.prob * 100}%` }}
                              />
                            </div>
                          </div>
                        ))}
                    </div>
                  </div>

                  <hr className="border-[#344128]/20" />
                  <div>
                    <h4 className="font-semibold text-[#344128] mb-2">Top Predictions</h4>
                    <div className="space-y-1">
                      {results.probabilities
                        .map((prob, idx) => ({ class: `Class ${idx}`, prob }))
                        .sort((a, b) => b.prob - a.prob)
                        .slice(0, 3)
                        .map((item, idx) => (
                          <p key={idx} className="text-sm text-[#344128]">
                            <strong>{item.class}:</strong> {(item.prob * 100).toFixed(2)}%
                          </p>
                        ))}
                    </div>
                  </div>
                </>
              )}

              <hr className="border-[#344128]/20" />

              {/* Ask in Chat Button */}
              <button
                onClick={handleAskChat}
                className="w-full px-4 py-3 bg-[#344128] text-white rounded-lg hover:bg-[#344128]/80 transition-colors flex items-center justify-center gap-2"
              >
                <MessageSquare className="w-5 h-5" />
                💬 Ask about this prediction in chat
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default DiseaseDetectionTab;

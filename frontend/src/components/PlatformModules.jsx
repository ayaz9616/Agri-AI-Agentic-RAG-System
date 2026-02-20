
import { motion } from "framer-motion";
import { useNavigate } from "react-router-dom";
import {
  FaQuoteLeft,
  FaCheck,
  FaShieldAlt,
  FaCopy,
  FaCompressAlt,
  FaLink,
  FaLanguage,
  FaLightbulb,
} from "react-icons/fa";

const tools = [
  {
    id: "01",
    title: "KrishiGPT - Multilingual AI Chat Assistant",
    desc: "Advanced conversational AI providing instant, context-aware farming advice in regional languages, understanding farmer queries through natural language processing.",
    icon: <FaQuoteLeft />,
  },
  {
    id: "02",
    title: "Computer Vision Disease Detection",
    desc: "Deep learning-powered image recognition identifies plant diseases, pests, and nutrient deficiencies from photos with instant diagnosis and treatment recommendations.",
    icon: <FaCheck />,
  },
  {
    id: "03",
    title: "AI Yield Prediction & Profit Optimizer",
    desc: "Machine learning models forecast harvest quantities and recommend optimal crop combinations for maximum ROI based on soil, weather, and market trends.",
    icon: <FaShieldAlt />,
  },
  {
    id: "04",
    title: "Smart Crop Recommender",
    desc: "Intelligent engine analyzes soil type, climate, water availability, market demand, and farmer resources to suggest the most suitable crops each season.",
    icon: <FaCopy />,
  },
  {
    id: "05",
    title: "Predictive Pest & Disease Outbreak Alert",
    desc: "ML algorithms detect patterns in weather and regional data to predict pest/disease outbreaks weeks in advance, enabling preventive action.",
    icon: <FaCompressAlt />,
  },
  {
    id: "06",
    title: "Weather-Adaptive Smart Irrigation Scheduler",
    desc: "Reinforcement learning system optimizes water usage by analyzing real-time weather forecasts, soil moisture, crop growth stages, and evapotranspiration rates.",
    icon: <FaLink />,
  },
  {
    id: "07",
    title: "AI-Powered Mandi Price Forecasting",
    desc: "Time-series ML models analyze historical prices, supply-demand patterns, and market trends to predict future crop prices for optimal selling decisions.",
    icon: <FaLanguage />,
  },
  {
    id: "08",
    title: "Voice-Enabled AI Assistant",
    desc: "Speech recognition in regional languages enables hands-free interaction, making technology accessible to all farmers through natural voice conversations.",
    icon: <FaLightbulb />,
  },
];


const ToolCard = ({ tool }) => {
  return (
    <motion.div
      initial="initial"
      whileHover="hover"
      className="relative h-[320px] flex flex-col p-10 cursor-pointer overflow-hidden border-r border-b border-white/5 group bg-[#F4EDDD]"
    >
      {/* Radial Hover Glow */}
      <motion.div
        variants={{
          initial: { scale: 0, opacity: 0 },
          hover: { scale: 2, opacity: 0.7 },
        }}
        transition={{ duration: 0.6, ease: [0.23, 1, 0.32, 1] }}
        className="absolute inset-0 z-0 bg-[#344128] rounded-full blur-[80px] pointer-events-none"
      />

      {/* Grain Texture */}
      <div className="absolute inset-0 opacity-[0.02] group-hover:opacity-[0.12] transition-opacity duration-500 bg-[url('https://grainy-gradients.vercel.app/noise.svg')] pointer-events-none" />

      <div className="relative z-10 h-full flex flex-col justify-between">
        <div>
          <header className="flex justify-between items-start mb-8">
            <span className="text-[10px] text-[#E6D7B7]-600 tracking-tighter uppercase">
              Feature // {tool.id}
            </span>
            <div className="text-xl text-[#344128] group-hover:text-[#344128] group-hover:scale-110 transition-all duration-500">
              {tool.icon}
            </div>
          </header>

          <h3 className="text-lg font-light text-[#344128] mb-2 tracking-tight group-hover:text-white transition-colors">
            {tool.title}
          </h3>

          <p className="text-xs text-[#344128] leading-relaxed max-w-[180px] group-hover:text-neutral-300 transition-colors">
            {tool.desc}
          </p>
        </div>

        {/* Bottom Right Arrow */}
        <div className="flex justify-end items-end gap-4">
          <div className="h-px w-0 group-hover:w-8 bg-[#344128] transition-all duration-700" />

          <motion.div
            variants={{
              initial: { x: 10, opacity: 0 },
              hover: { x: 0, opacity: 1 },
            }}
            className="w-10 h-10 rounded-full border border-white/10 flex items-center justify-center bg-white/5 backdrop-blur-sm group-hover:border-[#344128] transition-colors"
          >
            <svg
              width="14"
              height="14"
              viewBox="0 0 15 15"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
              className="text-white group-hover:text-[#7A9E4A] transition-colors"
            >
              <path
                d="M3.5 11.5L11.5 3.5M11.5 3.5H5.5M11.5 3.5V9.5"
                stroke="currentColor"
                strokeWidth="1.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </motion.div>
        </div>
      </div>
    </motion.div>
  );
};

const PlatformModules = () => {
  const navigate = useNavigate();
  return (
    <section className="bg-[#E6D7B7] px-6">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="flex flex-col items-center text-center mb-8">
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            whileInView={{ opacity: 1, y: 0 }}
            className="flex items-center gap-2 mb-4"
          >
            <span className="h-[1px] w-8 bg-[#4A5E2A]/50" />
            <p className="text-[#344128] uppercase tracking-[0.4em] text-[10px] font-bold">
              AI-Powered Features
            </p>
            <span className="h-[1px] w-8 bg-[#4A5E2A]/50" />
          </motion.div>

          <h2 className="text-5xl md:text-7xl font-light text-[#344128] tracking-tighter leading-none">
            Top 8 AI Features <br />
            <span className="italic text-[#344128]">
              for Falcon Krishi.
            </span>
          </h2>
        </div>

        {/* Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 border-t border-l border-white/5">
          {tools.map((tool) => (
            <ToolCard key={tool.id} tool={tool} />
          ))}
        </div>

        {/* CTA */}
        <div className="flex flex-col items-center mt-8">
          <motion.button
            onClick={() => navigate("/login")}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className="group relative inline-flex items-center gap-4 bg-white text-black px-10 py-5 rounded-full font-medium overflow-hidden transition-all ]"
          >
            <div className="absolute inset-0 bg-[#344128] translate-y-[101%] group-hover:translate-y-0 transition-transform duration-300" />
            <span className="relative z-10 flex items-center gap-3">
              Start Farming Smarter Today
              <span className="w-1.5 h-1.5 bg-[#F4EDDD] rounded-full animate-ping" />
            </span>
          </motion.button>
        </div>
      </div>
    </section>
  );
};

export default PlatformModules;



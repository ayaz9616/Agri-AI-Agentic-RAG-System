import React, { useEffect, useRef } from 'react';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import Lenis from 'lenis';

gsap.registerPlugin(ScrollTrigger);

const CARDS_DATA = [
  { id: 1, title: "Signal Drift", desc: "Quiet Control", img: "/mask-1.webp", color: "bg-[#3d2fa9]" },
  { id: 2, title: "Signal Drift", desc: "Quiet Control", img: "/mask-2.webp", color: "bg-[#ff7722]" },
  { id: 3, title: "Signal Drift", desc: "Quiet Control", img: "/mask-3.webp", color: "bg-[#ff3d33]" },
  { id: 4, title: "Signal Drift", desc: "Quiet Control", img: "/mask-4.webp", color: "bg-[#785f47]" },
];

const CardAnimation = () => {
  const containerRef = useRef(null);
  const cardsRef = useRef([]);

  useEffect(() => {
    // 1. Initialize Lenis Smooth Scroll
    const lenis = new Lenis({
      lerp: 0.1, // Smoother transition
      wheelMultiplier: 1,
    });
    
    lenis.on('scroll', ScrollTrigger.update);
    
    gsap.ticker.add((time) => {
      lenis.raf(time * 1000);
    });
    gsap.ticker.lagSmoothing(0);

    // 2. Setup GSAP Constants
    const cards = cardsRef.current;
    const totalCards = cards.length;
    // We adjust the segment size to account for the last card staying put
    const segmentSize = 1 / (totalCards - 0.5); 
    const cardYOffset = 12;
    const cardScaleStep = 0.05;

    // Initial positioning
    cards.forEach((card, i) => {
      gsap.set(card, {
        xPercent: -50,
        yPercent: -50 + i * cardYOffset,
        scale: 1 - i * cardScaleStep,
        transformOrigin: "bottom center",
      });
    });

    // 3. Create ScrollTrigger
    // Reduced end distance to 100vh to remove the 500px+ gap
    ScrollTrigger.create({
      trigger: containerRef.current,
      start: "top top",
      end: "bottom top", // Ends exactly when the container scrolls out
      pin: true,
      scrub: 1,
      markers: false, // Set to true to debug the start/end lines
      onUpdate: (self) => {
        const progress = self.progress;
        
        cards.forEach((card, i) => {
          const cardProgress = (progress - i * segmentSize) / segmentSize;
          
          if (cardProgress > 0) {
            // Card moves up and out
            const yMove = gsap.utils.interpolate(-50 + (i * 0), -150, Math.min(cardProgress, 1));
            const rotate = gsap.utils.interpolate(0, 45, Math.min(cardProgress, 1));

            // We don't want the LAST card to fly away completely 
            // to avoid a blank screen at the end of the scroll
            if (i < totalCards - 1) {
                gsap.set(card, {
                  yPercent: yMove,
                  rotationX: rotate,
                  opacity: 1, 
                });
            }
          } else {
            // Cards waiting in the stack
            const behindIndex = i - (progress / segmentSize);
            const currentYOffset = behindIndex * cardYOffset;
            const currentScale = 1 - (behindIndex * cardScaleStep);

            gsap.set(card, {
              yPercent: -50 + currentYOffset,
              rotationX: 0,
              scale: Math.max(currentScale, 0.8),
              opacity: 1,
            });
          }
        });
      },
    });

    return () => {
      lenis.destroy();
      ScrollTrigger.getAll().forEach(t => t.kill());
    };
  }, []);

  return (
    <div className="bg-[#E6D7B7] min-h-screen">
      {/* Intro Section - Increased height to provide context */}
      <section className="flex items-center justify-center h-[40vh]">
        <h1 className="text-5xl md:text-8xl font-black uppercase font-['Barlow_Condensed'] text-[#2a2a2a]">
          Enter the Frame
        </h1>
      </section>

      {/* Sticky Cards Section */}
      <section 
        ref={containerRef} 
        className="relative h-screen w-full perspective-[1200px] overflow-hidden"
      >
        <div className="relative w-full h-full">
            {CARDS_DATA.map((card, i) => (
            <div
                key={card.id}
                ref={(el) => (cardsRef.current[i] = el)}
                className={`absolute top-1/2 left-1/2 w-[85%] h-[60%] md:w-[60%] md:h-[65%] 
                flex flex-col md:flex-row gap-4 p-8 md:p-12 rounded-[2rem] text-white 
                will-change-transform shadow-[0_20px_50px_rgba(0,0,0,0.3)] ${card.color}`}
                style={{ zIndex: CARDS_DATA.length - i }}
            >
                <div className="flex-1 flex flex-col justify-between">
                <p className="text-sm font-mono tracking-widest uppercase">{card.desc}</p>
                <h2 className="text-5xl md:text-7xl font-extrabold uppercase leading-[0.9] font-['Barlow_Condensed']">
                    {card.title}
                </h2>
                </div>
                <div className="flex-1 bg-black/50 rounded-xl border border-white/50 overflow-hidden">
                    {/* Placeholder for your image */}
                    <div className="w-full h-full bg-cover bg-center" style={{ backgroundImage: `url(${card.img})` }} />
                </div>
            </div>
            ))}
        </div>
      </section>
    </div>
  );
};

export default CardAnimation;
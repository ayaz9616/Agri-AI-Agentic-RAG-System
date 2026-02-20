// import React, { useEffect, useRef } from 'react';
// import * as THREE from 'three';
// import gsap from 'gsap';
// import { ScrollTrigger } from 'gsap/ScrollTrigger';
// import Lenis from 'lenis';
// import heroimg from '../assets/hero.webp'

// // Shaders integrated directly or imported
// const vertexShader = `
//   varying vec2 vUv;
//   void main() {
//     vUv = uv;
//     gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
//   }
// `;

// const fragmentShader = `
//   uniform float uProgress;
//   uniform vec2 uResolution;
//   uniform vec3 uColor;
//   uniform float uSpread;
//   varying vec2 vUv;

//   float Hash(vec2 p) {
//     return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453123);
//   }

//   float noise(in vec2 p) {
//     vec2 i = floor(p);
//     vec2 f = fract(p);
//     f = f * f * (3.0 - 2.0 * f);
//     return mix(mix(Hash(i + vec2(0.0, 0.0)), Hash(i + vec2(1.0, 0.0)), f.x),
//                mix(Hash(i + vec2(0.0, 1.0)), Hash(i + vec2(1.0, 1.0)), f.x), f.y);
//   }

//   float fbm(vec2 p) {
//     float v = 0.0;
//     v += noise(p * 1.0) * 0.5;
//     v += noise(p * 2.0) * 0.25;
//     v += noise(p * 4.0) * 0.125;
//     return v;
//   }

//   void main() {
//     vec2 uv = vUv;
//     float aspect = uResolution.x / uResolution.y;
//     vec2 centeredUv = (uv - 0.5) * vec2(aspect, 1.0);
//     float dissolveEdge = uv.y - uProgress * 1.2;
//     float noiseValue = fbm(centeredUv * 15.0);
//     float d = dissolveEdge + noiseValue * uSpread;
//     float alpha = 1.0 - smoothstep(-0.01, 0.01, d);
//     gl_FragColor = vec4(uColor, alpha);
//   }
// `;

// const Morphogenesis = () => {
//   const containerRef = useRef(null);
//   const canvasRef = useRef(null);
//   const textRef = useRef(null);

//   useEffect(() => {
//     gsap.registerPlugin(ScrollTrigger);

//     // --- Lenis Smooth Scroll ---
//     const lenis = new Lenis();
//     function raf(time) {
//       lenis.raf(time);
//       requestAnimationFrame(raf);
//     }
//     requestAnimationFrame(raf);

//     // --- Three.js Setup ---
//     const hero = containerRef.current;
//     const scene = new THREE.Scene();
//     const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
//     const renderer = new THREE.WebGLRenderer({
//       canvas: canvasRef.current,
//       alpha: true,
//       antialias: false,
//     });

//     const updateSize = () => {
//       const width = hero.offsetWidth;
//       const height = hero.offsetHeight;
//       renderer.setSize(width, height);
//       renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
//     };
//     updateSize();

//     const color = new THREE.Color("#ebf5df");
//     const geometry = new THREE.PlaneGeometry(2, 2);
//     const material = new THREE.ShaderMaterial({
//       vertexShader,
//       fragmentShader,
//       uniforms: {
//         uProgress: { value: 0 },
//         uResolution: { value: new THREE.Vector2(hero.offsetWidth, hero.offsetHeight) },
//         uColor: { value: new THREE.Vector3(color.r, color.g, color.b) },
//         uSpread: { value: 0.5 },
//       },
//       transparent: true,
//     });

//     const mesh = new THREE.Mesh(geometry, material);
//     scene.add(mesh);

//     // --- Animation Loop ---
//     const animate = () => {
//       renderer.render(scene, camera);
//       requestAnimationFrame(animate);
//     };
//     animate();

//     // --- Scroll Sync ---
//     lenis.on('scroll', ({ scroll }) => {
//       const maxScroll = hero.offsetHeight - window.innerHeight;
//       material.uniforms.uProgress.value = Math.min((scroll / maxScroll) * 2, 1.1);
//     });

//     // --- Text Animation (Manual Split Logic) ---
//     // Note: Since SplitText is premium, this logic targets words 
//     // You might need a library like 'split-type' to wrap words in spans first
//     const words = textRef.current.querySelectorAll('.word');
//     if (words.length > 0) {
//       gsap.set(words, { opacity: 0.1 });
//       ScrollTrigger.create({
//         trigger: ".hero-content",
//         start: "top 20%",
//         end: "bottom 80%",
//         onUpdate: (self) => {
//           words.forEach((word, i) => {
//             const p = i / words.length;
//             word.style.opacity = self.progress > p ? 1 : 0.1;
//           });
//         },
//       });
//     }

//     window.addEventListener('resize', updateSize);
//     return () => {
//       lenis.destroy();
//       window.removeEventListener('resize', updateSize);
//     };
//   }, []);

//   // Helper to split text manually for the demo
//   const sentence = "An underlying field of motion pushes and pulls the image across its surface, redistributing pixels in a way that feels organic and constantly in flux.";

//   return (
//     <div className="bg-[#0f0f0f] font-sans selection:bg-[#fec81d]">
//       {/* Hero Section */}
//       <section ref={containerRef} className="relative w-full h-[175svh] text-[#fec81d] overflow-hidden">
//         <div className="absolute inset-0 w-full h-full">
//           <img 
//             src={heroimg} 
//             alt="Hero" 
//             className="w-full h-full object-cover"
//           />
//         </div>

//         <div className="absolute inset-0 w-full h-screen flex flex-col justify-center items-center gap-2 text-center z-10">
//           <h1 className="font-serif font-medium uppercase leading-[0.9] text-[clamp(4rem,7.5vw,10rem)]">
//             Morphogenesis
//           </h1>
//           <p className="w-3/4 text-lg font-normal">
//             Solid form giving way to liquid movement
//           </p>
//         </div>

//         <canvas ref={canvasRef} className="absolute bottom-0 w-full h-full pointer-events-none" />

//         <div className="hero-content absolute bottom-0 w-full h-[125svh] flex justify-center items-center text-center px-8">
//           <h2 ref={textRef} className="w-full md:w-[75%] font-serif font-medium uppercase leading-[0.9] text-[clamp(2.5rem,4.5vw,5rem)] text-[#0f0f0f]">
//             {sentence.split(" ").map((word, i) => (
//               <span key={i} className="word inline-block mr-[0.2em] transition-opacity duration-300">
//                 {word}
//               </span>
//             ))}
//           </h2>
//         </div>
//       </section>

//       {/* About Section */}
//       <section className="relative w-full h-screen flex justify-center items-center bg-[#0f0f0f] text-[#ebf5df] px-8">
//         <p className="w-full md:w-[40%] text-center text-lg leading-relaxed">
//           This animation is driven by a real-time WebGL displacement process where
//           interaction introduces force into the surface, causing form to bend,
//           stretch, and reorganize dynamically. Rather than relying on fixed
//           keyframes, the visual state evolves continuously.
//         </p>
//       </section>
//     </div>
//   );
// };

// export default Morphogenesis;


import React, { useEffect, useRef } from 'react';
import * as THREE from 'three';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import Lenis from 'lenis';
import heroimg from '../assets/hero.webp';

// Shaders remain the same
const vertexShader = `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const fragmentShader = `
  uniform float uProgress;
  uniform vec2 uResolution;
  uniform vec3 uColor;
  uniform float uSpread;
  varying vec2 vUv;

  float Hash(vec2 p) {
    return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453123);
  }

  float noise(in vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(Hash(i + vec2(0.0, 0.0)), Hash(i + vec2(1.0, 0.0)), f.x),
               mix(Hash(i + vec2(0.0, 1.0)), Hash(i + vec2(1.0, 1.0)), f.x), f.y);
  }

  float fbm(vec2 p) {
    float v = 0.0;
    v += noise(p * 1.0) * 0.5;
    v += noise(p * 2.0) * 0.25;
    v += noise(p * 4.0) * 0.125;
    return v;
  }

  void main() {
    vec2 uv = vUv;
    float aspect = uResolution.x / uResolution.y;
    vec2 centeredUv = (uv - 0.5) * vec2(aspect, 1.0);
    float dissolveEdge = uv.y - uProgress * 1.2;
    float noiseValue = fbm(centeredUv * 15.0);
    float d = dissolveEdge + noiseValue * uSpread;
    float alpha = 1.0 - smoothstep(-0.01, 0.01, d);
    gl_FragColor = vec4(uColor, alpha);
  }
`;

const Hero = () => {
  const containerRef = useRef(null);
  const canvasRef = useRef(null);
  const textRef = useRef(null);
  const imageRef = useRef(null); // Ref for Parallax

  useEffect(() => {
    gsap.registerPlugin(ScrollTrigger);

    // 1. Initialize Lenis
    const lenis = new Lenis();
    function raf(time) {
      lenis.raf(time);
      requestAnimationFrame(raf);
    }
    requestAnimationFrame(raf);

    // 2. Parallax Effect for the Hero Image
    // We move the image down as the user scrolls down
    gsap.to(imageRef.current, {
      yPercent: 30, // Moves the image slightly slower than scroll
      ease: "none",
      scrollTrigger: {
        trigger: containerRef.current,
        start: "top top",
        end: "bottom top",
        scrub: true,
      },
    });

    // 3. Three.js Setup
    const hero = containerRef.current;
    const scene = new THREE.Scene();
    const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const renderer = new THREE.WebGLRenderer({
      canvas: canvasRef.current,
      alpha: true,
      antialias: false,
    });

    const updateSize = () => {
      const width = hero.offsetWidth;
      const height = hero.offsetHeight;
      renderer.setSize(width, height);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    };
    updateSize();

    const color = new THREE.Color("#F4EDDD");
    const geometry = new THREE.PlaneGeometry(2, 2);
    const material = new THREE.ShaderMaterial({
      vertexShader,
      fragmentShader,
      uniforms: {
        uProgress: { value: 0 },
        uResolution: { value: new THREE.Vector2(hero.offsetWidth, hero.offsetHeight) },
        uColor: { value: new THREE.Vector3(color.r, color.g, color.b) },
        uSpread: { value: 0.5 },
      },
      transparent: true,
    });

    const mesh = new THREE.Mesh(geometry, material);
    scene.add(mesh);

    const animate = () => {
      renderer.render(scene, camera);
      requestAnimationFrame(animate);
    };
    animate();

    // 4. Shader Progress Sync
    lenis.on('scroll', ({ scroll }) => {
      const maxScroll = hero.offsetHeight - window.innerHeight;
      material.uniforms.uProgress.value = Math.min((scroll / maxScroll) * 2, 1.1);
    });

    // 5. Text Reveal Logic
    const words = textRef.current.querySelectorAll('.word');
    if (words.length > 0) {
      gsap.set(words, { opacity: 0.1 });
      ScrollTrigger.create({
        trigger: ".hero-content",
        start: "top 20%",
        end: "bottom 80%",
        scrub: true,
        onUpdate: (self) => {
          words.forEach((word, i) => {
            const p = i / words.length;
            word.style.opacity = self.progress > p ? 1 : 0.1;
          });
        },
      });
    }

    window.addEventListener('resize', updateSize);
    return () => {
      lenis.destroy();
      window.removeEventListener('resize', updateSize);
      ScrollTrigger.getAll().forEach(t => t.kill());
    };
  }, []);

  const sentence = "An underlying field of motion pushes and pulls the image across its surface, redistributing pixels in a way that feels organic and constantly in flux.";

  return (
    <div className="bg-[#0f0f0f] font-sans selection:bg-[#fec81d]">
      <section ref={containerRef} className="relative w-full h-[175svh] text-[#fec81d] overflow-hidden">
        
        {/* PARALLAX IMAGE WRAPPER */}
        <div className="absolute inset-0 w-full h-full scale-110"> 
          {/* scale-110 prevents white edges during parallax */}
          <img 
            ref={imageRef}
            src={heroimg} 
            alt="Hero" 
            className="w-full h-full object-cover will-change-transform"
          />
        </div>

        <div className="absolute inset-0 w-full h-screen flex flex-col justify-center items-center gap-2 text-center z-10">
          <h1 className="uppercase leading-[0.9] text-[clamp(4rem,7.5vw,10rem)]">
            Kishan Seva
          </h1>
          <p className="w-3/4 text-lg font-normal drop-shadow-md">
            Solid form giving way to liquid movement
          </p>
        </div>

        <canvas ref={canvasRef} className="absolute bottom-0 w-full h-full pointer-events-none z-20" />

        <div className="hero-content absolute bottom-0 w-full h-[125svh] flex justify-center items-center text-center px-8 z-30">
          <h2 ref={textRef} className="w-full md:w-[75%] font-medium uppercase leading-[0.9] text-[clamp(2.5rem,4.5vw,5rem)] text-[#344128]">
            {sentence.split(" ").map((word, i) => (
              <span key={i} className="word inline-block mr-[0.2em] transition-opacity duration-300">
                {word}
              </span>
            ))}
          </h2>
        </div>
      </section>
    </div>
  );
};

export default Hero;
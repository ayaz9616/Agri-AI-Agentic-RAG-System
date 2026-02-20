import { Github, Linkedin, Twitter } from 'lucide-react'

export default function Footer() {
  return (
    // Footer container with a top border
    <footer className="bg-[#E6D7B7] border-t border-[#344128]/20 py-8 -mt-12 lg:-mt-20">
      <div className="container mx-auto max-w-7xl px-4">
        <div className="flex flex-col sm:flex-row items-center justify-between space-y-6 sm:space-y-0">

          {/* Copyright Information */}
          <div className="text-center sm:text-left">
            <p className="text-base text-[#344128]">
              © {new Date().getFullYear()} Kishan Seva. All rights reserved.
            </p>
            <p className="mt-1 text-sm text-[#344128]/60">
              Empowering farmers through AI-driven agricultural solutions.
            </p>
            {/* Contact emails for queries */}
            <p className="mt-2 text-sm text-[#344128]/70">
              For any query:&nbsp;
              <a href="mailto:contact@kishanseva.com" className="underline hover:text-[#344128]">contact@kishanseva.com</a>
            </p>
            <p className="mt-2 text-sm text-[#344128]/70">
              <a href="/contributors" className="underline hover:text-[#344128] transition-colors duration-200">
                Meet our Contributors
              </a>
            </p>
          </div>

          {/* Social Media Links */}
          <div className="flex items-center space-x-5">
            {/* Social Icons */}
            <a
              href="https://twitter.com"
              target="_blank"
              rel="noopener noreferrer"
              aria-label="Twitter"
              className="text-[#344128]/60 hover:text-[#344128] transition-colors duration-300"
            >
              <Twitter size={22} />
            </a>
            <a
              href="https://github.com"
              target="_blank"
              rel="noopener noreferrer"
              aria-label="GitHub"
              className="text-[#344128]/60 hover:text-[#344128] transition-colors duration-300"
            >
              <Github size={22} />
            </a>
            <a
              href="https://linkedin.com"
              target="_blank"
              rel="noopener noreferrer"
              aria-label="LinkedIn"
              className="text-[#344128]/60 hover:text-[#344128] transition-colors duration-300"
            >
              <Linkedin size={22} />
            </a>
          </div>
        </div>

        {/* --- BRANDING --- */}
        <div className="mt-8 pt-8 border-t border-[#344128]/20 text-center">
          <p className="text-7xl sm:text-8xl md:text-9xl font-bold tracking-wider 
                        bg-gradient-to-b from-[#344128] to-[#344128]/40 bg-clip-text text-transparent">
            Kishan Seva
          </p>
        </div>

      </div>
    </footer>
  );
}

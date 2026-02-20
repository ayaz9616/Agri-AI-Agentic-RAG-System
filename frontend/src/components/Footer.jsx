export default function Footer() {
  return (
    <footer className="bg-[#F4EDDD] text-[#344128] py-16">
      <div className="max-w-7xl mx-auto px-8">
        {/* Footer Grid */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-12 mb-12">
          {/* Brand Section */}
          <div className="md:col-span-1">
            <h3 className="text-2xl font-bold mb-4">Kishan Seva</h3>
            <p className="text-sm opacity-75">
              Empowering farmers through AI-driven agricultural solutions.
            </p>
          </div>

          {/* Quick Links */}
          <div>
            <h4 className="font-semibold mb-4 text-lg">Product</h4>
            <ul className="space-y-2 text-sm">
              <li><a href="#" className="hover:text-green-600 transition">Features</a></li>
              <li><a href="#" className="hover:text-green-600 transition">Pricing</a></li>
              <li><a href="#" className="hover:text-green-600 transition">Security</a></li>
              <li><a href="#" className="hover:text-green-600 transition">Roadmap</a></li>
            </ul>
          </div>

          {/* Company */}
          <div>
            <h4 className="font-semibold mb-4 text-lg">Company</h4>
            <ul className="space-y-2 text-sm">
              <li><a href="#" className="hover:text-green-600 transition">About</a></li>
              <li><a href="#" className="hover:text-green-600 transition">Blog</a></li>
              <li><a href="#" className="hover:text-green-600 transition">Careers</a></li>
              <li><a href="#" className="hover:text-green-600 transition">Contact</a></li>
            </ul>
          </div>

          {/* Legal */}
          <div>
            <h4 className="font-semibold mb-4 text-lg">Legal</h4>
            <ul className="space-y-2 text-sm">
              <li><a href="#" className="hover:text-green-600 transition">Privacy</a></li>
              <li><a href="#" className="hover:text-green-600 transition">Terms</a></li>
              <li><a href="#" className="hover:text-green-600 transition">Cookies</a></li>
              <li><a href="#" className="hover:text-green-600 transition">Compliance</a></li>
            </ul>
          </div>
        </div>

        {/* Divider */}
        <div className="h-px bg-[#344128] opacity-20 mb-8"></div>

        {/* Bottom Section */}
        <div className="flex flex-col md:flex-row justify-between items-center text-sm opacity-75">
          <p>&copy; 2026 Kishan Seva. All rights reserved.</p>
          <div className="flex gap-6 mt-4 md:mt-0">
            <a href="#" className="hover:text-green-600 transition">Twitter</a>
            <a href="#" className="hover:text-green-600 transition">LinkedIn</a>
            <a href="#" className="hover:text-green-600 transition">GitHub</a>
          </div>
        </div>
      </div>
    </footer>
  );
}

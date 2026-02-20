import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from 'react-hot-toast';
import { useAuthStore } from './store/authStore';
import Login from './pages/Login';
import Register from './pages/Register';
import Dashboard from './pages/Dashboard';
import Chat from './pages/Chat';
import Crops from './pages/Crops';
import Profile from './pages/Profile';
import Layout from './components/Layout';
import Navbar from './components/Navbar';
import Hero from './components/Hero';
import PlatformModules from './components/PlatformModules';
import LandingPage from './pages/LandingPage';
import Footer from './components/Footer';

const queryClient = new QueryClient();

function PrivateRoute({ children }) {
  const { token } = useAuthStore();
  return token ? children : <Navigate to="/login" />;
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <Router>
        <Navbar/>
        <Routes>
          <Route path="/hero" element={<LandingPage/>} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          
          <Route path="/" element={
            <PrivateRoute>
              <Layout />
            </PrivateRoute>
          }>
            <Route index element={<Dashboard />} />
            <Route path="chat" element={<Chat />} />
            <Route path="crops" element={<Crops />} />
            <Route path="profile" element={<Profile />} />
          </Route>
        </Routes>
        <Footer />
      </Router>
      <Toaster position="top-right" />
    </QueryClientProvider>
  );
}

export default App;

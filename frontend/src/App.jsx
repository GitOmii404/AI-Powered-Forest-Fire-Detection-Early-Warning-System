import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { WebSocketProvider } from './context/WebSocketContext';
import { ThemeProvider } from './context/ThemeContext';
import Sidebar from './components/Sidebar';
import Navbar from './components/Navbar';
import AlertPopupModal from './components/AlertPopupModal';
import { useWebSocket } from './context/WebSocketContext';

// Pages
import DashboardPage from './pages/DashboardPage';
import LiveMonitoringPage from './pages/LiveMonitoringPage';
import ForestHeatmapPage from './pages/ForestHeatmapPage';
import AnalyticsPage from './pages/AnalyticsPage';
import HistoryPage from './pages/HistoryPage';
import ImageDetectionPage from './pages/ImageDetectionPage';
import SettingsPage from './pages/SettingsPage';

function DashboardLayout({ children }) {
  const [collapsed, setCollapsed] = React.useState(false);
  const { activePopupAlert, setActivePopupAlert } = useWebSocket();

  return (
    <div className="min-h-screen bg-background text-on-background topo-bg font-sans flex">
      {/* Sidebar navigation */}
      <Sidebar collapsed={collapsed} setCollapsed={setCollapsed} />

      {/* Main Container */}
      <div className={`flex-1 flex flex-col min-w-0 transition-all duration-300 ${
        collapsed ? 'ml-[72px]' : 'ml-[72px] md:ml-[256px]'
      }`}>
        {/* Top Navbar */}
        <Navbar />

        {/* Content Body */}
        <main className="flex-1 p-6 overflow-y-auto max-w-7xl mx-auto w-full">
          {children}
        </main>
      </div>

      {/* Global Alert Evacuation Popup */}
      <AlertPopupModal alert={activePopupAlert} onClose={() => setActivePopupAlert(null)} />
    </div>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <WebSocketProvider>
        <Router>
          <DashboardLayout>
            <Routes>
              <Route path="/" element={<DashboardPage />} />
              <Route path="/monitoring" element={<LiveMonitoringPage />} />
              <Route path="/node/:nodeId" element={<LiveMonitoringPage />} />
              <Route path="/forest-map" element={<ForestHeatmapPage />} />
              <Route path="/analytics" element={<AnalyticsPage />} />
              <Route path="/history" element={<HistoryPage />} />
              <Route path="/camera" element={<ImageDetectionPage />} />
              <Route path="/detections" element={<ImageDetectionPage />} />
              <Route path="/settings" element={<SettingsPage />} />
            </Routes>
          </DashboardLayout>
        </Router>
      </WebSocketProvider>
    </ThemeProvider>
  );
}

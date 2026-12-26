import React from 'react'
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom'
import { MainLayout } from './components/Layout'
import { OverviewSection } from './components/Dashboard/Overview'
import { ShipmentsSection } from './components/Dashboard/Shipments'
import { ConversationsSection } from './components/Dashboard/Conversations'
import { AnalyticsSection } from './components/Dashboard/Analytics'
import { LiveMonitoringSection } from './components/Dashboard/LiveMonitoring'
import { SettingsSection } from './components/Dashboard/Settings'

const App = () => {
  return (
    <Router>
      <MainLayout>
        <Routes>
          <Route path="/" element={<OverviewSection />} />
          <Route path="/shipments" element={<ShipmentsSection />} />
          <Route path="/conversations" element={<ConversationsSection />} />
          <Route path="/analytics" element={<AnalyticsSection />} />
          <Route path="/monitoring" element={<LiveMonitoringSection />} />
          <Route path="/settings" element={<SettingsSection />} />
        </Routes>
      </MainLayout>
    </Router>
  )
}

export default App

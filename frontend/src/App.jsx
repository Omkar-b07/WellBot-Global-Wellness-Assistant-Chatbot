import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Home from './components/Home'
import AuthLayout from './components/AuthLayout'
import Chat from './components/Chat'
import Profile from './components/Profile'
import AdminDashboard from './components/AdminDashboard'
import { ThemeProvider } from './ui'

export default function App() {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Home />} />
          {/* Keep each form on a separate mount when the route changes. */}
          <Route path="/login_page" element={<AuthLayout key="login" />} />
          <Route path="/register_page" element={<AuthLayout key="register" register />} />
          <Route path="/admin/login" element={<AuthLayout key="admin-login" staff />} />
          <Route path="/chat_page" element={<Chat key="chat" />} />
          <Route path="/demo" element={<Chat key="demo" demo />} />
          <Route path="/profile_page" element={<Profile key="profile" />} />
          <Route path="/privacy" element={<Profile key="privacy" privacy />} />
          <Route path="/admin" element={<Navigate to="/admin/dashboard" replace />} />
          <Route path="/admin/dashboard" element={<AdminDashboard />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </ThemeProvider>
  )
}

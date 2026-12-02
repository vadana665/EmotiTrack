import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import { useAuth } from "./context/AuthContext";
import Chat from "./pages/Chat";
import Dashboard from "./pages/Dashboard";
import Journal from "./pages/Journal";
import JournalAnalysis from "./pages/JournalAnalysis";
import JournalHistory from "./pages/JournalHistory";
import Login from "./pages/Login";
import Profile from "./pages/Profile";
import Register from "./pages/Register";
import SharedInsights from "./pages/SharedInsights";
import Triggers from "./pages/Triggers";
import Trends from "./pages/Trends";

const userOnly = (el) => <ProtectedRoute role="user">{el}</ProtectedRoute>;

export default function App() {
  const { user } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login />} />
      <Route path="/register" element={user ? <Navigate to="/" replace /> : <Register />} />
      <Route element={<ProtectedRoute><Layout /></ProtectedRoute>}>
        <Route index element={userOnly(<Dashboard />)} />
        <Route path="journal/new" element={userOnly(<Journal />)} />
        <Route path="journal" element={userOnly(<JournalHistory />)} />
        <Route path="journal/:id" element={userOnly(<JournalAnalysis />)} />
        <Route path="trends" element={userOnly(<Trends />)} />
        <Route path="triggers" element={userOnly(<Triggers />)} />
        <Route path="chat" element={userOnly(<Chat />)} />
        <Route path="shared" element={<SharedInsights />} />
        <Route path="profile" element={<Profile />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

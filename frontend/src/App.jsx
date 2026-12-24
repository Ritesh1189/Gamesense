import { Navigate, Route, Routes } from 'react-router-dom'
import ProtectedRoute from './components/ProtectedRoute'
import StudentLayout from './layouts/StudentLayout'
import Login from './pages/Authentication/Login'
import Register from './pages/Authentication/Register'
import Welcome from './pages/Student/Welcome'
import StreamGames from './pages/Student/StreamGames'
import Profile from './pages/Student/Profile'
import VerifyReport from './pages/Public/VerifyReport'
import NewsroomGame from './games/Arts/NewsroomRush/NewsroomGame'
import BazaarGame from './games/Commerce/BazaarBoss/BazaarGame'
import AlgebrawlGame from './games/Science/SuperAlgebrawl/AlgebrawlGame'
import TestTubeGame from './games/Science/TestTubeColorSorter/TestTubeGame'
import TeacherDashboard from './pages/Teacher/Dashboard'
import AdminDashboard from './pages/Admin/Dashboard'
import TeacherRegister from './pages/Authentication/TeacherRegister'
import TeacherStudentDetail from './pages/Teacher/StudentDetail'

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/teacher/register" element={<TeacherRegister />} />
      <Route path="/verify/:code" element={<VerifyReport />} />
      <Route element={<ProtectedRoute role="student" />}>
        <Route element={<StudentLayout />}>
          <Route path="/student/welcome" element={<Welcome />} />
          <Route path="/student/streams/:stream" element={<StreamGames />} />
          <Route path="/student/profile" element={<Profile />} />
          <Route path="/student/play/newsroom-rush" element={<NewsroomGame />} />
          <Route path="/student/play/bazaar-boss" element={<BazaarGame />} />
          <Route path="/student/play/super-algebrawl" element={<AlgebrawlGame />} />
          <Route path="/student/play/test-tube-color-sorter" element={<TestTubeGame />} />
        </Route>
      </Route>
      <Route element={<ProtectedRoute role="teacher" />}>
        <Route path="/teacher/dashboard" element={<TeacherDashboard />} />
        <Route path="/teacher/students/:code" element={<TeacherStudentDetail />} />
      </Route>
      <Route element={<ProtectedRoute role="admin" />}>
        <Route path="/admin/dashboard" element={<AdminDashboard />} />
      </Route>
      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  )
}

import { useAuth } from '../../context/AuthContext'
import { useNavigate } from 'react-router-dom'

export default function AdminDashboard() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  return (
    <main className="min-h-screen p-8">
      <h1 className="text-2xl font-bold">Admin: {user.name}</h1>
      <p className="mt-2 text-slate-600">The admin dashboard UI is not built yet (Phase 9). School, teacher and class creation already work through the API.</p>
      <button onClick={async () => { await logout(); navigate('/login') }}
        className="mt-6 rounded-xl bg-brand-blue px-5 py-2 font-semibold text-white">Log out</button>
    </main>
  )
}

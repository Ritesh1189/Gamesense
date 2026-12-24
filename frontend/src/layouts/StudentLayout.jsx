import { Home, LogOut, UserRound } from 'lucide-react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import Logo from '../components/Logo'
import { useAuth } from '../context/AuthContext'

const initials = (name) => name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join('')

const link = ({ isActive }) =>
  `flex min-h-11 items-center gap-2 rounded-2xl px-4 font-display text-sm font-extrabold transition ${
    isActive ? 'bg-brand-blue text-white shadow-[0_3px_0_#1e3a8a]' : 'text-ink-soft hover:bg-white hover:text-ink'}`

export default function StudentLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  return (
    <div className="min-h-dvh">
      <a href="#main" className="skip-link">Skip to main content</a>
      <header className="sticky top-0 z-20 border-b border-white/70 bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-2.5">
          <NavLink to="/student/welcome" aria-label="GameSense home"><Logo /></NavLink>
          <nav aria-label="Main" className="flex items-center gap-1.5">
            <NavLink to="/student/welcome" className={link} end><Home className="h-4 w-4" aria-hidden /><span className="hidden sm:inline">Home</span><span className="sm:hidden sr-only">Home</span></NavLink>
            <NavLink to="/student/profile" className={link}>
              <span className="flex h-6 w-6 items-center justify-center rounded-full bg-pink-700 text-[11px] font-black text-white" aria-hidden>{initials(user.name) || <UserRound className="h-3.5 w-3.5" />}</span>
              <span className="hidden sm:inline">My profile</span><span className="sm:hidden sr-only">My profile</span>
            </NavLink>
            <button onClick={async () => { await logout(); navigate('/login') }}
              className="flex min-h-11 items-center gap-2 rounded-2xl px-3 font-display text-sm font-extrabold text-ink-soft hover:bg-white hover:text-ink">
              <LogOut className="h-4 w-4" aria-hidden /><span className="hidden sm:inline">Log out</span><span className="sm:hidden sr-only">Log out</span>
            </button>
          </nav>
        </div>
      </header>
      <Outlet />
    </div>
  )
}

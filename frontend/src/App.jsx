import { useState, useEffect, useCallback } from 'react'
import axios from 'axios'
import ExpenseList from './components/ExpenseList'
import SubmitExpenseForm from './components/SubmitExpenseForm'

// ─── Toast system ────────────────────────────────────────────────────────────

let _addToast = null
export function toast(msg, type = 'success') {
  _addToast && _addToast(msg, type)
}

function ToastContainer() {
  const [toasts, setToasts] = useState([])
  _addToast = (msg, type) => {
    const id = Date.now()
    setToasts((t) => [...t, { id, msg, type }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3500)
  }
  return (
    <div className="toast-container">
      {toasts.map((t) => (
        <div key={t.id} className={`toast toast-${t.type}`}>{t.msg}</div>
      ))}
    </div>
  )
}

// ─── App root ────────────────────────────────────────────────────────────────

export default function App() {
  const [activeUser, setActiveUser] = useState(null) // null = logged out
  const [users, setUsers] = useState([])
  const [refreshKey, setRefreshKey] = useState(0)

  const fetchUsers = useCallback(() => {
    axios.get('/api/users/').then((r) => setUsers(r.data)).catch(() => {})
  }, [])

  useEffect(() => { fetchUsers() }, [fetchUsers])

  // Login receives { token, user } from the server
  const handleLogin = ({ token, user }) => {
    axios.defaults.headers.common['Authorization'] = `Bearer ${token}`
    setActiveUser(user)
    toast(`Signed in as ${user.name} (${user.role})`)
  }

  const handleLogout = () => {
    delete axios.defaults.headers.common['Authorization']
    toast(`Signed out.`)
    setActiveUser(null)
  }

  const handleExpenseCreated = () => setRefreshKey((k) => k + 1)

  // ── Not logged in: show login screen ───────────────────────────────────────
  if (!activeUser) {
    return (
      <div className="app">
        <header className="app-header">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none">
            <rect width="24" height="24" rx="6" fill="rgba(255,255,255,.15)"/>
            <path d="M7 8h10M7 12h6M7 16h8" stroke="#fff" strokeWidth="1.8" strokeLinecap="round"/>
          </svg>
          <h1>Expense Approval</h1>
        </header>
        <LoginScreen
          users={users}
          onLogin={handleLogin}
          onUserCreated={fetchUsers}
        />
        <ToastContainer />
      </div>
    )
  }

  // ── Logged in: show dashboard ───────────────────────────────────────────────
  return (
    <div className="app">
      <header className="app-header">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none">
          <rect width="24" height="24" rx="6" fill="rgba(255,255,255,.15)"/>
          <path d="M7 8h10M7 12h6M7 16h8" stroke="#fff" strokeWidth="1.8" strokeLinecap="round"/>
        </svg>
        <h1>Expense Approval</h1>
        <span style={{
          marginLeft: 'auto',
          display: 'flex',
          alignItems: 'center',
          gap: '0.75rem',
        }}>
          <span style={{
            background: activeUser.role === 'MANAGER'
              ? 'rgba(34,197,94,.15)'
              : 'rgba(79,142,247,.15)',
            color: activeUser.role === 'MANAGER' ? '#86efac' : '#93c5fd',
            border: `1px solid ${activeUser.role === 'MANAGER' ? 'rgba(34,197,94,.3)' : 'rgba(79,142,247,.3)'}`,
            padding: '0.2rem 0.75rem',
            borderRadius: '20px',
            fontWeight: 700,
            fontSize: '0.78rem',
          }}>
            {activeUser.name} · {activeUser.role}
          </span>
          <button
            onClick={handleLogout}
            style={{
              background: 'rgba(255,255,255,.1)',
              border: '1px solid rgba(255,255,255,.2)',
              color: 'rgba(255,255,255,.8)',
              padding: '0.25rem 0.85rem',
              borderRadius: '6px',
              cursor: 'pointer',
              fontSize: '0.78rem',
              fontWeight: 600,
              transition: 'background .15s',
            }}
            onMouseOver={(e) => e.target.style.background = 'rgba(255,255,255,.18)'}
            onMouseOut={(e) => e.target.style.background = 'rgba(255,255,255,.1)'}
          >
            Sign out
          </button>
        </span>
      </header>

      <div className="app-body">
        <aside>
          <UserInfoPanel user={activeUser} />
        </aside>

        <main>
          {activeUser.role === 'MANAGER' ? (
            <ExpenseList
              userId={activeUser.id}
              activeUser={activeUser}
              refreshKey={refreshKey}
              onRefresh={() => setRefreshKey((k) => k + 1)}
            />
          ) : (
            <>
              <SubmitExpenseForm
                userId={activeUser.id}
                onCreated={handleExpenseCreated}
              />
              <ExpenseList
                userId={activeUser.id}
                activeUser={activeUser}
                refreshKey={refreshKey}
                onRefresh={() => setRefreshKey((k) => k + 1)}
              />
            </>
          )}
        </main>
      </div>

      <ToastContainer />
    </div>
  )
}

// ─── LoginScreen ─────────────────────────────────────────────────────────────

function LoginScreen({ users, onLogin, onUserCreated }) {
  const [name, setName] = useState('')
  const [role, setRole] = useState('EMPLOYEE')
  const [pin, setPin] = useState('')
  const [saving, setSaving] = useState(false)

  // PIN entry state for existing users
  const [selectedUser, setSelectedUser] = useState(null)
  const [loginPin, setLoginPin] = useState('')
  const [loginError, setLoginError] = useState('')
  const [loggingIn, setLoggingIn] = useState(false)

  const handleCreate = async (e) => {
    e.preventDefault()
    if (!name.trim()) return
    if (!/^\d{4}$/.test(pin)) {
      toast('PIN must be exactly 4 digits', 'error')
      return
    }
    setSaving(true)
    try {
      const res = await axios.post('/api/users/', { name: name.trim(), role, pin })
      onUserCreated()
      onLogin(res.data)  // res.data is { token, user }
      setName('')
      setPin('')
    } catch (err) {
      toast(err.response?.data?.error ?? 'Failed to create user', 'error')
    } finally {
      setSaving(false)
    }
  }

  const handleSelectUser = (u) => {
    setSelectedUser(u)
    setLoginPin('')
    setLoginError('')
  }

  const handlePinLogin = async (e) => {
    e.preventDefault()
    if (!/^\d{4}$/.test(loginPin)) {
      setLoginError('PIN must be exactly 4 digits')
      return
    }
    setLoggingIn(true)
    setLoginError('')
    try {
      const res = await axios.post('/api/users/login', { user_id: selectedUser.id, pin: loginPin })
      onLogin(res.data)  // res.data is { token, user }
    } catch (err) {
      const msg = err.response?.data?.error ?? 'Login failed'
      setLoginError(msg)
    } finally {
      setLoggingIn(false)
    }
  }

  // ── PIN entry overlay after selecting a user ────────────────────────────
  if (selectedUser) {
    return (
      <div className="login-wrap">
        <div style={{ width: '100%', maxWidth: '360px' }}>
          <div className="card">
            <div className="card-header">Enter PIN</div>
            <div className="card-body">
              <div style={{ textAlign: 'center', marginBottom: '1.25rem' }}>
                <div
                  className={`user-avatar ${selectedUser.role === 'MANAGER' ? 'avatar-manager' : 'avatar-employee'}`}
                  style={{ width: 48, height: 48, fontSize: '1.1rem', margin: '0 auto 0.5rem' }}
                >
                  {selectedUser.name[0].toUpperCase()}
                </div>
                <div style={{ fontWeight: 700 }}>{selectedUser.name}</div>
                <div style={{ fontSize: '0.78rem', color: '#94a3b8' }}>{selectedUser.role}</div>
              </div>
              <form onSubmit={handlePinLogin}>
                <div className="field">
                  <label>4-digit PIN</label>
                  <input
                    className="input"
                    type="password"
                    inputMode="numeric"
                    maxLength={4}
                    value={loginPin}
                    onChange={(e) => { setLoginPin(e.target.value.replace(/\D/g, '')); setLoginError('') }}
                    placeholder="••••"
                    autoFocus
                    required
                  />
                  {loginError && (
                    <div style={{ color: '#f87171', fontSize: '0.8rem', marginTop: '0.4rem' }}>{loginError}</div>
                  )}
                </div>
                <button className="btn btn-primary btn-full" type="submit" disabled={loggingIn}>
                  {loggingIn ? 'Signing in…' : 'Sign In'}
                </button>
                <button
                  type="button"
                  className="btn btn-ghost btn-full"
                  style={{ marginTop: '0.5rem' }}
                  onClick={() => setSelectedUser(null)}
                >
                  ← Back
                </button>
              </form>
            </div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="login-wrap">
      <div style={{ width: '100%', maxWidth: '420px' }}>
        {/* Sign in to existing user */}
        {users.length > 0 && (
          <div className="card" style={{ marginBottom: '1rem' }}>
            <div className="card-header">Sign in as</div>
            <div className="card-body" style={{ padding: '0.75rem' }}>
              {users.map((u) => (
                <div
                  key={u.id}
                  className="user-item"
                  onClick={() => handleSelectUser(u)}
                  style={{ cursor: 'pointer' }}
                >
                  <div className={`user-avatar ${u.role === 'MANAGER' ? 'avatar-manager' : 'avatar-employee'}`}>
                    {u.name[0].toUpperCase()}
                  </div>
                  <div className="user-info">
                    <div className="user-name">{u.name}</div>
                    <div className="user-role">{u.role}</div>
                  </div>
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                    <path d="M9 18l6-6-6-6" stroke="#94a3b8" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
                  </svg>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Create new user */}
        <div className="card">
          <div className="card-header">
            {users.length === 0 ? 'Create your first user' : 'Or create a new user'}
          </div>
          <div className="card-body">
            <form onSubmit={handleCreate}>
              <div className="field">
                <label>Name</label>
                <input
                  className="input"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Alice"
                  required
                />
              </div>
              <div className="field">
                <label>Role</label>
                <select
                  className="input"
                  value={role}
                  onChange={(e) => setRole(e.target.value)}
                >
                  <option value="EMPLOYEE">Employee</option>
                  <option value="MANAGER">Manager</option>
                </select>
              </div>
              <div className="field">
                <label>PIN (4 digits)</label>
                <input
                  className="input"
                  type="password"
                  inputMode="numeric"
                  maxLength={4}
                  value={pin}
                  onChange={(e) => setPin(e.target.value.replace(/\D/g, ''))}
                  placeholder="••••"
                  required
                />
              </div>
              <button className="btn btn-primary btn-full" type="submit" disabled={saving}>
                {saving ? 'Creating…' : 'Create & Sign In'}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  )
}

// ─── UserInfoPanel (sidebar when logged in) ───────────────────────────────────

function UserInfoPanel({ user }) {
  const isManager = user.role === 'MANAGER'
  return (
    <div className="card">
      <div className="card-header">Profile</div>
      <div className="card-body" style={{ textAlign: 'center', padding: '1.5rem 1rem' }}>
        <div
          className={`user-avatar ${isManager ? 'avatar-manager' : 'avatar-employee'}`}
          style={{ width: 52, height: 52, fontSize: '1.2rem', margin: '0 auto 0.75rem' }}
        >
          {user.name[0].toUpperCase()}
        </div>
        <div style={{ fontWeight: 700, fontSize: '1rem', marginBottom: '0.3rem' }}>{user.name}</div>
        <span className={`badge ${isManager ? 'badge-approved' : 'badge-submitted'}`}>
          {user.role}
        </span>
        <hr className="divider" style={{ margin: '1rem 0' }} />
        <p className="text-muted" style={{ fontSize: '0.78rem', lineHeight: 1.6 }}>
          {isManager
            ? 'You can approve or reject submitted expenses.'
            : 'You can create, edit, and submit your own expenses.'}
        </p>
      </div>
    </div>
  )
}

// ─── UserPanel (kept for reference — replaced by LoginScreen + UserInfoPanel)
function UserPanel({ users, activeUser, onSelect, onCreated }) { return null }



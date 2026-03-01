import { useEffect, useState } from 'react'
import axios from 'axios'
import { toast } from '../App'

const STATUS_CLASS = {
  DRAFT: 'badge-draft',
  SUBMITTED: 'badge-submitted',
  APPROVED: 'badge-approved',
  REJECTED: 'badge-rejected',
}

/**
 * ExpenseList — shows expenses for the active user with inline action buttons.
 *
 * @param {{ userId: number, activeUser: object, refreshKey: number, onRefresh: () => void }} props
 */
export default function ExpenseList({ userId, activeUser, refreshKey, onRefresh }) {
  const [expenses, setExpenses] = useState([])
  const [loading, setLoading]   = useState(false)
  const [busy, setBusy]         = useState({}) // { [expenseId]: true }

  const isManager = activeUser?.role === 'MANAGER'

  useEffect(() => {
    let cancel = false
    setLoading(true)
    axios
      .get('/api/expenses/')
      .then((r) => {
        if (!cancel) setExpenses(r.data)
      })
      .catch(() => {})
      .finally(() => { if (!cancel) setLoading(false) })
    return () => { cancel = true }
  }, [userId, refreshKey, isManager])

  const withBusy = (id, fn) => async () => {
    setBusy((b) => ({ ...b, [id]: true }))
    try { await fn() } finally {
      setBusy((b) => ({ ...b, [id]: false }))
    }
  }

  const handleSubmit = (exp) =>
    withBusy(exp.id, async () => {
      try {
        await axios.post(`/api/expenses/${exp.id}/submit`)
        toast('Expense submitted for approval.')
        onRefresh()
      } catch (e) {
        toast(e.response?.data?.error ?? 'Submit failed', 'error')
      }
    })()

  const handleApprove = (exp) =>
    withBusy(exp.id, async () => {
      try {
        await axios.post(`/api/expenses/${exp.id}/approve`)
        toast('Expense approved ✓', 'success')
        onRefresh()
      } catch (e) {
        toast(e.response?.data?.error ?? 'Approve failed', 'error')
      }
    })()

  const handleReject = (exp) =>
    withBusy(exp.id, async () => {
      try {
        await axios.post(`/api/expenses/${exp.id}/reject`)
        toast('Expense rejected.', 'error')
        onRefresh()
      } catch (e) {
        toast(e.response?.data?.error ?? 'Reject failed', 'error')
      }
    })()

  const handleDelete = (exp) =>
    withBusy(exp.id, async () => {
      if (!window.confirm(`Delete "${exp.title}"?`)) return
      try {
        await axios.delete(`/api/expenses/${exp.id}`)
        toast('Expense deleted.')
        onRefresh()
      } catch (e) {
        toast(e.response?.data?.error ?? 'Delete failed', 'error')
      }
    })()

  if (loading) return <div className="card"><div className="spinner" /></div>

  if (expenses.length === 0) {
    return (
      <div className="card">
        <div className="empty-state">
          <svg width="48" height="48" viewBox="0 0 24 24" fill="none">
            <rect x="4" y="3" width="16" height="18" rx="2" stroke="#aaa" strokeWidth="1.5"/>
            <path d="M8 8h8M8 12h5" stroke="#aaa" strokeWidth="1.5" strokeLinecap="round"/>
          </svg>
          <p>No expenses yet. Create one above!</p>
        </div>
      </div>
    )
  }

  return (
    <div className="card">
      <div className="card-header">
        <span>Expenses</span>
        <span className="text-muted">{expenses.length} record{expenses.length !== 1 ? 's' : ''}</span>
      </div>
      <div style={{ overflowX: 'auto' }}>
        <table className="expense-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Title</th>
              <th>Amount</th>
              <th>Status</th>
              <th>Description</th>
              <th>Date</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {expenses.map((exp) => (
              <tr key={exp.id}>
                <td style={{ color: '#999', fontSize: '0.8rem' }}>{exp.id}</td>
                <td style={{ fontWeight: 600 }}>{exp.title}</td>
                <td className="amount">${exp.amount.toFixed(2)}</td>
                <td>
                  <span className={`badge ${STATUS_CLASS[exp.status] ?? ''}`}>
                    {exp.status}
                  </span>
                </td>
                <td className="text-muted">{exp.description ?? '—'}</td>
                <td className="text-muted" style={{ whiteSpace: 'nowrap' }}>
                  {new Date(exp.created_at).toLocaleDateString()}
                </td>
                <td>
                  <div className="actions-cell">
                    {/* Employee: submit draft */}
                    {!isManager && exp.status === 'DRAFT' && exp.user_id === activeUser?.id && (
                      <button
                        className="btn btn-warning btn-sm"
                        disabled={busy[exp.id]}
                        onClick={() => handleSubmit(exp)}
                      >
                        {busy[exp.id] ? '…' : 'Submit'}
                      </button>
                    )}
                    {/* Manager: approve/reject submitted */}
                    {isManager && exp.status === 'SUBMITTED' && (
                      <>
                        <button
                          className="btn btn-success btn-sm"
                          disabled={busy[exp.id]}
                          onClick={() => handleApprove(exp)}
                        >
                          {busy[exp.id] ? '…' : 'Approve'}
                        </button>
                        <button
                          className="btn btn-danger btn-sm"
                          disabled={busy[exp.id]}
                          onClick={() => handleReject(exp)}
                        >
                          {busy[exp.id] ? '…' : 'Reject'}
                        </button>
                      </>
                    )}
                    {/* Owner: delete draft */}
                    {!isManager && exp.status === 'DRAFT' && exp.user_id === activeUser?.id && (
                      <button
                        className="btn btn-ghost btn-sm"
                        disabled={busy[exp.id]}
                        onClick={() => handleDelete(exp)}
                        title="Delete"
                      >
                        🗑
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}


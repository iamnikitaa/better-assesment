import { useState } from 'react'
import axios from 'axios'
import { toast } from '../App'

/**
 * SubmitExpenseForm — creates a new DRAFT expense for the active user.
 *
 * @param {{ userId: number, onCreated: () => void }} props
 */
export default function SubmitExpenseForm({ userId, onCreated }) {
  const [title, setTitle]             = useState('')
  const [amount, setAmount]           = useState('')
  const [description, setDescription] = useState('')
  const [submitting, setSubmitting]   = useState(false)
  const [open, setOpen]               = useState(true)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      await axios.post('/api/expenses/', {
        title: title.trim(),
        amount: parseFloat(amount),
        description: description.trim() || null,
      })
      toast('Expense created as DRAFT.')
      setTitle('')
      setAmount('')
      setDescription('')
      onCreated()
    } catch (err) {
      toast(err.response?.data?.error ?? 'Failed to create expense', 'error')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="card" style={{ marginBottom: '1rem' }}>
      <div
        className="card-header"
        style={{ cursor: 'pointer', userSelect: 'none' }}
        onClick={() => setOpen((o) => !o)}
      >
        <span>➕ New Expense</span>
        <span style={{ fontSize: '0.8rem', color: '#888' }}>{open ? '▲ collapse' : '▼ expand'}</span>
      </div>

      {open && (
        <div className="card-body">
          <form onSubmit={handleSubmit}>
            <div className="form-row" style={{ marginBottom: '0.75rem' }}>
              <div className="field">
                <label>Title <span className="required">*</span></label>
                <input
                  className="input"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                  placeholder="e.g. Team Lunch"
                />
              </div>

              <div className="field">
                <label>Amount ($) <span className="required">*</span></label>
                <input
                  className="input"
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  required
                  placeholder="0.00"
                />
              </div>

              <div className="field" style={{ flex: '2 1 240px' }}>
                <label>Description</label>
                <input
                  className="input"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Optional details…"
                />
              </div>
            </div>

            <button className="btn btn-primary" type="submit" disabled={submitting}>
              {submitting ? 'Creating…' : 'Create Draft'}
            </button>
          </form>
        </div>
      )}
    </div>
  )
}


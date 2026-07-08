import React, { useState, useEffect, useCallback } from 'react';
import { formatDistanceToNow } from 'date-fns';
import StatusBadge from './StatusBadge';
import { fetchHistory } from '../api';

export default function UrlRow({ item, onDelete }) {
  const [history, setHistory] = useState(null);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [historyError, setHistoryError] = useState(null);

  const handleDelete = () => {
    if (window.confirm(`Are you sure you want to stop monitoring ${item.url}?`)) {
      onDelete(item.id);
    }
  };

  const loadHistory = useCallback(async () => {
    setLoadingHistory(true);
    setHistoryError(null);
    try {
      const data = await fetchHistory(item.id);
      setHistory(data);
    } catch (err) {
      setHistoryError(err.message);
    } finally {
      setLoadingHistory(false);
    }
  }, [item.id]);

  // Auto-refresh history when the panel is open and a new check has landed.
  // item.last_checked changes each poll cycle when the scheduler writes a
  // new Check row — using it as the trigger keeps history live without
  // requiring the user to toggle the panel closed and open again.
  useEffect(() => {
    if (showHistory) {
      loadHistory();
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showHistory, item.last_checked]);

  const handleToggleHistory = () => {
    if (showHistory) {
      setShowHistory(false);
    } else {
      setShowHistory(true);
      // loadHistory fires via the useEffect above when showHistory becomes true
    }
  };

  const formatLastChecked = (timestamp) => {
    if (!timestamp) return 'Never checked';
    try {
      // Append 'Z' so the browser parses it as UTC, not local time.
      // The backend stores naive UTC datetimes without a timezone suffix.
      const date = new Date(timestamp.endsWith('Z') ? timestamp : timestamp + 'Z');
      return `${formatDistanceToNow(date)} ago`;
    } catch {
      return 'Invalid date';
    }
  };

  return (
    <>
      <tr>
        <td>
          <div className="url-info-cell">
            <span className="url-name">{item.name}</span>
            <a href={item.url} target="_blank" rel="noopener noreferrer" className="url-link">
              {item.url}
            </a>
          </div>
        </td>
        <td>
          <StatusBadge status={item.status} />
        </td>
        <td>
          {item.response_time_ms !== null && item.response_time_ms !== undefined
            ? `${item.response_time_ms} ms`
            : '-'}
        </td>
        <td>
          {item.status_code !== null && item.status_code !== undefined
            ? item.status_code
            : '-'}
        </td>
        <td>
          <span title={item.last_checked}>{formatLastChecked(item.last_checked)}</span>
        </td>
        <td>
          <button onClick={handleToggleHistory} className="history-btn">
            {showHistory ? 'Hide History' : 'History'}
          </button>
          <button onClick={handleDelete} className="btn-danger" style={{ marginLeft: '0.5rem' }}>
            Delete
          </button>
        </td>
      </tr>
      {showHistory && (
        <tr>
          <td colSpan="6" style={{ backgroundColor: '#16181f', padding: '1rem' }}>
            <div className="history-title">Recent Checks (Last 20)</div>
            {loadingHistory && <div className="loading-state">Loading history...</div>}
            {historyError && <div className="error-banner">{historyError}</div>}
            {!loadingHistory && !historyError && history && (
              <div className="history-list">
                {history.length === 0 ? (
                  <div className="empty-state" style={{ padding: '1rem' }}>No checks recorded yet.</div>
                ) : (
                  history.map((check) => {
                    const checkDate = new Date(check.checked_at.endsWith('Z') ? check.checked_at : check.checked_at + 'Z');
                    return (
                      <div className="history-item" key={check.id}>
                        <div className="history-item-details">
                          <StatusBadge status={check.status} />
                          <span>Code: {check.status_code !== null ? check.status_code : 'N/A'}</span>
                          <span>Response: {check.response_time_ms !== null ? `${check.response_time_ms} ms` : 'N/A'}</span>
                        </div>
                        <span className="text-muted" style={{ fontSize: '0.75rem' }}>
                          {checkDate.toLocaleString()}
                        </span>
                      </div>
                    );
                  })
                )}
              </div>
            )}
          </td>
        </tr>
      )}
    </>
  );
}

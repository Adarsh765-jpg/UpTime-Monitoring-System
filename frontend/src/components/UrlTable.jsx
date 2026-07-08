import React from 'react';
import UrlRow from './UrlRow';

export default function UrlTable({ urls, onDelete }) {
  if (!urls || urls.length === 0) {
    return (
      <div className="empty-state card">
        <h3>No URLs registered yet</h3>
        <p>Enter a URL in the form above to start monitoring its uptime status.</p>
      </div>
    );
  }

  return (
    <div className="card table-container">
      <table>
        <thead>
          <tr>
            <th>Name / URL</th>
            <th>Status</th>
            <th>Response Time</th>
            <th>Code</th>
            <th>Last Checked</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {urls.map((item) => (
            <UrlRow key={item.id} item={item} onDelete={onDelete} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

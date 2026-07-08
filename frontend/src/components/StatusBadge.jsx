import React from 'react';

export default function StatusBadge({ status }) {
  const normalizedStatus = (status || 'pending').toLowerCase();
  
  let badgeClass = 'badge-pending';
  let badgeText = 'PENDING';

  if (normalizedStatus === 'up') {
    badgeClass = 'badge-up';
    badgeText = 'UP';
  } else if (normalizedStatus === 'down') {
    badgeClass = 'badge-down';
    badgeText = 'DOWN';
  }

  return (
    <span className={`badge ${badgeClass}`}>
      {badgeText}
    </span>
  );
}

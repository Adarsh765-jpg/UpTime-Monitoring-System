import React, { useState } from 'react';
import { addUrl } from '../api';

export default function AddUrlForm({ onUrlAdded }) {
  const [name, setName] = useState('');
  const [url, setUrl] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    const trimmedUrl = url.trim();
    if (!trimmedUrl) {
      setError('URL is required.');
      return;
    }

    if (!trimmedUrl.startsWith('http://') && !trimmedUrl.startsWith('https://')) {
      setError('URL must start with http:// or https://');
      return;
    }

    setIsSubmitting(true);
    try {
      const newUrl = await addUrl(name.trim() || null, trimmedUrl);
      onUrlAdded(newUrl);
      setName('');
      setUrl('');
    } catch (err) {
      setError(err.message || 'Failed to add URL.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="card">
      <h2 style={{ marginBottom: '1rem', fontSize: '1.25rem' }}>Add URL to Monitor</h2>
      <form onSubmit={handleSubmit}>
        <div className="form-row">
          <div className="form-group form-col-50">
            <label htmlFor="name-input">Friendly Name (optional)</label>
            <input
              id="name-input"
              type="text"
              placeholder="e.g. Google Search"
              value={name}
              onChange={(e) => setName(e.target.value)}
              disabled={isSubmitting}
            />
          </div>
          <div className="form-group form-col-50">
            <label htmlFor="url-input">Target URL (required)</label>
            <input
              id="url-input"
              type="url"
              placeholder="https://example.com"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              disabled={isSubmitting}
              required
            />
          </div>
        </div>

        {error && (
          <div className="error-banner" style={{ margin: '0.5rem 0 1rem 0' }}>
            {error}
          </div>
        )}

        <button type="submit" className="btn-primary" disabled={isSubmitting}>
          {isSubmitting ? 'Adding...' : 'Add URL'}
        </button>
      </form>
    </div>
  );
}

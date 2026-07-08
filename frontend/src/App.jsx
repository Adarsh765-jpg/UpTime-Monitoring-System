import React, { useEffect, useState } from 'react';
import AddUrlForm from './components/AddUrlForm';
import UrlTable from './components/UrlTable';
import { fetchUrls, deleteUrl } from './api';

export default function App() {
  const [urls, setUrls] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Initial load
  useEffect(() => {
    async function loadInitialData() {
      try {
        const data = await fetchUrls();
        setUrls(data);
      } catch (err) {
        setError(err.message || 'Failed to fetch monitored URLs.');
      } finally {
        setLoading(false);
      }
    }
    loadInitialData();
  }, []);

  // Polling setup (every 10 seconds)
  useEffect(() => {
    const intervalId = setInterval(async () => {
      try {
        const data = await fetchUrls();
        setUrls(data);
        setError(null); // Clear errors dynamically if connection recovers
      } catch (err) {
        // Log background polling error, do not overwrite the UI to keep it interactive
        console.error('Background polling fetch failed:', err);
      }
    }, 10000);

    return () => clearInterval(intervalId);
  }, []);

  const handleUrlAdded = (newUrl) => {
    // Append the newly created URL to local state
    setUrls((prev) => [...prev, newUrl]);
  };

  const handleUrlDeleted = async (id) => {
    const backupUrls = [...urls];
    // Optimistic UI update
    setUrls((prev) => prev.filter((item) => item.id !== id));

    try {
      await deleteUrl(id);
    } catch (err) {
      // Revert state if delete fails
      setUrls(backupUrls);
      alert(`Failed to delete URL: ${err.message}`);
    }
  };

  return (
    <div className="container">
      <header>
        <h1>UpTime Monitor</h1>
        <p>Lightweight service check registry and health check aggregator</p>
      </header>

      {error && (
        <div className="error-banner">
          <strong>Connection Error:</strong> {error}
        </div>
      )}

      {loading ? (
        <div className="loading-state card">
          <p>Loading registered URLs...</p>
        </div>
      ) : (
        <>
          <AddUrlForm onUrlAdded={handleUrlAdded} />
          <UrlTable urls={urls} onDelete={handleUrlDeleted} />
        </>
      )}
    </div>
  );
}

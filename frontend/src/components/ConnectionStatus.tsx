import { useEffect, useRef, useState } from 'react';
import { api } from '../services/api';
import './ConnectionStatus.css';

export function ConnectionStatus() {
  const [status, setStatus] = useState<'checking' | 'connected' | 'disconnected'>('checking');
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const activeControllerRef = useRef<AbortController | null>(null);

  const checkConnection = async () => {
    activeControllerRef.current?.abort();
    const controller = new AbortController();
    activeControllerRef.current = controller;
    try {
      await api.healthCheck(controller.signal);
      if (controller.signal.aborted) return;
      setStatus('connected');
    } catch {
      if (controller.signal.aborted) return;
      setStatus('disconnected');
    }
    if (!controller.signal.aborted) setLastChecked(new Date());
  };

  useEffect(() => {
    checkConnection();
    const interval = setInterval(checkConnection, 30000);
    return () => {
      clearInterval(interval);
      activeControllerRef.current?.abort();
    };
  }, []);

  const statusConfig = {
    checking: { label: 'Checking...', className: 'status-checking' },
    connected: { label: 'Connected', className: 'status-connected' },
    disconnected: { label: 'Disconnected', className: 'status-disconnected' }
  };

  const config = statusConfig[status];

  return (
    <div className={`connection-status ${config.className}`} role="status" aria-live="polite">
      <span className="status-indicator" aria-hidden="true"></span>
      <span className="status-label">{config.label}</span>
      {lastChecked && (
        <span className="status-time" title={lastChecked.toLocaleString()}>
          Updated {formatTimeAgo(lastChecked)}
        </span>
      )}
      <button
        className="status-refresh"
        onClick={checkConnection}
        disabled={status === 'checking'}
        aria-label="Refresh connection status"
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M23 4v6h-6"/>
          <path d="M1 20v-6h6"/>
          <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/>
        </svg>
      </button>
    </div>
  );
}

function formatTimeAgo(date: Date): string {
  const seconds = Math.floor((Date.now() - date.getTime()) / 1000);
  if (seconds < 60) return 'just now';
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  return `${hours}h ago`;
}

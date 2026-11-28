import React, { createContext, useContext, useEffect, useState, useRef, useCallback } from 'react';
import { acknowledgeAlert } from '../services/api';

const WebSocketContext = createContext(null);

export const useWebSocket = () => useContext(WebSocketContext);

const MAX_HISTORY = 60; // Keep last 60 messages
const MAX_ALERTS = 50;

// Programmatic warning siren synthesis using Web Audio API
const triggerAudioAlarm = () => {
  try {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) return;

    const audioCtx = new AudioContextClass();
    
    // Play a pulsing siren sound (frequency modulation)
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    
    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(500, audioCtx.currentTime);
    
    // Siren oscillation sweep: 500Hz -> 900Hz -> 500Hz
    osc.frequency.linearRampToValueAtTime(900, audioCtx.currentTime + 0.3);
    osc.frequency.linearRampToValueAtTime(500, audioCtx.currentTime + 0.6);
    osc.frequency.linearRampToValueAtTime(900, audioCtx.currentTime + 0.9);
    osc.frequency.linearRampToValueAtTime(500, audioCtx.currentTime + 1.2);

    // Fade out volume gracefully
    gain.gain.setValueAtTime(0.25, audioCtx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 1.4);

    osc.connect(gain);
    gain.connect(audioCtx.destination);
    
    osc.start();
    osc.stop(audioCtx.currentTime + 1.5);
  } catch (e) {
    console.warn('[AUDIO] Browser AudioContext blocked play permission:', e);
  }
};

// Dispatch HTML5 OS browser alert notification
const triggerBrowserNotification = (nodeId, severity, message) => {
  if ('Notification' in window) {
    if (Notification.permission === 'granted') {
      new Notification(`IGNIS CONTROL: [${severity}] ALERT`, {
        body: `Node ID: ${nodeId}. Info: ${message}`,
      });
    } else if (Notification.permission !== 'denied') {
      Notification.requestPermission().then(permission => {
        if (permission === 'granted') {
          new Notification(`IGNIS CONTROL: [${severity}] ALERT`, {
            body: `Node ID: ${nodeId}. Info: ${message}`,
          });
        }
      });
    }
  }
};

export const WebSocketProvider = ({ children }) => {
  const [isConnected, setIsConnected] = useState(false);
  const [latestMessage, setLatestMessage] = useState(null);
  const [nodeDataMap, setNodeDataMap] = useState({});
  const [messageHistory, setMessageHistory] = useState([]);
  const [alertFeed, setAlertFeed] = useState([]);
  const [activePopupAlert, setActivePopupAlert] = useState(null);
  
  const wsRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);

  // Request browser notification permissions on mount
  useEffect(() => {
    if ('Notification' in window && Notification.permission === 'default') {
      Notification.requestPermission();
    }
  }, []);

  const connect = useCallback(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = window.location.host;
    const token = import.meta.env.VITE_WS_TOKEN || 'ignis_secret_ws_token';
    const wsUrl = `${protocol}//${host}/api/v1/ws?token=${encodeURIComponent(token)}`;

    console.log(`[WS] Connecting to ${wsUrl}`);
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log('[WS] Connected');
      setIsConnected(true);
    };

    ws.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);

        // Heartbeat ping from server
        if (payload.type === 'ping') {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: 'pong' }));
          }
          return;
        }

        const timestamp = new Date().toISOString();
        const enriched = { ...payload, _receivedAt: timestamp };

        // Handle specific high-severity alert events
        if (payload.type === 'alert_event') {
          // Play programmatic warning sound
          triggerAudioAlarm();

          // Dispatch native browser notification
          triggerBrowserNotification(payload.node_id, payload.severity, payload.message);

          // Set active popup modal
          setActivePopupAlert(enriched);

          // Add to alert list locally
          setAlertFeed(prev => {
            const exists = prev.some(a => a.id === payload.id);
            if (exists) return prev;
            const alert = {
              id: payload.id || `${payload.node_id}-${Date.now()}`,
              node_id: payload.node_id,
              severity: payload.severity,
              message: payload.message,
              timestamp,
              temperature: 45.0, // default placeholder
              smoke_ppm: 85.0,
              is_acknowledged: payload.is_acknowledged || false
            };
            return [alert, ...prev].slice(0, MAX_ALERTS);
          });
          return;
        }

        // Handle alert acknowledgement events from server
        if (payload.type === 'alert_acknowledged') {
          setAlertFeed(prev => prev.map(a => (
            a.id === payload.alert_id
              ? {
                  ...a,
                  is_acknowledged: true,
                  acknowledged_at: payload.acknowledged_at,
                  acknowledged_by: payload.acknowledged_by
                }
              : a
          )));
          if (activePopupAlert && activePopupAlert.id === payload.alert_id) {
            setActivePopupAlert(null);
          }
          return;
        }

        // Update latest message
        setLatestMessage(enriched);

        // Update per-node data map
        if (payload.type === 'telemetry_update' && Array.isArray(payload.nodes)) {
          setNodeDataMap(prev => {
            const next = { ...prev };
            payload.nodes.forEach(node => {
              next[node.id] = {
                ...node,
                node_id: node.id,
                scenario: payload.scenario,
                _receivedAt: timestamp
              };
            });
            return next;
          });

          // Check each node for alert status
          payload.nodes.forEach(node => {
            if (node.fuzzy_risk && node.fuzzy_risk !== 'Low') {
              setAlertFeed(prev => {
                const exists = prev.some(a => a.node_id === node.id && a.severity === node.fuzzy_risk);
                if (exists) return prev;
                const alert = {
                  id: `${node.id}-${Date.now()}`,
                  node_id: node.id,
                  severity: node.fuzzy_risk,
                  prevention_status: node.prevention_status,
                  confidence: node.fuzzy_confidence || 0.85,
                  temperature: node.temperature,
                  smoke_ppm: node.smoke_ppm,
                  timestamp,
                  message: `${node.fuzzy_risk} risk detected at ${node.name} — ${node.prevention_status}`
                };
                const updated = [alert, ...prev];
                return updated.length > MAX_ALERTS
                  ? updated.slice(0, MAX_ALERTS)
                  : updated;
              });
            }
          });
        } else if (payload.node_id) {
          // Fallback/Legacy single-node format
          setNodeDataMap(prev => ({
            ...prev,
            [payload.node_id]: enriched
          }));

          if (payload.fuzzy_risk && payload.fuzzy_risk !== 'Low') {
            setAlertFeed(prev => {
              const exists = prev.some(a => a.node_id === payload.node_id && a.severity === payload.fuzzy_risk);
              if (exists) return prev;
              const alert = {
                id: `${payload.node_id}-${Date.now()}`,
                node_id: payload.node_id,
                severity: payload.fuzzy_risk,
                prevention_status: payload.prevention_status,
                confidence: payload.confidence || 0.85,
                temperature: payload.temperature,
                smoke_ppm: payload.smoke_ppm,
                timestamp,
                message: `${payload.fuzzy_risk} risk detected — ${payload.prevention_status}`
              };
              const updated = [alert, ...prev];
              return updated.length > MAX_ALERTS
                ? updated.slice(0, MAX_ALERTS)
                : updated;
            });
          }
        }

        // Append to time-series history (capped)
        setMessageHistory(prev => {
          const updated = [...prev, enriched];
          return updated.length > MAX_HISTORY
            ? updated.slice(updated.length - MAX_HISTORY)
            : updated;
        });
      } catch (e) {
        console.error('[WS] Parse error:', e);
      }
    };

    ws.onclose = (event) => {
      if (event.code === 1008) {
        console.warn('[WS] Closed with code 1008 (Policy Violation / Unauthorized / Cap reached):', event.reason);
      }
      console.log('[WS] Disconnected. Reconnecting in 3s...');
      setIsConnected(false);
      reconnectTimeoutRef.current = setTimeout(connect, 3000);
    };

    ws.onerror = (err) => {
      console.error('[WS] Error:', err);
      ws.close();
    };
  }, []);

  useEffect(() => {
    connect();
    return () => {
      if (wsRef.current) wsRef.current.close();
      if (reconnectTimeoutRef.current) clearTimeout(reconnectTimeoutRef.current);
    };
  }, [connect]);

  const send = useCallback((data) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data));
    }
  }, []);

  const acknowledgeAlertHandler = async (alertId, operator = 'Operator') => {
    try {
      await acknowledgeAlert(alertId, operator);
      setAlertFeed(prev => prev.map(a => (
        a.id === alertId
          ? {
              ...a,
              is_acknowledged: true,
              acknowledged_at: new Date().toISOString(),
              acknowledged_by: operator
            }
          : a
      )));
      if (activePopupAlert && activePopupAlert.id === alertId) {
        setActivePopupAlert(null);
      }
    } catch (e) {
      console.error('[ALERT-ACK] Failed to acknowledge alert:', e);
    }
  };

  return (
    <WebSocketContext.Provider value={{
      isConnected,
      latestMessage,
      nodeDataMap,
      messageHistory,
      alertFeed,
      activePopupAlert,
      setActivePopupAlert,
      acknowledgeAlertHandler,
      send
    }}>
      {children}
    </WebSocketContext.Provider>
  );
};

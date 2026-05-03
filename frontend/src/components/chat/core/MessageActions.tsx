'use client';

import React, { useState } from 'react';
import { evaluateMessage } from '@/lib/api';
import type { ChatActionType, ChatAction, RuntimeResponse } from '@/types/chat-core';

const VIEW_CORE_URL = process.env.NEXT_PUBLIC_VIEW_CORE_URL ?? 'http://localhost:5173';

const ACTION_CONFIG: Record<ChatActionType, { label: string; icon: string; color: string }> = {
  convert_to_decision:    { label: 'Decision化',             icon: '📋', color: '#5865f2' },
  approve:                { label: '承認',                    icon: '✅', color: '#3ba55d' },
  reject:                 { label: '却下',                    icon: '❌', color: '#ed4245' },
  request_revision:       { label: '修正依頼',                icon: '📝', color: '#faa61a' },
  execute:                { label: '実行',                    icon: '⚡', color: '#faa61a' },
  send_to_studio:         { label: 'Studioへ',               icon: '🎨', color: '#3ba55d' },
  escalate:               { label: 'エスカレ',                icon: '🔺', color: '#ed4245' },
  send_signal_to_runtime: { label: 'Send Signal to Runtime', icon: '🚀', color: '#9b59b6' },
};

interface TraceModal {
  trace_id: string;
  decision_id?: string | null;
}

interface Toast {
  message: string;
  ok: boolean;
}

interface Props {
  messageId: number;
  actionSlots: ChatActionType[];
  onAction: (action: ChatAction) => void;
}

export function MessageActions({ messageId, actionSlots, onAction }: Props) {
  const [loading, setLoading] = useState(false);
  const [traceModal, setTraceModal] = useState<TraceModal | null>(null);
  const [toast, setToast] = useState<Toast | null>(null);

  function showToast(message: string, ok: boolean) {
    setToast({ message, ok });
    setTimeout(() => setToast(null), 4000);
  }

  async function sendSignalToRuntime() {
    setLoading(true);
    try {
      const data: RuntimeResponse = await evaluateMessage(messageId);
      const traceId = data.trace_id;
      if (traceId) {
        setTraceModal({ trace_id: traceId, decision_id: data.decision_id });
      }
      showToast('Decision evaluated in Runtime', true);
    } catch {
      showToast('Runtime unavailable', false);
    } finally {
      setLoading(false);
    }
  }

  if (actionSlots.length === 0) return null;

  return (
    <>
      <div style={{ display: 'flex', gap: 4, marginTop: 4, flexWrap: 'wrap' }}>
        {actionSlots.map((actionType) => {
          const cfg = ACTION_CONFIG[actionType];
          const isRuntime = actionType === 'send_signal_to_runtime';
          return (
            <button
              key={actionType}
              disabled={isRuntime && loading}
              onClick={() => {
                if (isRuntime) {
                  sendSignalToRuntime();
                  return;
                }
                onAction({ type: actionType, label: cfg.label, icon: cfg.icon, messageId });
              }}
              style={{
                padding: '2px 8px',
                borderRadius: 10,
                border: `1px solid ${cfg.color}44`,
                background: `${cfg.color}11`,
                color: cfg.color,
                cursor: isRuntime && loading ? 'not-allowed' : 'pointer',
                fontSize: 10,
                fontWeight: 500,
                display: 'flex',
                alignItems: 'center',
                gap: 3,
                transition: 'all 0.15s',
                opacity: isRuntime && loading ? 0.6 : 1,
              }}
              title={cfg.label}
            >
              <span>{cfg.icon}</span>
              <span>{isRuntime && loading ? 'Sending…' : cfg.label}</span>
            </button>
          );
        })}
      </div>

      {/* Trace Modal */}
      {traceModal && (
        <div
          style={{
            position: 'fixed', inset: 0, zIndex: 1000,
            background: 'rgba(0,0,0,0.55)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
          }}
          onClick={() => setTraceModal(null)}
        >
          <div
            style={{
              background: '#1e1f22',
              border: '1px solid #3a3b3f',
              borderRadius: 10,
              padding: '24px 28px',
              minWidth: 320,
              maxWidth: 480,
              boxShadow: '0 8px 32px rgba(0,0,0,0.5)',
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <p style={{ margin: '0 0 6px', color: '#fff', fontSize: 15, fontWeight: 600 }}>
              Decision evaluated. View trace?
            </p>
            <p style={{ margin: '0 0 4px', color: '#b0b3b8', fontSize: 11 }}>
              trace_id: <code style={{ color: '#9b59b6' }}>{traceModal.trace_id}</code>
            </p>
            {traceModal.decision_id && (
              <p style={{ margin: '0 0 16px', color: '#b0b3b8', fontSize: 11 }}>
                decision_id: <code style={{ color: '#5865f2' }}>{traceModal.decision_id}</code>
              </p>
            )}
            <div style={{ display: 'flex', gap: 8, marginTop: 16 }}>
              <button
                onClick={() => {
                  window.open(
                    `${VIEW_CORE_URL}?trace_id=${traceModal.trace_id}`,
                    '_blank',
                    'noopener,noreferrer',
                  );
                  setTraceModal(null);
                }}
                style={{
                  padding: '6px 16px',
                  borderRadius: 6,
                  border: 'none',
                  background: '#9b59b6',
                  color: '#fff',
                  fontWeight: 600,
                  fontSize: 13,
                  cursor: 'pointer',
                }}
              >
                Open in Studio
              </button>
              <button
                onClick={() => setTraceModal(null)}
                style={{
                  padding: '6px 16px',
                  borderRadius: 6,
                  border: '1px solid #3a3b3f',
                  background: 'transparent',
                  color: '#b0b3b8',
                  fontSize: 13,
                  cursor: 'pointer',
                }}
              >
                Dismiss
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Toast */}
      {toast && (
        <div
          style={{
            position: 'fixed',
            bottom: 24,
            right: 24,
            zIndex: 1100,
            background: toast.ok ? '#2d4a35' : '#4a2d2d',
            border: `1px solid ${toast.ok ? '#3ba55d44' : '#ed424544'}`,
            color: toast.ok ? '#57f287' : '#ed4245',
            padding: '10px 18px',
            borderRadius: 8,
            fontSize: 13,
            fontWeight: 500,
            boxShadow: '0 4px 16px rgba(0,0,0,0.4)',
            pointerEvents: 'none',
          }}
        >
          {toast.message}
        </div>
      )}
    </>
  );
}

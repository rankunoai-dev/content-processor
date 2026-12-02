/**
 * Browser push notifications for human-in-the-loop reviews and approvals.
 *
 * Uses the standard Web Notification API so multiple human reviewers with the app open
 * receive a desktop/browser alert whenever a run is waiting for approval (`ready`),
 * hits a block/CAPTCHA/Bright Data escalation gate, or finishes.
 */
import { BellFilled, BellOutlined } from '@ant-design/icons';
import { Badge, Button, Tooltip } from 'antd';
import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSharedQueue, type QueueItem } from '../api/projects';
import { PUSH_NOTIFICATIONS } from '../vocabulary';

const STORAGE_KEY = 'cp.pushNotifications.enabled';
const NEEDS_HUMAN = /\b(approv|captcha|blocked|bright ?data|escalat|login|sign ?in|turn)\b/i;

function notificationsSupported(): boolean {
  return typeof window !== 'undefined' && 'Notification' in window;
}

function notifyHuman(
  title: string,
  body: string,
  onClick?: () => void,
  tag?: string,
): boolean {
  if (!notificationsSupported() || Notification.permission !== 'granted') {
    return false;
  }
  const n = new Notification(title, { body, tag });
  if (onClick) {
    n.onclick = () => {
      window.focus();
      onClick();
      n.close();
    };
  }
  return true;
}

function attentionReason(item: QueueItem): string | null {
  const r = item.run;
  if (r.status === 'ready') {
    return 'ready';
  }
  if (r.message && NEEDS_HUMAN.test(r.message)) {
    return `gate:${r.message}`;
  }
  return null;
}

export function PushNotificationBell() {
  const navigate = useNavigate();
  const supported = notificationsSupported();
  const [permission, setPermission] = useState<NotificationPermission>(() =>
    supported ? Notification.permission : 'denied',
  );
  const [enabled, setEnabled] = useState<boolean>(() => {
    try {
      return localStorage.getItem(STORAGE_KEY) !== 'false';
    } catch {
      return true;
    }
  });

  const active = supported && permission === 'granted' && enabled;
  // Only someone who switched alerts on asks for the queue: every other page stays quiet.
  const queue = useSharedQueue(active);
  const seen = useRef<Set<string>>(new Set());

  const readyCount = queue.data?.ready.length ?? 0;

  useEffect(() => {
    if (!active || !queue.data) return;

    const all: QueueItem[] = [
      ...queue.data.running,
      ...queue.data.ready,
      ...queue.data.waiting,
    ];

    for (const item of all) {
      const reason = attentionReason(item);
      if (!reason) continue;
      const key = `${item.run.run_id}:${reason}`;
      if (seen.current.has(key)) continue;
      seen.current.add(key);

      const title =
        reason === 'ready'
          ? PUSH_NOTIFICATIONS.readyTitle(item.project_name)
          : PUSH_NOTIFICATIONS.attentionTitle(item.project_name);
      const body =
        reason === 'ready'
          ? PUSH_NOTIFICATIONS.readyBody(item.site_name)
          : item.run.message || PUSH_NOTIFICATIONS.attentionBody(item.site_name);
      const target = `/projects/${encodeURIComponent(item.run.project_id)}?site=${encodeURIComponent(item.run.site_id)}&view=scrape`;
      notifyHuman(title, body, () => navigate(target), key);
    }
  }, [active, queue.data, navigate]);

  async function toggle() {
    if (!supported) return;
    if (permission !== 'granted') {
      const result = await Notification.requestPermission();
      setPermission(result);
      if (result === 'granted') {
        setEnabled(true);
        try {
          localStorage.setItem(STORAGE_KEY, 'true');
        } catch {
          // ignore storage restrictions
        }
        notifyHuman(PUSH_NOTIFICATIONS.enabledTitle, PUSH_NOTIFICATIONS.enabledBody);
      }
      return;
    }
    const next = !enabled;
    setEnabled(next);
    try {
      localStorage.setItem(STORAGE_KEY, String(next));
    } catch {
      // ignore storage restrictions
    }
  }

  const tooltip = !supported
    ? PUSH_NOTIFICATIONS.unsupported
    : permission === 'denied'
      ? PUSH_NOTIFICATIONS.blocked
      : active
        ? PUSH_NOTIFICATIONS.on
        : PUSH_NOTIFICATIONS.off;

  return (
    <Tooltip title={tooltip}>
      <Badge count={readyCount} size="small" offset={[-4, 4]}>
        <Button
          type="text"
          icon={active ? <BellFilled style={{ color: '#1677ff' }} /> : <BellOutlined />}
          aria-label={PUSH_NOTIFICATIONS.ariaLabel}
          disabled={!supported || permission === 'denied'}
          onClick={() => void toggle()}
        />
      </Badge>
    </Tooltip>
  );
}

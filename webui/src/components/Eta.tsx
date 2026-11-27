/**
 * ETAs on screen, so a long job never looks stuck: a countdown while it runs ("about 2
 * minutes left", then "taking longer than usual" once past its estimate) and a hint
 * next to the buttons that start slow jobs ("usually about 20 seconds").
 */
import { ClockCircleOutlined } from '@ant-design/icons';
import { Tooltip, Typography } from 'antd';
import { useEffect, useRef, useState } from 'react';
import { useEta } from '../api/eta';
import { ETA } from '../vocabulary';

/** Plain words for a number of seconds, like the server's labels. */
function etaWords(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  if (s < 10) return ETA.fewSeconds;
  if (s < 60) return ETA.seconds(Math.round(s / 5) * 5);
  const minutes = Math.round(s / 60);
  if (minutes < 60) return ETA.minutes(minutes);
  const hours = Math.round((s / 3600) * 10) / 10;
  return ETA.hours(hours);
}

/** Seconds since `since` (a date string or epoch ms), re-read every second. */
function useElapsed(since: string | number | null): number {
  const start = since === null ? null : typeof since === 'number' ? since : Date.parse(since);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (start === null) return undefined;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [start]);
  return start === null || Number.isNaN(start) ? 0 : Math.max(0, (now - start) / 1000);
}

/**
 * The time left of a job that should take `seconds` from `since`; with no `since`,
 * `seconds` is the time left now (counted down from when it was shown).
 */
export function Countdown({ seconds, since = null, basis }: { seconds: number; since?: string | number | null; basis?: string }) {
  const shownAt = useRef(Date.now());
  const elapsed = useElapsed(since ?? shownAt.current);
  const left = seconds - elapsed;
  const text = left > 0 ? ETA.left(etaWords(left)) : ETA.longer;
  return (
    <Tooltip title={basis}>
      <Typography.Text type={left > 0 ? 'secondary' : 'warning'} role="status" aria-live="polite">
        <ClockCircleOutlined /> {text}
      </Typography.Text>
    </Tooltip>
  );
}

/** A fixed ETA line ("ETA: about 3 minutes"). */
export function EtaLine({ label, basis, plain = false }: { label: string; basis?: string; plain?: boolean }) {
  if (!label) return null;
  return (
    <Tooltip title={basis}>
      <Typography.Text type="secondary">
        <ClockCircleOutlined /> {plain ? label : ETA.eta(label)}
      </Typography.Text>
    </Tooltip>
  );
}

function basisText(samples: number): string {
  return samples > 0 ? ETA.measured(samples) : ETA.starting;
}

/**
 * Next to a button that starts a slow job of `kind`: "usually about X" while idle, a
 * countdown from the click while `pending`.
 */
export function ActionEta({ kind, units = 1, pending }: { kind: string; units?: number; pending: boolean }) {
  const eta = useEta(kind, units);
  const [since, setSince] = useState<number | null>(null);
  useEffect(() => {
    setSince(pending ? Date.now() : null);
  }, [pending]);
  if (!eta.data) return null;
  const basis = basisText(eta.data.samples);
  if (pending && since !== null) return <Countdown seconds={eta.data.seconds} since={since} basis={basis} />;
  return (
    <Tooltip title={basis}>
      <Typography.Text type="secondary">
        <ClockCircleOutlined /> {ETA.usually(eta.data.label)}
      </Typography.Text>
    </Tooltip>
  );
}

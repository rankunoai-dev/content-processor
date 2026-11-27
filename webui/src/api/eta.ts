/**
 * Time estimates (ETAs): how long a kind of job usually takes on this app, measured from
 * the last runs (or a cautious starting value), from `GET /api/eta`.
 */
import { useQuery } from '@tanstack/react-query';
import { moduleRequest } from './research';

export interface Estimate {
  kind: string;
  units: number;
  /** What one unit is: websites, pages, files, runs ... */
  unit: string;
  seconds: number;
  /** "about 40 seconds" */
  label: string;
  /** measured on this app, or the starting default */
  basis: string;
  /** Measurements the estimate is the median of (0: the default). */
  samples: number;
}

export const etaApi = {
  one: (kind: string, units: number, signal?: AbortSignal) =>
    moduleRequest<Estimate>(`/api/eta?${new URLSearchParams({ kind, units: String(units) }).toString()}`, { signal }),
};

export const etaKey = (kind: string | null, units: number) => ['eta', kind, units] as const;

/** The estimate for `kind` (null: no query), refreshed at most once a minute. */
export function useEta(kind: string | null, units = 1) {
  return useQuery({
    queryKey: etaKey(kind, units),
    queryFn: ({ signal }) => etaApi.one(kind ?? '', Math.max(units, 0), signal),
    enabled: kind !== null,
    staleTime: 60_000,
    retry: false,
  });
}

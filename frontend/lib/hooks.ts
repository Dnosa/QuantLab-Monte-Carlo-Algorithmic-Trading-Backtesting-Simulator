'use client';

import { useCallback, useEffect, useState } from "react";
import api from "@/lib/api";
import type { BacktestRun, Dataset, DatasetList, PropProfile } from "@/lib/types";

interface Loaded<T> {
  items: T[];
  loading: boolean;
  error: string | null;
  reload: () => Promise<void>;
}

function useList<T>(fetcher: () => Promise<T[]>): Loaded<T> {
  const [items, setItems] = useState<T[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      setItems(await fetcher());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load");
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const result = await fetcher();
        if (!cancelled) {
          setItems(result);
          setError(null);
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : "Failed to load");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return { items, loading, error, reload };
}

export const useDatasets = (): Loaded<Dataset> =>
  useList<Dataset>(async () => (await api.get<DatasetList>("/market-data/datasets", { params: { limit: 100 } })).data.items);

export const useBacktestRuns = (): Loaded<BacktestRun> =>
  useList<BacktestRun>(async () => (await api.get<BacktestRun[]>("/backtests", { params: { limit: 100 } })).data);

export const usePropProfiles = (): Loaded<PropProfile> =>
  useList<PropProfile>(async () => (await api.get<PropProfile[]>("/prop-firm/profiles")).data);

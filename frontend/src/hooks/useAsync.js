import { useCallback, useEffect, useRef, useState } from "react";
import { errorMessage } from "../services/api";

/** Run an async loader on mount (and when deps change); exposes data, error, loading and reload. */
export function useAsync(loader, deps = []) {
  const [state, setState] = useState({ data: null, error: "", loading: true });
  const mounted = useRef(true);

  const run = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: "" }));
    try {
      const data = await loader();
      if (mounted.current) setState({ data, error: "", loading: false });
    } catch (err) {
      if (mounted.current) setState({ data: null, error: errorMessage(err), loading: false });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    mounted.current = true;
    run();
    return () => {
      mounted.current = false;
    };
  }, [run]);

  return { ...state, reload: run, setData: (data) => setState((s) => ({ ...s, data })) };
}

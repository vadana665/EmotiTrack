import { useEffect, useState } from "react";
import { api } from "../services/api";

/** Backend status (demo mode, which models are active). Fails quietly. */
export function useHealth() {
  const [health, setHealth] = useState(null);
  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
  }, []);
  return health;
}

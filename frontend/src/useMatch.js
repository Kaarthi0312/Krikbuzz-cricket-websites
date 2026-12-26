import { useEffect, useState } from "react";
import { api } from "./api";

export function useMatch() {
  const [balls, setBalls] = useState([]);
  const [chat, setChat] = useState([]);
  const [status, setStatus] = useState("connecting");

  useEffect(() => {
    let ws, timer, since = null, tries = 0, stopped = false;
    async function connect() {
      try {
        if (since === null) {
          const { matches } = await api("/matches");
          since = Math.max(0, (matches.find((m) => m.id === "demo")?.last_seq || 0) - 30);
        }
        const { messages } = await api("/matches/demo/chat").catch(() => ({ messages: [] }));
        if (stopped) return;
        setChat(messages);
        const scheme = location.protocol === "https:" ? "wss" : "ws";
        ws = new WebSocket(`${scheme}://${location.host}/ws?matchId=demo&since=${since}`);
        ws.onopen = () => { tries = 0; setStatus("live"); };
        ws.onmessage = (e) => {
          const m = JSON.parse(e.data);
          if (m.type === "ball") {
            since = m.seq;
            setBalls((b) => [m, ...b].slice(0, 30));
          } else if (m.type === "commentary") {
            setBalls((b) => b.map((x) => (x.seq === m.seq ? { ...x, commentary: m.text } : x)));
          } else if (m.type === "chat") {
            setChat((c) => [...c.filter((x) => x.id !== m.id), m].slice(-50));
          }
        };
        ws.onclose = retry;
      } catch {
        retry();
      }
    }
    function retry() {
      if (stopped) return;
      setStatus("reconnecting");
      // Backoff with jitter, so fans don't all reconnect at once.
      timer = setTimeout(connect, Math.min(1000 * 2 ** tries++, 10000) + Math.random() * 1000);
    }
    connect();
    return () => { stopped = true; clearTimeout(timer); ws?.close(); };
  }, []);

  return { balls, chat, status };
}

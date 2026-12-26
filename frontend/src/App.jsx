import { useEffect, useState } from "react";
import { api } from "./api";
import { useMatch } from "./useMatch";
import History from "./History";

const readSession = () => { try { return JSON.parse(localStorage.getItem("session")); } catch { return null; } };

export default function App() {
  const [session, setSession] = useState(readSession);
  const { balls, chat, status } = useMatch();
  const [tab, setTab] = useState("Feed");
  const save = (s) => { s ? localStorage.setItem("session", JSON.stringify(s)) : localStorage.removeItem("session"); setSession(s); };
  const last = balls[0];

  return (
    <main>
      <header>
        <h1>Krikbuzz Live</h1>
        <span role="status">{status}</span>
        {session && <button onClick={() => save(null)}>Log out</button>}
      </header>
      <section className="card" aria-label="Scoreboard">
        {last ? (
          <>
            <p>{last.batting} v {last.bowling}</p>
            <p className="score">{last.score.runs}/{last.score.wickets}</p>
            <p>Innings {last.innings} · {last.score.overs} overs · RR {last.score.run_rate}</p>
            {last.chase && (
              <p><strong>{last.chase.need ? `Need ${last.chase.need} runs from ${last.chase.balls_left} balls` : "Target reached"}</strong> (target {last.chase.target})</p>
            )}
          </>
        ) : <p>Waiting for the first ball…</p>}
      </section>
      <nav>
        {["Feed", "Predict", "Chat", "Ask", "History"].map((t) => (
          <button key={t} aria-pressed={tab === t} onClick={() => setTab(t)}>{t}</button>
        ))}
      </nav>
      {tab === "Feed" && <Feed balls={balls} />}
      {tab === "History" && <History />}
      {!["Feed", "History"].includes(tab) && !session && <Login onDone={save} />}
      {tab === "Predict" && session && <Predict last={last} token={session.token} />}
      {tab === "Chat" && session && <Chat messages={chat} token={session.token} />}
      {tab === "Ask" && session && <Ask token={session.token} />}
    </main>
  );
}

function Feed({ balls }) {
  if (!balls.length) return <p>No balls yet.</p>;
  return (
    <ul>
      {balls.map((b) => (
        <li key={b.seq} className="card">
          <strong>Over {b.over} · {b.wicket ? "Wicket" : `${b.runs} run${b.runs === 1 ? "" : "s"}`} {b.extra}</strong>
          <p>{b.commentary || `${b.bowler} to ${b.batter}`}</p>
        </li>
      ))}
    </ul>
  );
}

// Runs an action and keeps its error or success message.
function useAction() {
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(false);
  async function run(e, action) {
    e.preventDefault();
    setLoading(true);
    setNote("");
    try { setNote((await action()) || ""); } catch (err) { setNote(err.message); }
    setLoading(false);
  }
  return { note, loading, run };
}

function Login({ onDone }) {
  const [isNew, setNew] = useState(false);
  const { note, loading, run } = useAction();
  return (
    <form className="card" onSubmit={(e) => run(e, async () => {
      const body = Object.fromEntries(new FormData(e.target));
      onDone(await api(`/auth/${isNew ? "signup" : "login"}`, body));
    })}>
      {isNew && <label>Name<input name="name" required /></label>}
      <label>Email<input name="email" type="email" required /></label>
      <label>Password<input name="password" type="password" required /></label>
      <button disabled={loading}>{isNew ? "Sign up" : "Log in"}</button>
      <button type="button" onClick={() => setNew(!isNew)}>{isNew ? "I have an account" : "Create an account"}</button>
      <p role="alert">{note}</p>
    </form>
  );
}

function nextOver(last) {
  if (!last) return { innings: 1, over: 1 };
  const ended = last.score.wickets >= 10 || last.chase?.need === 0 || last.chase?.balls_left === 0
    || (last.innings === 1 && last.score.overs === "20.0");
  if (!ended && last.over >= 20) return { innings: last.innings, over: 20 };
  return ended ? { innings: 3 - last.innings, over: 1 } : { innings: last.innings, over: last.over + 1 };
}

function Predict({ last, token }) {
  const { note, loading, run } = useAction();
  const [rows, setRows] = useState(null);
  const next = nextOver(last);
  useEffect(() => {
    api("/matches/demo/leaderboard").then((d) => setRows(d.leaderboard)).catch(() => setRows([]));
  }, [next.over, note]);
  return (
    <>
      <div className="card">
        <h2>Runs in innings {next.innings}, over {next.over}?</h2>
        {["0-5", "6-10", "11+"].map((bucket) => (
          <button key={bucket} disabled={loading} onClick={(e) => run(e, async () => {
            await api("/matches/demo/predictions", { ...next, bucket }, token);
            return `Saved: ${bucket} for over ${next.over}`;
          })}>{bucket}</button>
        ))}
        <p role="status">{note}</p>
      </div>
      <h2>Leaderboard</h2>
      {!rows ? <p>Loading…</p> : !rows.length ? <p>No predictions yet.</p> : (
        <ol>{rows.map((r) => <li key={r.rank}>{r.name}: {r.points} points</li>)}</ol>
      )}
    </>
  );
}

function Chat({ messages, token }) {
  const [text, setText] = useState("");
  const { note, loading, run } = useAction();
  return (
    <>
      <ul aria-live="polite">
        {messages.map((m) => <li key={m.id}><strong>{m.name}:</strong> {m.text}</li>)}
      </ul>
      {!messages.length && <p>No messages yet. Say hello!</p>}
      <form onSubmit={(e) => run(e, async () => { await api("/matches/demo/chat", { text }, token); setText(""); })}>
        <label>Message<input value={text} maxLength={300} required onChange={(e) => setText(e.target.value)} /></label>
        <button disabled={loading}>Send</button>
        <p role="alert">{note}</p>
      </form>
    </>
  );
}

function Ask({ token }) {
  const [question, setQuestion] = useState("");
  const { note, loading, run } = useAction();
  return (
    <form className="card" onSubmit={(e) => run(e, async () => (await api("/matches/demo/ask", { question }, token)).answer)}>
      <label>Ask the match<input value={question} maxLength={200} required placeholder="Who is the top scorer?"
        onChange={(e) => setQuestion(e.target.value)} /></label>
      <button disabled={loading}>{loading ? "Checking…" : "Ask"}</button>
      <p role="status">{note}</p>
    </form>
  );
}

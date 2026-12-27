import { useEffect, useState } from "react";
import { api } from "./api";
import { useMatch } from "./useMatch";
import History from "./History";

const readSession = () => { try { return JSON.parse(localStorage.getItem("session")); } catch { return null; } };

export default function App() {
  const [session, setSession] = useState(readSession);
  const { balls, chat, status } = useMatch();
  const [tab, setTab] = useState("Live");
  const save = (s) => { s ? localStorage.setItem("session", JSON.stringify(s)) : localStorage.removeItem("session"); setSession(s); };
  const last = balls[0];
  const chase = last?.chase;

  return (
    <main>
      <header>
        <span className="logo" aria-hidden="true">🏏</span>
        <h1>Krikbuzz Live<small>match: demo</small></h1>
        <span role="status" className={status === "live" ? "pill" : "pill off"}>{status}{status === "live" && last ? ` · #${last.seq}` : ""}</span>
        <button className="chip" onClick={() => setTab("History")}>History</button>
        {session && <button className="chip" onClick={() => save(null)}>Log out</button>}
      </header>
      {status === "reconnecting" && <p className="banner">Reconnecting{last ? ` · Catching up from seq #${last.seq}` : ""}</p>}
      <section className="board" aria-label="Live scoreboard">
        {last ? (
          <>
            <div className="row muted"><span>T20 · Demo match</span>
              <span className="mono">CRR {last.score.run_rate}{chase?.balls_left > 0 && ` · RRR ${(chase.need * 6 / chase.balls_left).toFixed(2)}`}</span></div>
            <div className="teams">
              <div><span className="muted">{last.bowling}</span><p className="mid">{chase ? chase.target - 1 : "Yet to bat"}</p></div>
              <div className="right"><span>● {last.batting} · Batting</span><p className="big">{last.score.runs}/{last.score.wickets} <span className="muted mono">({last.score.overs})</span></p></div>
            </div>
            <div className="row line"><span>{chase ? (chase.need ? `${last.batting} need ${chase.need} runs in ${chase.balls_left} balls` : `${last.batting} reached the target`) : "First innings"}</span>
              <details><summary>Crease</summary>{last.batter} · bowling {last.bowler}</details></div>
          </>
        ) : <p>Waiting for the first ball…</p>}
      </section>
      <nav aria-label="Match centre sections">
        {["Live", "Predict", "Chat", "Ask"].map((t) => (
          <button key={t} aria-pressed={tab === t} onClick={() => setTab(t)}>{t}</button>
        ))}
      </nav>
      <Summary innings={last?.innings} />
      {tab === "Live" && (
        <>
          {session && last && <Predict last={last} token={session.token} quick />}
          <div className="row"><h2>Ball-by-ball commentary</h2><small>AI · Grounded in ball data</small></div>
          <Feed balls={balls} />
        </>
      )}
      {tab === "History" && <History />}
      {["Predict", "Chat", "Ask"].includes(tab) && !session && <Login onDone={save} />}
      {tab === "Predict" && session && <Predict last={last} token={session.token} />}
      {tab === "Chat" && session && <Chat messages={chat} token={session.token} />}
      {tab === "Ask" && session && <Ask token={session.token} />}
    </main>
  );
}

function Feed({ balls }) {
  if (!balls.length) return <p>No balls yet.</p>;
  return (
    <ul className="ball-list">
      {balls.map((b) => (
        <li key={b.seq} className="card">
          <div className="row">
            <span className="ballhead"><span className={`badge ${b.wicket ? "out" : b.runs >= 4 ? "hot" : ""}`} aria-hidden="true">{b.wicket ? "W" : b.runs}</span>
              <strong>{b.wicket ? "Wicket" : `${b.runs} run${b.runs === 1 ? "" : "s"}`} {b.extra}</strong></span>
            <small className="mono">{b.score.overs} ov</small>
          </div>
          <p>{b.commentary || `${b.bowler} to ${b.batter}`}</p>
          {b.commentary && <small>{b.bowler} to {b.batter}</small>}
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

function Predict({ last, token, quick }) {
  const { note, loading, run } = useAction();
  const [rows, setRows] = useState(null);
  const [pick, setPick] = useState("6-10");
  const next = nextOver(last);
  useEffect(() => {
    if (!quick) api("/matches/demo/leaderboard").then((d) => setRows(d.leaderboard)).catch(() => setRows([]));
  }, [next.over, note, quick]);
  return (
    <>
      <form className="card" onSubmit={(e) => run(e, async () => {
        await api("/matches/demo/predictions", { ...next, bucket: pick }, token);
        return `Locked in: ${pick} for over ${next.over}`;
      })}>
        <h2>⚡ Predict over {next.over} runs</h2>
        <small>One prediction per fan per over</small>
        <div className="buckets" role="group" aria-label={`Over ${next.over} runs bucket`}>
          {["0-5", "6-10", "11+"].map((b) => <button type="button" key={b} aria-pressed={pick === b} onClick={() => setPick(b)}>{b}</button>)}
        </div>
        <div className="row"><small>+10 exact · +3 adjacent</small><button disabled={loading}>Lock prediction</button></div>
        <p role="status">{note}</p>
      </form>
      {!quick && (
        <section className="card">
          <h2>Leaderboard</h2>
          {!rows ? <p>Loading…</p> : !rows.length ? <p>No predictions yet.</p> : (
            <ul>{rows.map((r) => <li key={r.rank} className="row"><span>{r.rank}. {r.name}</span><strong className="mono">{r.points} pts</strong></li>)}</ul>
          )}
        </section>
      )}
    </>
  );
}

function Chat({ messages, token }) {
  const [text, setText] = useState("");
  const { note, loading, run } = useAction();
  return (
    <>
      <div className="notice"><span>AI moderation active</span><span className="mono">Limit: 5 / 10s</span></div>
      <ul aria-live="polite">
        {messages.map((m) => <li key={m.id} className="card"><strong>{m.name}</strong><p>{m.text}</p></li>)}
      </ul>
      {!messages.length && <p>No messages yet. Say hello!</p>}
      <form onSubmit={(e) => run(e, async () => { await api("/matches/demo/chat", { text }, token); setText(""); })}>
        <label>Message<input value={text} maxLength={300} required onChange={(e) => setText(e.target.value)} /></label>
        <button disabled={loading}>Send message</button>
        <p role="alert">{note}</p>
      </form>
    </>
  );
}

function Ask({ token }) {
  const [question, setQuestion] = useState("");
  const { note, loading, run } = useAction();
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  function listen() {
    const mic = new Speech();
    mic.lang = "en-IN";
    mic.onresult = (e) => setQuestion(e.results[0][0].transcript);
    mic.start();
  }
  return (
    <form className="card" onSubmit={(e) => run(e, async () => (await api("/matches/demo/ask", { question }, token)).answer)}>
      <h2>✨ Ask the match</h2>
      <small>Answers strictly from stored match balls</small>
      <div>{["Who is the top scorer?", "Who has the most wickets?", "What is the run rate?"].map((q) => (
        <button type="button" className="chip" key={q} onClick={() => setQuestion(q)}>{q}</button>))}</div>
      <label>Your question<input value={question} maxLength={200} required placeholder="Who is the top scorer?"
        onChange={(e) => setQuestion(e.target.value)} /></label>
      <button disabled={loading}>{loading ? "Checking…" : "Ask the match"}</button>
      {Speech && <button type="button" onClick={listen}>🎤 Speak</button>}
      <p role="status">{note}</p>
    </form>
  );
}

function Summary({ innings }) {
  const [data, setData] = useState(null);
  useEffect(() => { api("/matches/demo/summary").then(setData).catch(() => {}); }, [innings]);
  if (!data?.summary) return null;
  return (
    <section className="card" aria-label="Innings summary">
      <h2>{data.team}: innings summary</h2>
      <p>{data.summary}</p>
      <ul>{data.highlights.map((h) => <li key={h}>{h}</li>)}</ul>
    </section>
  );
}
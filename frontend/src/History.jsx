import { useEffect, useState } from "react";
import { api } from "./api";

function Table({ caption, heads, rows }) {
  return (
    <table>
      <caption>{caption}</caption>
      <thead><tr>{heads.map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead>
      <tbody>{rows.map((r) => <tr key={r[0]}>{r.map((c, i) => <td key={i}>{c}</td>)}</tr>)}</tbody>
    </table>
  );
}

export default function History() {
  const [list, setList] = useState(null);
  const [card, setCard] = useState(null);
  const [error, setError] = useState("");
  const load = (path, set) => { setError(""); api(path).then(set).catch((e) => setError(e.message)); };
  useEffect(() => load("/matches/demo/history", (d) => setList(d.matches)), []);

  if (error) return <p role="alert">{error}</p>;
  if (!list) return <p>Loading…</p>;
  if (card) return (
    <>
      <button onClick={() => setCard(null)}>Back</button>
      <h2>{card.title}</h2>
      <p>{card.result}</p>
      {card.innings.map((n) => (
        <section key={n.team} className="card">
          <h3>{n.team} {n.runs}/{n.wickets} ({n.overs} overs)</h3>
          <Table caption="Batting" heads={["Batter", "R", "B", "4s", "6s"]}
            rows={n.batters.map((b) => [b.out ? b.name : `${b.name}*`, b.runs, b.balls, b.fours, b.sixes])} />
          <p>Extras: {n.extras}. Did not bat: {n.did_not_bat.join(", ") || "none"}</p>
          <Table caption={`Bowling: ${n.bowling_team}`} heads={["Bowler", "O", "R", "W"]}
            rows={n.bowlers.map((b) => [b.name, b.overs, b.runs, b.wickets])} />
        </section>
      ))}
    </>
  );
  if (!list.length) return <p>No matches yet.</p>;
  return (
    <ul>
      {list.map((m) => (
        <li key={m.id}>
          <button onClick={() => load(`/matches/demo/history/${m.id}`, setCard)}>{m.title}: {m.result}</button>
        </li>
      ))}
    </ul>
  );
}

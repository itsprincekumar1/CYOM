import { useState, useEffect } from "react";
import { api } from "./client";
type Paper = {
  id: string;
  title: string;
  board: string;
  grade: number;
  subject: string;
  minutes: number;
  marks: number;
  count: number;
  syllabus: string;
  type: string;
  difficulty: string;
};
export default function Library({
  board,
  grade,
  start,
}: {
  board: string;
  grade: number;
  start: (id: string) => void;
}) {
  const [papers, set] = useState<Paper[]>([]),
    [b, select] = useState(board),
    [g, choose] = useState(grade),
    [query, search] = useState(""),
    [err, fail] = useState("");
  useEffect(() => {
    api("/student/library")
      .then(set)
      .catch((e) => fail(e.message));
  }, []);
  const matches = papers.filter(
    (x) =>
      x.board === b &&
      x.grade === g &&
      [x.title, x.subject, x.syllabus, x.type, x.difficulty, x.minutes, x.marks]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  return (
    <section>
      <h2>Mock tests</h2>
      <div className="row">
        <label>
          Board
          <select value={b} onChange={(e) => select(e.target.value)}>
            {["CBSE", "ICSE/ISC", "Bihar", "UP", "MP"].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        <label>
          Class
          <select value={g} onChange={(e) => choose(+e.target.value)}>
            {[6, 7, 8, 9, 10, 11, 12].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        <label>
          Search papers
          <input
            value={query}
            onChange={(e) => search(e.target.value)}
            placeholder="Subject, topic, marks…"
          />
        </label>
      </div>
      {err && <p role="alert">{err}</p>}
      {!matches.length && <p>No approved papers match your selection yet.</p>}
      {matches.map((x) => (
        <article key={x.id}>
          <h3>{x.title}</h3>
          <p>
            {x.subject} · {x.type} · {x.difficulty} · {x.count} questions ·{" "}
            {x.minutes} minutes · {x.marks} marks
          </p>
          <p>{x.syllabus}</p>
          <button
            onClick={() =>
              api("/student/library/" + x.id, {})
                .then((y) => start(y.id))
                .catch((e) => fail(e.message))
            }
          >
            Open exam
          </button>
        </article>
      ))}
    </section>
  );
}

import { useState, useEffect } from "react";
import { api } from "./client";
type Mark = {
  number: number;
  status: string;
  awarded: number;
  maximum: number;
  explanation: string;
  chapter: string;
  difficulty: string;
};
type Attempt = {
  id: string;
  name: string;
  subject: string;
  started: string;
  finished: string;
  state: string;
  result?: { items: Mark[]; total: number; maximum: number };
};
function percent(n: number, d: number) {
  return d ? Math.round((100 * n) / d) + "%" : "—";
}
export default function History({ charts }: { charts: boolean }) {
  const [entries, set] = useState<Attempt[]>([]),
    [err, fail] = useState("");
  useEffect(() => {
    const load = () =>
      api("/student/history")
        .then(set)
        .catch((e) => fail(e.message));
    void load();
    const t = setInterval(load, 15000);
    return () => clearInterval(t);
  }, []);
  const graded = entries.filter((x) => x.result);
  const days = new Set(
    entries
      .filter((x) => ["submitted", "graded"].includes(x.state))
      .map((x) => new Date(x.finished).toLocaleDateString()),
  );
  let streak = 0;
  const now = new Date();
  while (days.has(now.toLocaleDateString())) {
    streak++;
    now.setDate(now.getDate() - 1);
  }
  return (
    <>
      <h2>{charts ? "Performance" : "Results"}</h2>
      {err && <p role="alert">{err}</p>}
      {charts && (
        <section>
          <small>
            {streak} day streak · {graded.length} graded exams
          </small>
          {graded.map((x) => (
            <p key={x.id}>
              {x.name} · {new Date(x.started).toLocaleDateString()}{" "}
              <progress max={x.result!.maximum || 1} value={x.result!.total} />{" "}
              {percent(x.result!.total, x.result!.maximum)}
            </p>
          ))}
        </section>
      )}
      {!entries.length && <p>No exams yet.</p>}
      {!charts &&
        entries.map((x) => {
          const r = x.result,
            items = r?.items || [],
            count = (s: string) => items.filter((q) => q.status === s).length;
          const attempted =
            count("correct") + count("incorrect") + count("partial");
          return (
            <section key={x.id}>
              <small>
                {x.subject} · {new Date(x.started).toLocaleString()}
              </small>
              <h2>{x.name}</h2>
              {x.state === "terminated" ? (
                "Caught Cheating · 0 marks"
              ) : x.state === "submitted" ? (
                "Evaluation pending"
              ) : !r ? (
                x.state
              ) : (
                <>
                  <h3>
                    AI estimate · {r.total}/{r.maximum} ·{" "}
                    {percent(r.total, r.maximum)}
                  </h3>
                  <p>
                    {items.length} questions · {attempted} attempted ·{" "}
                    {count("correct")} correct · {count("partial")} partial ·{" "}
                    {count("incorrect")} incorrect · {count("unanswered")}{" "}
                    unanswered · {count("uncertain")} excluded
                  </p>
                  <p>
                    Accuracy {percent(count("correct"), attempted)} ·{" "}
                    {Math.ceil(
                      (Date.parse(x.finished) - Date.parse(x.started)) / 60000,
                    )}{" "}
                    minutes
                  </p>
                  {(["chapter", "difficulty"] as const).map((k) => (
                    <div key={k}>
                      {Array.from(new Set(items.map((m) => m[k]))).map(
                        (name) => {
                          const group = items.filter((m) => m[k] === name);
                          return (
                            <p key={name}>
                              {name} ·{" "}
                              {group.reduce((n, m) => n + m.awarded, 0)}/
                              {group.reduce((n, m) => n + m.maximum, 0)}
                            </p>
                          );
                        },
                      )}
                    </div>
                  ))}
                  {items.map((m) => (
                    <details key={m.number}>
                      <summary>
                        Question {m.number} · {m.awarded}/{m.maximum}
                      </summary>
                      {m.explanation}
                    </details>
                  ))}
                </>
              )}
            </section>
          );
        })}
    </>
  );
}

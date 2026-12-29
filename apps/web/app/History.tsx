import { locale } from "./locale";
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
  grading_issue?: string;
  retry_at: string;
  delete_at: string;
  reports?: number[];
  predefined?: boolean;
  reviews?: Record<string, string | null>;
  viewed?: number[];
  result?: { items: Mark[]; total: number; maximum: number };
};
function percent(n: number, d: number) {
  return d ? Math.round((100 * n) / d) + "%" : "—";
}
export default function History({
  charts,
  language,
}: {
  charts: boolean;
  language: string;
}) {
  const { t } = locale(language);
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
  const interrupted = entries.findIndex((x) => x.state === "terminated");
  const days = new Set(
    (interrupted < 0 ? entries : entries.slice(0, interrupted))
      .filter((x) => ["submitted", "graded"].includes(x.state))
      .map((x) => new Date(x.finished).toLocaleDateString()),
  );
  let streak = 0;
  const now = new Date();
  if (!days.has(now.toLocaleDateString())) now.setDate(now.getDate() - 1);
  while (days.has(now.toLocaleDateString())) {
    streak++;
    now.setDate(now.getDate() - 1);
  }
  return (
    <>
      <h1 className="view-title">{t(charts ? "Performance" : "Results")}</h1>
      {err && <p role="alert">{err}</p>}
      {charts && (
        <section>
          <small>
            {streak} day streak · {graded.length} graded exams
          </small>
          <p>
            {graded.length * 50} XP ·{" "}
            {graded.length >= 10
              ? "Exam regular"
              : graded.length
                ? "First finish"
                : "Complete your first exam to earn a badge"}
          </p>
          <details>
            <summary>Demo streak leaderboard · fictional entries</summary>
            <ol>
              {[
                ["Sky", 12],
                ["Nova", 8],
                ["Ash", 3],
                ["You", streak],
              ]
                .sort((a, b) => Number(b[1]) - Number(a[1]))
                .map(([name, n]) => (
                  <li key={name}>
                    {name} · {n} days
                  </li>
                ))}
            </ol>
          </details>
          {graded.map((x) => (
            <p key={x.id}>
              {x.name} · {new Date(x.started).toLocaleDateString()}{" "}
              <progress
                aria-label={x.name}
                max={x.result!.maximum || 1}
                value={x.result!.total}
              />{" "}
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
              {!!x.reports?.length && (
                <div>
                  <p>Reported questions · {x.reports.join(", ")}</p>
                  {x.predefined ? (
                    x.reports.map((n) => (
                      <p key={n}>
                        Question {n} · AI review · {x.reviews?.[n] || "pending"}
                      </p>
                    ))
                  ) : (
                    <p>
                      Use Advanced review in My Exams to correct or delete a
                      question for future papers.
                    </p>
                  )}
                </div>
              )}
              {["incorrect", "unanswered"]
                .filter((k) => count(k) > 0)
                .map((k) => (
                  <button
                    key={k}
                    onClick={() =>
                      api("/student/retry/" + x.id + "/" + k, {})
                        .then(() => fail("Paper saved in My Exams."))
                        .catch((e) => fail(e.message))
                    }
                  >
                    Retry {k}
                  </button>
                ))}
              {x.grading_issue === "expired" ? (
                <p>
                  Evaluation expired. Your encrypted sheet was deleted without a
                  score. You can retake this paper in My Exams.
                </p>
              ) : x.state === "terminated" ? (
                "Caught Cheating · 0 marks"
              ) : x.state === "submitted" ? (
                <div role="status">
                  {x.grading_issue === "provider"
                    ? "Grading service unavailable."
                    : "Evaluation pending."}
                  {x.grading_issue &&
                    new Date(x.retry_at) < new Date(x.delete_at) && (
                      <p>
                        Automatic retry from{" "}
                        {new Date(x.retry_at).toLocaleString()}.
                      </p>
                    )}
                  <p>
                    Keep your PDF. Your encrypted copy is deleted after grading
                    or by {new Date(x.delete_at).toLocaleString()} if grading
                    fails.
                  </p>
                </div>
              ) : !r ? (
                x.state
              ) : (
                <>
                  <h3>
                    AI estimate · {r.total}/{r.maximum} ·{" "}
                    {percent(r.total, r.maximum)}
                    {r.maximum > 0 && (
                      <>
                        {" "}
                        · Practice grade{" "}
                        {r.total / r.maximum >= 0.9
                          ? "A+"
                          : r.total / r.maximum >= 0.8
                            ? "A"
                            : r.total / r.maximum >= 0.7
                              ? "B"
                              : r.total / r.maximum >= 0.6
                                ? "C"
                                : r.total / r.maximum >= 0.4
                                  ? "D"
                                  : "E"}
                      </>
                    )}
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
                      {x.viewed?.[m.number - 1] !== undefined && (
                        <p>
                          Estimated viewing time · {x.viewed[m.number - 1]}{" "}
                          seconds
                        </p>
                      )}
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

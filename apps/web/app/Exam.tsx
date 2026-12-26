import Scanner from "./Scanner";
import { useState, useEffect } from "react";
import { api } from "./client";
type Part = { label: string; text: string };
type Sitting = {
  state: string;
  id: string;
  clock: string;
  ends: string;
  exits: number;
  questions: {
    section: string;
    text: string;
    marks: number;
    options: Part[];
    subparts: Part[];
  }[];
};
export default function Exam({ id, close }: { id: string; close: () => void }) {
  const [s, set] = useState<Sitting>(),
    [seconds, tick] = useState(0),
    [error, fail] = useState(""),
    [size, font] = useState(18),
    [busy, wait] = useState(false),
    [marked, mark] = useState<number[]>([]);
  function sync(row: Sitting) {
    if (row.state === "closed") {
      if (document.fullscreenElement) void document.exitFullscreen();
      close();
      return;
    }
    tick(Math.ceil((Date.parse(row.ends) - Date.parse(row.clock)) / 1000));
    set(row);
  }
  useEffect(() => {
    if (!s) return;
    const end = performance.now() + Date.parse(s.ends) - Date.parse(s.clock);
    const t = setInterval(() => {
      const left = Math.max(0, Math.ceil((end - performance.now()) / 1000));
      tick(left);
      if (left === 0 || left % 30 === 0)
        api("/student/active")
          .then(sync)
          .catch(() => fail("Reconnecting…"));
    }, 1000);
    const send = (event: string) => {
      void api("/student/sittings/" + s.id + "/" + event, {})
        .then(sync)
        .catch(() => fail("Reconnect to sync exam status."));
    };
    function hidden() {
      if (document.hidden) send("tab");
    }
    function exit() {
      if (!document.fullscreenElement && !document.hidden) send("exit");
    }
    if (s.state === "writing") {
      document.addEventListener("visibilitychange", hidden);
      document.addEventListener("fullscreenchange", exit);
    }
    return () => {
      clearInterval(t);
      document.removeEventListener("visibilitychange", hidden);
      document.removeEventListener("fullscreenchange", exit);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [s]);
  async function run(fn: () => Promise<void>) {
    wait(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      fail(String(e));
    } finally {
      wait(false);
    }
  }
  return (
    <div className="exam">
      <article>
        {error && <p role="alert">{error}</p>}
        {!s ? (
          <section>
            <h2>Exam instructions</h2>
            <p>
              Write all answers on paper using the displayed numbers. No pauses.
              Switching tabs or leaving fullscreen three times terminates the
              exam. After finishing you have 30 minutes to upload one PDF.
            </p>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void run(async () => {
                  await document.documentElement
                    .requestFullscreen?.()
                    .catch(() => undefined);
                  sync(
                    id === "resume"
                      ? await api("/student/active")
                      : await api("/student/papers/" + id + "/start", {}),
                  );
                });
              }}
            >
              <label>
                <input type="checkbox" required /> I understand the rules
              </label>
              <button disabled={busy}>
                {id === "resume" ? "Resume" : "Start examination"}
              </button>{" "}
              {id !== "resume" && (
                <button type="button" className="ghost" onClick={close}>
                  Back
                </button>
              )}
            </form>
          </section>
        ) : (
          <>
            <div className="bar row">
              <b style={{ color: seconds <= 300 ? "#e64949" : "inherit" }}>
                {new Date(seconds * 1000).toISOString().slice(11, 19)}
              </b>
              {[1800, 900, 300, 60].map((n) =>
                seconds <= n && seconds > n - 8 ? (
                  <strong key={n} role="status">
                    {n / 60} min left
                  </strong>
                ) : null,
              )}
              {s.state === "writing" && (
                <>
                  <button onClick={() => font(Math.max(16, size - 2))}>
                    A−
                  </button>
                  <button onClick={() => font(Math.min(32, size + 2))}>
                    A+
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => {
                      if (
                        confirm(
                          s.questions.length +
                            " questions · " +
                            marked.length +
                            " marked for review. Finish writing and start the upload window?",
                        )
                      )
                        void run(async () =>
                          sync(
                            await api(
                              "/student/sittings/" + s.id + "/finish",
                              {},
                            ),
                          ),
                        );
                    }}
                  >
                    Finish
                  </button>
                </>
              )}
            </div>
            {seconds <= 0 ? (
              <p>Time is up. Checking submission status…</p>
            ) : s.state === "upload" ? (
              <section>
                <h2>Submit your answer sheet</h2>
                <p>
                  Include every page in order in one PDF, up to 30 pages and 20
                  MiB.
                </p>
                <Scanner
                  submit={async (file) => {
                    await api("/student/submit/" + s.id, file);
                    if (document.fullscreenElement)
                      await document.exitFullscreen();
                    close();
                  }}
                />
                <input
                  type="file"
                  accept=".pdf"
                  aria-label="Answer PDF"
                  disabled={busy}
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file)
                      void run(async () => {
                        await api("/student/submit/" + s.id, file);
                        if (document.fullscreenElement)
                          await document.exitFullscreen();
                        close();
                      });
                  }}
                />
              </section>
            ) : (
              <section style={{ fontSize: size }}>
                {s.exits > 0 && (
                  <button
                    onClick={() =>
                      document.documentElement.requestFullscreen?.()
                    }
                  >
                    Warning {s.exits}/3 · Return to fullscreen
                  </button>
                )}
                {s.questions.map((q, i) => (
                  <div key={i} dir="auto">
                    {q.section !== s.questions[i - 1]?.section && (
                      <h3>{q.section}</h3>
                    )}
                    <p>
                      <b>{i + 1}.</b> {q.text} <b> [{q.marks}]</b>
                    </p>
                    {[...q.options, ...q.subparts].map((x, n) => (
                      <p key={n}>
                        ({x.label}) {x.text}
                      </p>
                    ))}
                    <button
                      className="ghost"
                      aria-pressed={marked.includes(i)}
                      onClick={() =>
                        mark(
                          marked.includes(i)
                            ? marked.filter((n) => n !== i)
                            : [...marked, i],
                        )
                      }
                    >
                      Review
                    </button>
                    <hr />
                  </div>
                ))}
              </section>
            )}
          </>
        )}
      </article>
    </div>
  );
}

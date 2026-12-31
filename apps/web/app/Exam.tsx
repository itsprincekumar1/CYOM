import { instructions, locale } from "./locale";
import Figure from "./Figure";
import ExamTools from "./ExamTools";
import Scanner from "./Scanner";
import { useState, useEffect } from "react";
import { api } from "./client";
type Part = { label: string; text: string };
type Sitting = {
  state: string;
  id: string;
  clock: string;
  calculator: boolean;
  ends: string;
  exits: number;
  questions: {
    section: string;
    figure?: string;
    facsimile?: string;
    text: string;
    marks: number;
    options: Part[];
    subparts: Part[];
  }[];
};
export default function Exam({
  id,
  close,
  language,
}: {
  id: string;
  close: () => void;
  language: string;
}) {
  const { lang, dir, t } = locale(language);
  const [locked, lock] = useState(false);
  const [reports, flag] = useState<number[]>([]);
  const [s, set] = useState<Sitting>(),
    [seconds, tick] = useState(0),
    [error, fail] = useState(""),
    [size, font] = useState(18),
    [busy, wait] = useState(false),
    [marked, mark] = useState<number[]>([]);
  const [done, attempt] = useState<number[]>([]),
    [seen, visit] = useState<number[]>([]);
  const [grading, available] = useState<boolean>();
  useEffect(() => {
    api("/student/capabilities")
      .then((r) => available(r.grading))
      .catch(() => available(false));
  }, []);
  function sync(row: Sitting) {
    if (row.id && row.id !== s?.id) {
      const saved = sessionStorage.getItem("exam-" + row.id);
      if (saved) {
        const x = JSON.parse(saved);
        attempt(x.done);
        mark(x.marked);
        visit(x.seen);
      }
    }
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

    const key = "pending-" + s.id;
    const pending = (): string[] =>
      JSON.parse(sessionStorage.getItem(key) || "[]");
    let sending = false,
      disposed = false;
    async function reconnect() {
      if (sending || disposed) return;
      sending = true;
      try {
        let response: Sitting | undefined;
        while (pending().length) {
          const [path] = pending();
          response = await api(path, {});
          sessionStorage.setItem(
            key,
            JSON.stringify(pending().filter((x) => x !== path)),
          );
          if (response?.state !== "writing") {
            sessionStorage.removeItem(key);
            break;
          }
        }
        const latest = response || (await api("/student/active"));
        if (!disposed) {
          fail("");
          sync(latest);
        }
      } catch {
        if (!disposed)
          fail(
            "Offline. Time continues and pending events will sync on reconnect.",
          );
      } finally {
        sending = false;
      }
    }
    const t = setInterval(() => {
      const left = Math.max(0, Math.ceil((end - performance.now()) / 1000));
      tick(left);
      if (left === 0 || left % 30 === 0 || pending().length) void reconnect();
    }, 1000);
    const send = (event: string) => {
      const paths = pending();
      paths.push(
        "/student/sittings/" +
          s.id +
          "/" +
          event +
          "?token=" +
          crypto.randomUUID(),
      );
      sessionStorage.setItem(key, JSON.stringify(paths));
      if (event === "tab" || paths.length + s.exits >= 3) lock(true);
      void reconnect();
    };
    window.addEventListener("online", reconnect);
    if (pending().length) void reconnect();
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
      disposed = true;
      window.removeEventListener("online", reconnect);
      clearInterval(t);
      document.removeEventListener("visibilitychange", hidden);
      document.removeEventListener("fullscreenchange", exit);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [s]);
  useEffect(() => {
    if (!s) return;
    const key = "exam-" + s.id;
    if (s.state !== "writing") {
      sessionStorage.removeItem(key);
      return;
    }
    sessionStorage.setItem(key, JSON.stringify({ done, seen, marked }));
    const observer = new IntersectionObserver((rows) => {
      const ids = rows
        .filter((x) => x.isIntersecting)
        .map((x) => Number(x.target.getAttribute("data-question")));
      if (ids.length)
        visit((prev) =>
          ids.every((i) => prev.includes(i))
            ? prev
            : Array.from(new Set([...prev, ...ids])),
        );
    });
    document
      .querySelectorAll("[data-question]")
      .forEach((q) => observer.observe(q));
    return () => observer.disconnect();
  }, [s, done, seen, marked]);
  const writingId = s?.state === "writing" ? s.id : "";
  const questionCount = s?.questions.length || 0;
  useEffect(() => {
    if (!writingId) return;
    const key = "view-" + writingId;
    const values: number[] =
      JSON.parse(sessionStorage.getItem(key) || "null") ||
      Array(questionCount).fill(0);
    let elapsed = 0;
    function flush() {
      if (navigator.onLine)
        void api("/student/viewing/" + writingId, { seconds: values }).catch(
          () => {},
        );
    }
    const timer = setInterval(() => {
      if (document.hidden) return;
      const middle = innerHeight / 2;
      let closest = -1,
        distance = Infinity;
      document.querySelectorAll("[data-question]").forEach((el, i) => {
        const box = el.getBoundingClientRect();
        if (box.bottom < 0 || box.top > innerHeight) return;
        const diff = Math.abs(middle - (box.top + box.bottom) / 2);
        if (diff < distance) {
          closest = i;
          distance = diff;
        }
      });
      if (closest >= 0) {
        values[closest]++;
        sessionStorage.setItem(key, JSON.stringify(values));
      }
      if (++elapsed % 15 === 0) flush();
    }, 1000);
    window.addEventListener("online", flush);
    return () => {
      clearInterval(timer);
      window.removeEventListener("online", flush);
      flush();
    };
  }, [writingId, questionCount]);
  async function run(fn: () => Promise<void>) {
    wait(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      if (!s && document.fullscreenElement)
        await document.exitFullscreen().catch(() => undefined);
      fail(String(e));
    } finally {
      wait(false);
    }
  }
  return (
    <div className="exam" dir={dir} lang={lang}>
      <article>
        {error && <p role="alert">{error}</p>}
        {!s ? (
          <section>
            <h1 className="view-title">{t("Exam instructions")}</h1>
            {grading === false && (
              <p role="alert">
                Grading is unavailable on this server. You can take the timed
                exam, but cannot upload answers or receive a score.
              </p>
            )}
            <p>{instructions(language)}</p>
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
                <input type="checkbox" required /> {t("I understand the rules")}
              </label>
              <button disabled={busy}>
                {id === "resume" ? t("Resume") : t("Start examination")}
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
            {s.state === "writing" && (
              <h1 className="screen-reader">{t("My Exams")}</h1>
            )}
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
                            done.length +
                            " marked attempted · " +
                            (s.questions.length - done.length) +
                            " unmarked · " +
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
                    {t("Finish")}
                  </button>
                </>
              )}
            </div>
            {locked && s.state === "writing" ? (
              <p>Exam locked. Synchronizing…</p>
            ) : seconds <= 0 ? (
              <p>Time is up. Checking submission status…</p>
            ) : s.state === "upload" ? (
              <section>
                <h1 className="view-title">{t("Submit your answer sheet")}</h1>
                <p>
                  Using another phone? Sign in there with this account and
                  select Resume. This session ends when you sign in there. The
                  deadline stays the same.
                </p>
                <button
                  className="ghost"
                  onClick={() => {
                    if (confirm("End this attempt without a score?"))
                      void run(async () =>
                        sync(await api("/student/abandon/" + s.id, {})),
                      );
                  }}
                >
                  End without submission
                </button>
                {grading === false && (
                  <p role="alert">
                    Grading and submission unavailable on this server.
                  </p>
                )}
                <p>
                  Include every page in order in one PDF, up to 30 pages and 20
                  MiB. Keep a copy. We delete your sheet after grading or 24
                  hours after writing ends if grading fails.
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
                <details>
                  <summary>
                    Question palette · {done.length} marked attempted
                  </summary>
                  <p>
                    Grey unseen · Red seen · Green attempted · Purple review ·
                    Blue attempted and review
                  </p>
                  <div className="row">
                    {s.questions.map((_, i) => (
                      <button
                        key={i}
                        style={{
                          background: marked.includes(i)
                            ? done.includes(i)
                              ? "#1754b8"
                              : "#702a97"
                            : done.includes(i)
                              ? "#087457"
                              : seen.includes(i)
                                ? "#ae3026"
                                : "#616574",
                        }}
                        onClick={() =>
                          document.getElementById("q" + i)?.scrollIntoView()
                        }
                      >
                        {i + 1}
                      </button>
                    ))}
                  </div>
                </details>
                <ExamTools calculator={s.calculator} />
                {s.questions.map((q, i) => (
                  <div
                    key={i}
                    dir="auto"
                    data-question={i}
                    id={"q" + i}
                    style={{ scrollMarginTop: 110 }}
                  >
                    {q.section !== s.questions[i - 1]?.section && (
                      <h3>{q.section}</h3>
                    )}
                    <p>
                      <b>{i + 1}.</b> {!q.facsimile && q.text}{" "}
                      <b> [{q.marks}]</b>
                    </p>
                    {q.facsimile && /attempt either/i.test(q.text) && (
                      <small>Answer the alternative shown here.</small>
                    )}
                    {q.figure && (
                      <Figure
                        src={q.figure}
                        question={q.facsimile ? q.text : undefined}
                      />
                    )}
                    {[...q.options, ...q.subparts].map((x, n) => (
                      <p key={n}>
                        ({x.label}) {x.text}
                      </p>
                    ))}
                    <button
                      className="ghost"
                      aria-pressed={done.includes(i)}
                      onClick={() =>
                        attempt(
                          done.includes(i)
                            ? done.filter((n) => n !== i)
                            : [...done, i],
                        )
                      }
                    >
                      {t("Attempted")}
                    </button>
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
                      {t("Review")}
                    </button>
                    <button
                      className="ghost"
                      disabled={reports.includes(i)}
                      onClick={() =>
                        run(async () => {
                          await api("/student/report/" + s.id + "/" + i, {});
                          flag((old) => [...old, i]);
                        })
                      }
                    >
                      {reports.includes(i) ? "Reported" : t("Report question")}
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

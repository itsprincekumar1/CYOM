import { useState, useRef, useEffect, useCallback } from "react";

type Item = {
  text: string;
  options: { label: string; text: string }[];
  subparts: { label: string; text: string }[];
  marks: number;
  answer: string | null;
  filename: string;
  section?: string;
  explanation?: string;
  page: number;
  number: string;
  related: boolean;
  tags: Record<string, string>;
};
type Settings = {
  title: string;
  count: number;
  minutes: number;
  penalty: number;
  tolerance: number;
  marks: number | null;
  shuffle: boolean;
  confirmed_only: boolean;
  related: boolean;
  answer_key: boolean;
  topics: string[];
  formats: string[];
  difficulty: string;
  subject: string;
  chapter: string;
  query: string;
  quotas: Record<string, number>;
};
type Exam = { id: string; settings: Settings; items: Item[] };
type Summary = {
  total: number;
  possible: number;
  percentage: number;
  counts: Record<string, number>;
  provisional: boolean;
  groups: Record<string, Record<string, { earned: number; available: number }>>;
};
type Score = {
  state: string;
  response: string;
  points: number | null;
  reason?: string;
  estimate?: {
    points: number;
    confidence: number;
    correctness: number;
    coverage: number;
    evidence: string;
    reason: string;
  };
};
type Attempt = Exam & {
  exam_id: string;
  answers: Record<string, string>;
  deadline: string;
  server_time: string;
  revision: number;
  started_at: string;
  submitted_at: string | null;
  scores: Score[];
  summary: Summary;
};
type Past = {
  id: string;
  title: string;
  exam_id: string;
  started_at: string;
  summary?: Summary;
};
type Preset = {
  count: number;
  minutes: number;
  marks: number;
  papers: {
    name: string;
    minutes: number | null;
    count: number;
    marks: number | null;
    formats: string[];
  }[];
  tags: Record<string, string[]>;
};
type Sheet = {
  pages: { text: string; confidence: number | null }[];
  flags: string[];
  mapped: Record<string, string>;
};
type Call = <T>(path: string, body?: unknown, method?: string) => Promise<T>;

function Question({ q, n }: { q: Item; n: number }) {
  return (
    <div className="stem">
      <small>
        {q.section && q.section + " · "}
        {q.related ? "Related · recall variation" : "Source"} · {q.filename} ·
        p. {q.page} · Q{q.number} · {q.marks} marks
      </small>
      <h3>
        {n + 1}. {q.text}
      </h3>
      {q.subparts.map((p, i) => (
        <div key={i}>
          {p.label}) {p.text}
        </div>
      ))}
    </div>
  );
}

function SummaryView({ summary: s }: { summary: Summary }) {
  return (
    <div className="summary">
      <h2>
        {s.total} / {s.possible} · {s.percentage}%{" "}
        {s.provisional ? "(provisional)" : ""}
      </h2>
      <div>
        {Object.entries(s.counts).map(([k, n]) =>
          n > 0 ? (
            <span key={k}>
              {n} {k}{" "}
            </span>
          ) : null,
        )}
      </div>
      {Object.entries(s.groups).map(([group, values]) => (
        <div key={group}>
          <b>{group}</b>{" "}
          {Object.entries(values).map(([name, g]) => (
            <span key={name}>
              {name}: {g.earned}/{g.available}{" "}
            </span>
          ))}
        </div>
      ))}
    </div>
  );
}

function monotonic() {
  return performance.now();
}
function Active({
  initial,
  call,
  done,
}: {
  initial: Attempt;
  call: Call;
  done: (a: Attempt) => void;
}) {
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState(initial.answers);
  const [status, setStatus] = useState("Saved");
  const [sheet, setSheet] = useState<Sheet>();
  const [checking, setChecking] = useState(false);
  const [seconds, setSeconds] = useState(
    Math.max(
      0,
      Math.ceil(
        (Date.parse(initial.deadline) - Date.parse(initial.server_time)) / 1000,
      ),
    ),
  );
  const q = initial.items[index];
  const revision = useRef(initial.revision);
  const pending = useRef(false);
  const sending = useRef(false);
  const values = useRef(initial.answers);
  const submit = useRef(false);
  const locked = useRef(false);
  function update(next: Record<string, string>) {
    if (locked.current || submit.current || seconds <= 0) return;
    values.current = next;
    pending.current = true;
    setAnswers(next);
    setStatus("Saving…");
  }
  useEffect(() => {
    let stop = false;
    const end =
      monotonic() +
      Date.parse(initial.deadline) -
      Date.parse(initial.server_time);
    const timer = setInterval(async () => {
      const left = Math.max(0, Math.ceil((end - performance.now()) / 1000));
      setSeconds(left);
      if (
        sending.current ||
        locked.current ||
        (!pending.current && !submit.current && left)
      )
        return;
      sending.current = true;
      const current = values.current;
      try {
        const a = await call<Attempt>(
          "/attempts/" + initial.id,
          {
            answers: current,
            revision: revision.current,
            submit: submit.current || !left,
          },
          "PUT",
        );
        if (stop) return;
        if (a.submitted_at) {
          locked.current = true;
          done(a);
          return;
        }
        revision.current = a.revision;
        if (current === values.current) {
          pending.current = false;
          setStatus("Saved");
        }
      } catch (err) {
        if (err instanceof Error && err.message.includes("Newer answers")) {
          locked.current = true;
          setStatus(
            "Newer answers in another tab. Close and resume this attempt.",
          );
        } else setStatus("Connection interrupted. Retrying…");
      } finally {
        sending.current = false;
      }
    }, 750);
    const warn = (e: BeforeUnloadEvent) => {
      if (pending.current) {
        e.preventDefault();
        e.returnValue = true;
      }
    };
    window.addEventListener("beforeunload", warn);
    return () => {
      stop = true;
      clearInterval(timer);
      window.removeEventListener("beforeunload", warn);
    };
  }, [initial, call, done]);
  const multiple = q.tags.format === "Multiple select";
  return (
    <>
      <div className="clock">
        <b>
          {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}{" "}
          remaining
        </b>
        <span role="status">{status}</span>
      </div>
      <div className="navigator">
        {initial.items.map((_, i) => (
          <button
            key={i}
            aria-pressed={index === i}
            onClick={() => setIndex(i)}
          >
            {i + 1}
            {answers[i] ? " ✓" : ""}
          </button>
        ))}
      </div>
      <Question q={q} n={index} />
      {q.options.length ? (
        q.options.map((opt, i) => {
          const checked = (answers[index] || "").split(",").includes(opt.label);
          return (
            <label className="pick" key={i}>
              <input
                type={multiple ? "checkbox" : "radio"}
                name="option"
                checked={checked}
                onChange={() => {
                  const selection = new Set(
                    (answers[index] || "").split(",").filter(Boolean),
                  );
                  if (checked) selection.delete(opt.label);
                  else selection.add(opt.label);
                  update({
                    ...answers,
                    [index]: multiple ? [...selection].join(",") : opt.label,
                  });
                }}
              />
              {opt.label}. {opt.text}
            </label>
          );
        })
      ) : (
        <label>
          Your answer
          <textarea
            rows={5}
            maxLength={10000}
            value={answers[index] || ""}
            onChange={(e) => update({ ...answers, [index]: e.target.value })}
          />
        </label>
      )}
      <div className="tools">
        <button disabled={!index} onClick={() => setIndex(index - 1)}>
          Previous
        </button>
        <button
          className="link"
          onClick={() => update({ ...answers, [index]: "" })}
        >
          Clear
        </button>
        <button
          disabled={index === initial.items.length - 1}
          onClick={() => setIndex(index + 1)}
        >
          Next
        </button>
      </div>
      <details>
        <summary>Upload an answer sheet</summary>
        <small>
          Number answers by exam position, e.g. 1. A. The timer continues while
          processing. Review before applying.
        </small>
        <input
          aria-label="Answer sheet"
          type="file"
          accept=".png,.jpg,.jpeg,.pdf"
          disabled={checking}
          onChange={async (e) => {
            const file = e.target.files?.[0];
            if (!file) return;
            setChecking(true);
            setSheet(undefined);
            try {
              setSheet(
                await call<Sheet>("/attempts/" + initial.id + "/sheet", file),
              );
            } catch (err) {
              alert(err instanceof Error ? err.message : "Upload failed");
            } finally {
              setChecking(false);
            }
          }}
        />
        {checking && <div>Scanning and reading answers…</div>}
        {sheet && (
          <>
            {sheet.flags.map((flag) => (
              <div key={flag} role="alert">
                {flag}
              </div>
            ))}
            <details>
              <summary>Recognized text</summary>
              {sheet.pages.map((p, i) => (
                <pre key={i}>
                  {p.confidence != null ? "OCR " + p.confidence + "%\n" : ""}
                  {p.text}
                </pre>
              ))}
            </details>
            {initial.items.map((_, i) => (
              <label key={i}>
                Answer {i + 1}
                <textarea
                  maxLength={10000}
                  value={sheet.mapped[i] || ""}
                  onChange={(e) =>
                    setSheet({
                      ...sheet,
                      mapped: { ...sheet.mapped, [i]: e.target.value },
                    })
                  }
                />
              </label>
            ))}
            <button
              onClick={() => {
                update({
                  ...answers,
                  ...Object.fromEntries(
                    Object.entries(sheet.mapped).filter(([, v]) => v.trim()),
                  ),
                });
                setSheet(undefined);
              }}
            >
              Apply reviewed answers
            </button>
          </>
        )}
      </details>
      <button
        className="finish"
        disabled={checking || !!sheet || !seconds}
        onClick={() => {
          if (
            confirm("Submit now? Answers cannot be changed after submission.")
          ) {
            submit.current = true;
            setStatus("Submitting…");
          }
        }}
      >
        Submit exam
      </button>
      {sheet && (
        <button className="link" onClick={() => setSheet(undefined)}>
          Discard sheet suggestions
        </button>
      )}
    </>
  );
}

export default function Practice({
  workspace,
  project,
}: {
  workspace: string;
  project: string;
}) {
  const root =
    "/api/workspaces/" + workspace + "/projects/" + project + "/practice";
  const dialog = useRef<HTMLDialogElement>(null);
  const [past, setPast] = useState<Past[]>([]);
  const [exams, setExams] = useState<
    { id: string; title: string; minutes: number }[]
  >([]);
  const [preset, setPreset] = useState<Preset>();
  const [preview, setPreview] = useState<Exam>();
  const [lobby, setLobby] = useState<Exam>();
  const [attempt, setAttempt] = useState<Attempt>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const call = useCallback<Call>(
    async (path, body, method) => {
      const file = body instanceof File;
      const r = await fetch(root + path, {
        method: method || (body ? "POST" : "GET"),
        cache: "no-store",
        headers: {
          "X-CYOM": "1",
          "Content-Type": file
            ? "application/octet-stream"
            : "application/json",
          ...(file ? { "X-Filename": encodeURIComponent(body.name) } : {}),
        },
        body: file ? body : JSON.stringify(body),
      });
      if (!r.ok)
        throw new Error(
          (await r.json().catch(() => null))?.detail || "Request failed.",
        );
      return r.json();
    },
    [root],
  );
  async function run(task: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await task();
      dialog.current?.scrollTo(0, 0);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Please retry.");
      dialog.current?.scrollTo(0, 0);
    } finally {
      setBusy(false);
    }
  }
  async function home() {
    setAttempt(undefined);
    setLobby(undefined);
    setPreview(undefined);
    setPast(await call("/attempts"));
    setExams(await call("/exams"));
    setPreset(await call("/preset"));
  }
  const playing = attempt && !attempt.submitted_at;
  const list = (s: FormDataEntryValue | null) =>
    String(s || "")
      .split(",")
      .map((v) => v.trim())
      .filter(Boolean);
  const printable = preview || lobby;
  return (
    <>
      <button
        className="finish"
        onClick={() => {
          dialog.current?.showModal();
          void run(home);
        }}
      >
        Practice exams
      </button>
      <dialog
        className="editor practice"
        ref={dialog}
        aria-label="Practice exams"
        onClose={() => setAttempt(undefined)}
        onCancel={(e) => {
          if (
            playing &&
            !confirm(
              "Leave this attempt? Your timer keeps running. Check that answers have saved.",
            )
          )
            e.preventDefault();
        }}
      >
        <header>
          <h2>
            {attempt?.settings.title ||
              printable?.settings.title ||
              "Practice exams"}
          </h2>
          <div className="tools">
            {!playing && (attempt || printable) && (
              <button onClick={() => run(home)}>Dashboard</button>
            )}
            <button
              onClick={() => {
                if (
                  !playing ||
                  confirm(
                    "Leave? Your timer keeps running. Check that answers have saved.",
                  )
                ) {
                  setAttempt(undefined);
                  dialog.current?.close();
                }
              }}
            >
              Close
            </button>
          </div>
        </header>
        {error && <div role="alert">{error}</div>}
        {busy && <div role="status">Working…</div>}
        {playing && attempt ? (
          <Active initial={attempt} call={call} done={setAttempt} />
        ) : attempt ? (
          <>
            <h3>
              Results ·{" "}
              {Math.round(
                (Date.parse(attempt.submitted_at!) -
                  Date.parse(attempt.started_at)) /
                  1000,
              )}{" "}
              seconds
            </h3>
            <SummaryView summary={attempt.summary} />
            <div className="tools">
              <button onClick={() => window.print()}>Print / save PDF</button>
              <button
                onClick={() =>
                  run(async () => {
                    setLobby(await call("/exams/" + attempt.exam_id));
                    setAttempt(undefined);
                  })
                }
              >
                Reattempt
              </button>
              <button
                onClick={() =>
                  run(async () => {
                    const id = crypto.randomUUID();
                    await call("/attempts/" + attempt.id + "/revision", {
                      id,
                      confirmed: true,
                    });
                    setLobby(await call("/exams/" + id));
                    setAttempt(undefined);
                  })
                }
              >
                Revise missed questions
              </button>
            </div>
            {attempt.items.map((q, i) => {
              const r = attempt.scores[i];
              return (
                <article key={i}>
                  <Question q={q} n={i} />
                  <div>
                    {r.state} · {r.points ?? "Pending"} / {q.marks}
                  </div>
                  <div>Response: {r.response || "Unanswered"}</div>
                  {attempt.settings.answer_key && (
                    <div>
                      Answer: {q.answer || "No key"}{" "}
                      {q.options.find((o) => o.label === q.answer)?.text}
                      {q.explanation && <div>Explanation: {q.explanation}</div>}
                    </div>
                  )}
                  {r.reason && <small>Override: {r.reason}</small>}
                  {r.estimate && (
                    <blockquote>
                      AI-assisted practice estimate: {r.estimate.points} marks ·
                      confidence {r.estimate.confidence}. {r.estimate.reason}{" "}
                      Evidence: “{r.estimate.evidence}”
                      <div>
                        Correctness (70% weight):{" "}
                        {Math.round(r.estimate.correctness * 100)}%. Coverage
                        (30% weight): {Math.round(r.estimate.coverage * 100)}%.
                      </div>
                      <small>
                        Practice only. This may be wrong. Your score changes
                        only if you record an override.
                      </small>
                    </blockquote>
                  )}
                  <details className="controls">
                    <summary>Review score</summary>
                    <small>
                      Practice only. Check estimates against your reference
                      before changing marks.
                    </small>
                    {r.state === "review" && (
                      <button
                        disabled={busy}
                        onClick={() =>
                          run(async () =>
                            setAttempt(
                              await call(
                                "/attempts/" + attempt.id + "/scores/" + i,
                                {},
                              ),
                            ),
                          )
                        }
                      >
                        Request local AI estimate
                      </button>
                    )}
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        const f = new FormData(e.currentTarget);
                        void run(async () =>
                          setAttempt(
                            await call(
                              "/attempts/" + attempt.id + "/scores/" + i,
                              {
                                points: Number(f.get("points")),
                                reason: f.get("reason"),
                              },
                            ),
                          ),
                        );
                      }}
                    >
                      <label>
                        Awarded marks
                        <input
                          type="number"
                          step="any"
                          min={0}
                          max={q.marks}
                          name="points"
                          required
                        />
                      </label>
                      <label>
                        Reason
                        <input name="reason" required />
                      </label>
                      <button disabled={busy}>Record override</button>
                    </form>
                  </details>
                </article>
              );
            })}
          </>
        ) : printable ? (
          <>
            <div>
              {printable.items.length} questions · {printable.settings.minutes}{" "}
              minutes · {printable.settings.penalty} penalty per incorrect
              answer
            </div>
            {lobby ? (
              <>
                <p>
                  Starting begins the timer. Refresh or leave and resume from
                  history. The timer cannot pause. Answers saved by expiry are
                  submitted automatically.
                </p>
                <button
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      const id = crypto.randomUUID();
                      await call("/exams/" + lobby.id + "/start", {
                        confirmed: true,
                        id,
                      });
                      setAttempt(await call("/attempts/" + id));
                    })
                  }
                >
                  Start timed exam
                </button>
              </>
            ) : (
              <>
                <p>
                  Review questions before freezing. To correct a source, close
                  this panel, edit the question under Private documents, then
                  generate again.
                </p>
                {preview?.settings.related &&
                  !preview.items.some((q) => q.related) && (
                    <b>
                      No eligible confirmed recall variation. All questions are
                      from source papers.
                    </b>
                  )}
                <button
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      await call("/exams", printable);
                      setPreview(undefined);
                      setLobby(printable);
                    })
                  }
                >
                  Freeze exam and enter lobby
                </button>
              </>
            )}
            <button className="controls link" onClick={() => window.print()}>
              Print exam / save PDF
            </button>
            {printable.items.map((q, i) => (
              <article key={i}>
                <Question q={q} n={i} />
                {q.options.map((o) => (
                  <div key={o.label}>
                    {o.label}. {o.text}
                  </div>
                ))}
              </article>
            ))}
            {printable.settings.answer_key && (
              <details>
                <summary>Answer key · expand to include in print</summary>
                {printable.items.map((q, i) => (
                  <div key={i}>
                    {i + 1}. {q.answer || "No key"}
                  </div>
                ))}
              </details>
            )}
          </>
        ) : (
          <>
            {past.some((a) => a.summary) && (
              <details open>
                <summary>Performance over time</summary>
                {past
                  .filter((a) => a.summary)
                  .slice(0, 10)
                  .map((a) => (
                    <div className="trend" key={a.id}>
                      <span>
                        {a.title} ·{" "}
                        {new Date(a.started_at).toLocaleDateString()}
                      </span>
                      <progress
                        aria-label={a.title}
                        max="100"
                        value={Math.max(0, a.summary!.percentage)}
                      />
                      <span>
                        {a.summary!.percentage}%{" "}
                        {a.summary!.provisional ? "pending review" : ""}
                      </span>
                    </div>
                  ))}
              </details>
            )}
            <h3>Attempt history</h3>
            {past.length === 0 && <small>No attempts yet.</small>}
            {past.map((a) => (
              <button
                key={a.id}
                className="link"
                onClick={() =>
                  run(async () => setAttempt(await call("/attempts/" + a.id)))
                }
              >
                {a.title} · {new Date(a.started_at).toLocaleString()} ·{" "}
                {a.summary ? a.summary.percentage + "%" : "Resume"}
              </button>
            ))}
            <details>
              <summary>Frozen exams ({exams.length})</summary>
              {exams.map((e) => (
                <button
                  key={e.id}
                  className="link"
                  onClick={() =>
                    run(async () => setLobby(await call("/exams/" + e.id)))
                  }
                >
                  {e.title} · {e.minutes} minutes
                </button>
              ))}
            </details>
            <h3>Build a mock</h3>
            {preset && (
              <>
                <details>
                  <summary>
                    Detected defaults from {preset.papers.length} papers
                  </summary>
                  <small>
                    Mean of detected values. Missing durations use the other
                    papers or 30 minutes. Count is capped at the distinct bank
                    size. Leave marks empty to use individual marks.
                  </small>
                  {preset.papers.map((p, i) => (
                    <div key={i}>
                      {p.name} · {p.count} questions · {p.minutes ?? "–"} min ·{" "}
                      {p.marks ?? "–"} marks per question ·{" "}
                      {p.formats.join(", ")}
                    </div>
                  ))}
                </details>
                {!preset.count ? (
                  <p>Upload a numbered paper and wait for extraction first.</p>
                ) : (
                  <form
                    key={JSON.stringify(preset)}
                    onSubmit={(e) => {
                      e.preventDefault();
                      const f = new FormData(e.currentTarget);
                      void run(async () => {
                        const quotas = Object.fromEntries(
                          list(f.get("quotas")).map((pair) => {
                            const [topic, n] = pair.split("=");
                            return [topic.trim(), Number(n)];
                          }),
                        );
                        const generated = await call<Exam>("/preview", {
                          ...Object.fromEntries(f),
                          count: Number(f.get("count")),
                          minutes: Number(f.get("minutes")),
                          marks: f.get("marks") ? Number(f.get("marks")) : null,
                          penalty: Number(f.get("penalty")),
                          tolerance: Number(f.get("tolerance")),
                          topics: list(f.get("topics")),
                          formats: list(f.get("formats")),
                          quotas,
                          related: f.has("related"),
                          answer_key: f.has("answer_key"),
                          shuffle: f.has("shuffle"),
                          confirmed_only: f.has("confirmed_only"),
                        });
                        setPreview({ ...generated, id: crypto.randomUUID() });
                      });
                    }}
                  >
                    <label>
                      Exam name
                      <input
                        name="title"
                        defaultValue={"Practice exam"}
                        required
                      />
                    </label>
                    <div className="tag-fields">
                      {[
                        ["count", "Questions", preset.count],
                        ["minutes", "Minutes", preset.minutes],
                        ["marks", "Marks each", preset.marks],
                        ["penalty", "Negative marks", 0],
                        ["tolerance", "Numerical tolerance", 0],
                      ].map(([key, label, value]) => (
                        <label key={key}>
                          {label}
                          <input
                            type="number"
                            name={String(key)}
                            min={key === "count" || key === "minutes" ? 1 : 0}
                            step={
                              key === "count" || key === "minutes" ? 1 : "any"
                            }
                            defaultValue={value}
                          />
                        </label>
                      ))}
                    </div>
                    <div className="tag-fields">
                      {["subject", "chapter", "difficulty"].map((k) => (
                        <label key={k}>
                          {k}
                          <select name={k}>
                            <option value="">All</option>
                            {preset.tags[k].map((t) => (
                              <option key={t}>{t}</option>
                            ))}
                          </select>
                        </label>
                      ))}
                    </div>
                    <label>
                      Topics, comma separated
                      <input
                        name="topics"
                        defaultValue=""
                        placeholder={preset.tags.topic.join(", ")}
                      />
                    </label>
                    <label>
                      Formats, comma separated
                      <input
                        name="formats"
                        placeholder={preset.tags.format.join(", ")}
                      />
                    </label>
                    <label>
                      Minimum counts by topic
                      <input
                        name="quotas"
                        placeholder="Mechanics=2, Optics=1"
                      />
                    </label>
                    <label>
                      Prioritize related terms
                      <input name="query" placeholder="e.g. gravity" />
                    </label>
                    {[
                      ["shuffle", "Shuffle"],
                      ["answer_key", "Show answer key"],
                      ["confirmed_only", "Confirmed questions only"],
                      [
                        "related",
                        "Include one related recall variation when eligible",
                      ],
                    ].map(([k, label]) => (
                      <label className="pick" key={k}>
                        <input
                          type="checkbox"
                          name={k}
                          defaultChecked={k === "shuffle" || k === "answer_key"}
                        />
                        {label}
                      </label>
                    ))}
                    <button disabled={busy}>Preview exam</button>
                  </form>
                )}
              </>
            )}
          </>
        )}
      </dialog>
    </>
  );
}

import Library from "./Library";
import History from "./History";
import { useEffect, useState } from "react";
import { api } from "./client";
import Account from "./Account";
import Exam from "./Exam";

type Profile = {
  name: string;
  grade: number;
  board: string;
  subjects: string[];
  goal: string;
  target: string;
  minutes: number;
  language: string;
};
type Collection = {
  id: string;
  name: string;
  subject: string;
  question_count: number;
  files: string[];
  papers: { id: string; count: number; minutes: number; marks: number }[];
};
const languages = ["English", "Hindi", "Urdu", "Sanskrit", "Punjabi"];
const steps = ["About you", "School", "Your goal", "Subjects", "Study routine"];
function Setup({ done }: { done: (p: Profile) => void }) {
  const [step, next] = useState(0),
    [grade, change] = useState(6),
    [dob, birth] = useState(""),
    [msg, say] = useState("");
  const subjects = [
    ...(grade < 11
      ? ["Mathematics", "Science", "Social Science"]
      : [
          "Mathematics",
          "Physics",
          "Chemistry",
          "Biology",
          "Economics",
          "Accountancy",
          "Business Studies",
          "Political Science",
          "History",
          "Geography",
        ]),
    "Computer Science",
    ...languages,
  ];
  const now = new Date();
  now.setFullYear(now.getFullYear() - 18);
  return (
    <section className="narrow">
      <small>Step {step + 1} of 5</small>
      <h2>{steps[step]}</h2>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          if (step < 4) {
            next(step + 1);
            return;
          }
          try {
            done(
              await api("/student/profile", {
                ...Object.fromEntries(f),
                subjects: f.getAll("subjects"),
                target: f.get("target") || null,
                guardian: f.get("guardian") || null,
              }),
            );
          } catch (e) {
            say(String(e));
          }
        }}
      >
        <div hidden={step !== 0}>
          <label>
            Name
            <input name="name" required maxLength={120} />
          </label>
          <label>
            Date of birth
            <input
              name="dob"
              type="date"
              required
              onChange={(e) => birth(e.target.value)}
            />
          </label>
          {dob && dob > now.toISOString().slice(0, 10) && (
            <>
              <label>
                Guardian email
                <input name="guardian" type="email" required />
              </label>
              <button
                type="button"
                onClick={async (e) => {
                  try {
                    await api("/student/guardian", {
                      email: new FormData(e.currentTarget.form!).get(
                        "guardian",
                      ),
                    });
                    say("Ask your guardian to review the permission email.");
                  } catch (e) {
                    say(String(e));
                  }
                }}
              >
                Request permission
              </button>
              <label>
                Guardian approval code
                <input name="code" required />
              </label>
            </>
          )}
        </div>
        <div hidden={step !== 1}>
          <label>
            Board
            <select name="board">
              {["CBSE", "ICSE/ISC", "Bihar", "UP", "MP"].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          <label>
            Class
            <select name="grade" onChange={(e) => change(+e.target.value)}>
              {[6, 7, 8, 9, 10, 11, 12].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          <label>
            Exam language
            <select name="language">
              {languages.map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          <label>
            School (optional)
            <input name="school" />
          </label>
          <label>
            City (optional)
            <input name="city" />
          </label>
        </div>
        <div hidden={step !== 2}>
          <label>
            What are you preparing for?
            <input name="goal" placeholder="Annual exams" />
          </label>
          <label>
            Exam date (optional)
            <input type="date" name="target" />
          </label>
        </div>
        <div hidden={step !== 3}>
          Select at least one subject.
          {subjects.map((x) => (
            <label key={x}>
              <input type="checkbox" name="subjects" value={x} /> {x}
            </label>
          ))}
        </div>
        <div hidden={step !== 4}>
          <label>
            Daily study goal in minutes
            <input
              name="minutes"
              type="number"
              min="1"
              max="1440"
              required
              defaultValue="45"
            />
          </label>
        </div>
        <p role="status">{msg}</p>
        {step > 0 && (
          <button
            className="ghost"
            type="button"
            onClick={() => {
              say("");
              next(step - 1);
            }}
          >
            Back
          </button>
        )}
        <button
          onClick={(e) => {
            if (
              step === 3 &&
              !new FormData(e.currentTarget.form!).has("subjects")
            ) {
              e.preventDefault();
              say("Choose at least one subject.");
            }
          }}
        >
          {step === 4 ? "Finish" : "Continue"}
        </button>
      </form>
    </section>
  );
}
export default function Student() {
  const [today] = useState(() => Date.now());
  const [p, save] = useState<Profile | null>(),
    [tab, go] = useState("Home"),
    [list, update] = useState<Collection[]>([]),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [paper, start] = useState("");
  async function refresh() {
    update(await api("/student/collections"));
  }
  useEffect(() => {
    api("/student/profile")
      .then((x) => save(x.profile))
      .catch((e) => fail(e.message));
  }, []);
  useEffect(() => {
    if (!p) return;
    api("/student/active")
      .then((x) => {
        if (x.id) start("resume");
      })
      .catch((e) => fail(e.message));
    const load = () => refresh().catch((e) => fail(e.message));
    load();
    const t = setInterval(load, 12000);
    return () => clearInterval(t);
  }, [p]);
  async function run(action: () => Promise<void>) {
    fail("");
    wait(true);
    try {
      await action();
    } catch (e) {
      fail(String(e));
    } finally {
      wait(false);
      await refresh().catch(() => fail("Reconnect to refresh."));
    }
  }
  if (p === undefined) return <p>{error || "Loading profile…"}</p>;
  if (!p) return <Setup done={save} />;
  if (paper)
    return (
      <Exam
        id={paper}
        close={() => {
          start("");
          go("Results");
        }}
      />
    );
  return (
    <>
      <nav>
        {[
          "Home",
          "Mock Tests",
          "Create Mock",
          "My Exams",
          "Results",
          "Performance",
          "Profile",
          "Settings",
        ].map((x) => (
          <button key={x} aria-pressed={x === tab} onClick={() => go(x)}>
            {x}
          </button>
        ))}
      </nav>
      {error && <p role="alert">{error}</p>}
      {tab === "Home" && (
        <>
          <h2>Welcome, {p.name}</h2>
          <small>
            Class {p.grade} · {p.board} · {p.minutes} minutes a day
          </small>
          {p.target && (
            <p>
              {p.goal || "Exam"} ·{" "}
              {Math.max(
                0,
                Math.ceil((Date.parse(p.target) - today) / 86400000),
              )}{" "}
              days left
            </p>
          )}
          <div className="grid">
            <section>
              <small>01 / Library</small>
              <h2>Take a mock test</h2>
              <button onClick={() => go("Mock Tests")}>Browse tests →</button>
            </section>
            <section>
              <small>02 / Your papers</small>
              <h2>Create your own</h2>
              <button onClick={() => go("Create Mock")}>Create mock →</button>
            </section>
          </div>
        </>
      )}
      {tab === "Settings" && <Account />}
      {tab === "Profile" && (
        <section>
          <h2>{p.name}</h2>
          <p>
            {p.board} · Class {p.grade} · {p.language}
          </p>
          {p.subjects.join(", ")}
          <p>
            {p.goal} {p.target}
          </p>
        </section>
      )}
      {tab === "Create Mock" && (
        <section>
          <h2>Start a collection</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const data = Object.fromEntries(new FormData(e.currentTarget));
              void run(async () => {
                await api("/student/collections", data);
                go("My Exams");
              });
            }}
          >
            <label>
              Subject
              <select name="subject">
                {p.subjects.map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </label>
            <label>
              Collection name
              <input
                name="name"
                required
                maxLength={80}
                placeholder="Term two"
              />
            </label>
            <button disabled={busy}>Continue to upload</button>
          </form>
        </section>
      )}
      {["Home", "My Exams"].includes(tab) && (
        <>
          <h2>My exams</h2>
          {!list.length && <p>Create a collection to save your first mock.</p>}
          {list.map((c) => (
            <section key={c.id}>
              <small>
                {c.subject} · {c.question_count} saved questions
              </small>
              <h2>{c.name}</h2>
              <label>
                Add up to 20 papers · PDF or DOCX · 20 MiB each
                <input
                  type="file"
                  multiple
                  accept=".pdf,.docx"
                  disabled={busy}
                  onChange={(e) => {
                    const files = Array.from(e.target.files || []);
                    e.target.value = "";
                    void run(async () => {
                      if (
                        files.length + c.files.length > 20 ||
                        files.some((f) => f.size > 20971520)
                      )
                        throw Error("Check file count and size.");
                      for (const f of files)
                        await api(
                          "/student/collections/" + c.id + "/upload",
                          f,
                        );
                    });
                  }}
                />
              </label>
              <p>
                {busy ? "Updating…" : c.files.length ? c.files.join(" · ") : ""}
              </p>
              {c.files.some((x) =>
                ["failed", "quarantined", "needs_ocr"].includes(x),
              ) && (
                <button
                  onClick={() =>
                    run(async () => {
                      await api("/student/collections/" + c.id + "/clear", {});
                    })
                  }
                >
                  Remove unreadable files
                </button>
              )}
              <button
                disabled={busy || !(c.files.length || c.question_count)}
                onClick={() =>
                  run(async () => {
                    await api("/student/collections/" + c.id + "/generate", {});
                  })
                }
              >
                Generate mock
              </button>
              {c.papers.map((x, i) => (
                <div className="row" key={x.id}>
                  Mock {c.papers.length - i} · {x.count} questions · {x.minutes}{" "}
                  min · {x.marks} marks{" "}
                  <button className="ghost" onClick={() => start(x.id)}>
                    Open →
                  </button>
                </div>
              ))}
            </section>
          ))}
        </>
      )}
      {tab === "Mock Tests" && (
        <Library board={p.board} grade={p.grade} start={start} />
      )}
      {["Performance", "Results"].includes(tab) && (
        <History charts={tab === "Performance"} />
      )}
    </>
  );
}

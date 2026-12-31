import Portrait from "./Portrait";
import { locale } from "./locale";
import Review from "./Review";
import Library from "./Library";
import History from "./History";
import { useEffect, useState } from "react";
import { api } from "./client";
import Account from "./Account";
import Exam from "./Exam";

type Profile = {
  name: string;
  dob?: string;
  school?: string;
  city?: string;
  state?: string;
  medium?: string;
  academic_year?: string;
  gender?: string;
  mobile?: string;
  strengths?: string;
  challenges?: string;
  target_percent?: number;
  grade: number;
  board: string;
  subjects: string[];
  goal: string;
  reminder?: number;
  target: string;
  minutes: number;
  language: string;
};
type Collection = {
  id: string;
  name: string;
  subject: string;
  question_count: number;
  catalog_key?: string;
  files: string[];
  upload_errors?: { name: string; reason: string }[];
  papers: { id: string; count: number; minutes: number; marks: number }[];
};
function ageBand(dob: string) {
  const now = new Date();
  const age =
    now.getFullYear() -
    Number(dob.slice(0, 4)) -
    Number(now.toISOString().slice(5, 10) < dob.slice(5));
  return age < 13
    ? "Under 13"
    : age < 16
      ? "13–15"
      : age < 18
        ? "16–17"
        : "18+";
}
const languages = ["English", "Hindi", "Urdu", "Sanskrit", "Punjabi"];
const steps = ["About you", "School", "Your goal", "Subjects", "Study routine"];
function Setup({ done }: { done: (p: Profile) => void }) {
  const [step, next] = useState(0),
    [board, selectBoard] = useState("CBSE"),
    [grade, change] = useState(6),
    [dob, birth] = useState(""),
    [msg, say] = useState("");
  const subjects = [
    ...(grade < 11
      ? [
          "Mathematics",
          ...(board === "ICSE/ISC"
            ? [
                "Physics",
                "Chemistry",
                "Biology",
                "History and Civics",
                "Geography",
                "English Literature",
              ]
            : ["Science", "Social Science"]),
        ]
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
          "Psychology",
          "Sociology",
          "Home Science",
          "Fine Arts",
          "Physical Education",
          "Statistics",
          "Entrepreneurship",
          "Informatics Practices",
          "Philosophy",
        ]),
    "Computer Science",
    "Environmental Studies",
    "Music",
    "Art",
    ...(board === "Bihar" ? ["Maithili"] : []),
    ...(board === "CBSE" && grade >= 9
      ? grade >= 11
        ? [
            "Applied Mathematics",
            "Legal Studies",
            "Biotechnology",
            "Engineering Graphics",
            "Dance",
            "NCC",
            "English Core",
            "English Elective",
            "Hindi Core",
            "Hindi Elective",
            "Urdu Core",
            "Urdu Elective",
            "Sanskrit Core",
            "Sanskrit Elective",
          ]
        : [
            "Home Science",
            "Elements of Business",
            "Elements of Book Keeping and Accountancy",
            "Computer Applications",
            "Painting",
            "NCC",
          ]
      : []),
    ...languages,
  ];
  const now = new Date();
  now.setFullYear(now.getFullYear() - 18);
  return (
    <section className="narrow">
      <small>Step {step + 1} of 5</small>
      <h1 className="view-title">{steps[step]}</h1>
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
                target_percent: f.get("target_percent") || null,
                subjects: [
                  ...new Set([
                    ...f.getAll("subjects"),
                    ...String(f.get("additional") || "")
                      .split(",")
                      .map((x) => x.trim())
                      .filter(Boolean),
                  ]),
                ],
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
          <details>
            <summary>Optional personal details</summary>
            <label>
              Gender
              <input name="gender" maxLength={50} />
            </label>
            <label>
              Mobile number
              <input
                name="mobile"
                type="tel"
                pattern="(\+91)?[0-9]{10}"
                placeholder="10 digits"
              />
            </label>
          </details>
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
            <select name="board" onChange={(e) => selectBoard(e.target.value)}>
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
          <details>
            <summary>More school details</summary>
            <label>
              State
              <input name="state" />
            </label>
            <label>
              Medium of instruction
              <input name="medium" />
            </label>
            <label>
              Academic year
              <input name="academic_year" placeholder="2026–27" />
            </label>
          </details>
        </div>
        <div hidden={step !== 2}>
          <label>
            What are you preparing for?
            <input name="goal" placeholder="Annual exams" />
          </label>
          <label>
            Target percentage (optional)
            <input type="number" min={0} max={100} name="target_percent" />
          </label>
          <label>
            Exam date (optional)
            <input type="date" name="target" />
          </label>
        </div>
        <div hidden={step !== 3}>
          <label>
            Other subjects, separated by commas
            <input name="additional" />
          </label>
          Select at least one subject.
          {subjects.map((x) => (
            <label key={x}>
              <input type="checkbox" name="subjects" value={x} /> {x}
            </label>
          ))}
        </div>
        <div hidden={step !== 4}>
          <details>
            <summary>Optional study preferences</summary>
            <label>
              Strengths
              <input name="strengths" maxLength={120} />
            </label>
            <label>
              Areas to improve
              <input name="challenges" maxLength={120} />
            </label>
          </details>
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
              !new FormData(e.currentTarget.form!).has("subjects") &&
              !String(
                new FormData(e.currentTarget.form!).get("additional") || "",
              ).trim()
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
  const [summary, show] = useState("");
  const [today, setToday] = useState(() => Date.now());
  const [p, save] = useState<Profile | null>(),
    [tab, go] = useState("Home"),
    [list, update] = useState<Collection[]>([]),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [paper, start] = useState("");
  const [notice, notify] = useState("");
  const [stats, setStats] = useState({
    attempts: 0,
    pending: 0,
    average: "—",
    subjects: [] as string[],
  });
  async function refresh() {
    update(await api("/student/collections"));
    const rows = await api("/student/history");
    const latest = rows.find((r: { state: string }) => r.state === "graded");
    let pending = 0,
      total = 0,
      graded = 0,
      attempts = 0;
    const subjects = new Set<string>();
    for (const row of rows) {
      if (row.state === "submitted") pending++;
      if (
        ["submitted", "graded", "incomplete", "terminated"].includes(row.state)
      )
        attempts++;
      if (row.state === "graded" && row.result?.maximum > 0) {
        total += (100 * row.result.total) / row.result.maximum;
        graded++;
        subjects.add(row.subject);
      }
    }
    setStats({
      attempts,
      pending,
      average: graded ? Math.round(total / graded) + "%" : "—",
      subjects: [...subjects],
    });
    notify(latest ? "Result available · " + latest.name : "");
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
    const load = () =>
      refresh()
        .then(() => setToday(Date.now()))
        .catch((e) => fail(e.message));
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
  const { lang, dir, t } = locale(p.language);
  const day = Math.floor((today + 19800000) / 86400000);
  const untried = p.subjects.filter((s) => !stats.subjects.includes(s));
  const choices = untried.length ? untried : p.subjects;
  const suggested = choices[day % choices.length];
  const days = p.target ? Date.parse(p.target) / 86400000 - day : 0;
  if (paper)
    return (
      <Exam
        language={p.language}
        id={paper}
        close={() => {
          start("");
          go("Results");
        }}
      />
    );
  return (
    <div dir={dir} lang={lang}>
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
            {t(x)}
          </button>
        ))}
      </nav>
      {error && <p role="alert">{error}</p>}
      {summary && <p role="status">{summary}</p>}
      {tab === "Home" && (
        <>
          <h1 className="view-title">
            {t("Welcome")}, {p.name}
          </h1>
          {notice && (
            <button className="ghost" onClick={() => go("Results")}>
              {notice}
            </button>
          )}
          <section>
            <h2>{t("Today's practice")}</h2>
            {suggested && (
              <p>
                {suggested} · {p.minutes} {t("minutes a day")}
              </p>
            )}
            <p>
              {stats.attempts} {t("attempts")} · {t("Average score")}{" "}
              {stats.average} · {stats.pending} {t("awaiting results")}
            </p>
          </section>
          {p.target && days >= 0 && days <= (p.reminder ?? 1) && (
            <p role="status">
              {t("Reminder")} · {p.goal || "Exam"} on {p.target}
            </p>
          )}
          <small>
            {t("Class")} {p.grade} · {p.board} · {p.minutes}{" "}
            {t("minutes a day")}
          </small>
          {p.target && (
            <p>
              {p.goal || "Exam"} · {Math.max(0, days)}{" "}
              {days === 1 && p.language === "English"
                ? "day left"
                : t("days left")}
            </p>
          )}
          <div className="grid">
            <section>
              <small>01 / {t("Library")}</small>
              <h2>{t("Take a mock test")}</h2>
              <button onClick={() => go("Mock Tests")}>
                {t("Browse tests")} →
              </button>
            </section>
            <section>
              <small>02 / {t("Your papers")}</small>
              <h2>{t("Create your own")}</h2>
              <button onClick={() => go("Create Mock")}>
                {p.language === "English" ? "Create mock" : t("Create Mock")} →
              </button>
            </section>
          </div>
        </>
      )}
      {tab === "Settings" && (
        <>
          <h1 className="view-title">{t("Settings")}</h1>
          <Account />
        </>
      )}
      {tab === "Profile" && (
        <section>
          <h1 className="view-title">{p.name}</h1>
          <Portrait />
          {p.dob && <p>Age group · {ageBand(p.dob)}</p>}
          {Object.entries({
            School: p.school,
            Location: [p.city, p.state].filter(Boolean).join(", "),
            "Academic year": p.academic_year,
            Medium: p.medium,
            Gender: p.gender,
            Mobile: p.mobile,
            Strengths: p.strengths,
            "Areas to improve": p.challenges,
            Target: p.target_percent != null ? p.target_percent + "%" : "",
          })
            .filter(([, v]) => v)
            .map(([k, v]) => (
              <p key={k}>
                <b>{k}</b> · {v}
              </p>
            ))}
          <p>
            {p.board} · {t("Class")} {p.grade} · {p.language}
          </p>
          {p.subjects.join(", ")}
          <p>
            {p.goal} {p.target}
          </p>
          <details>
            <summary>Update academic details and reminders</summary>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                const subjects = String(f.get("subjects"))
                  .split(",")
                  .map((x) => x.trim());
                const reset =
                  p.grade !== Number(f.get("grade")) ||
                  p.board !== f.get("board") ||
                  [...p.subjects].sort().join() !== [...subjects].sort().join();
                if (
                  reset &&
                  !confirm(
                    "Changing class, board or subjects permanently removes all attempts, results and streaks. Keep saved papers and continue?",
                  )
                )
                  return;
                void run(async () => {
                  save(
                    await api("/student/preferences", {
                      ...Object.fromEntries(f),
                      target: f.get("target") || null,
                      subjects,
                      reset,
                    }),
                  );
                  go("Home");
                });
              }}
            >
              <label>
                Board
                <select name="board" defaultValue={p.board}>
                  {["CBSE", "ICSE/ISC", "Bihar", "UP", "MP"].map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
              <label>
                Class
                <input
                  name="grade"
                  type="number"
                  min={6}
                  max={12}
                  defaultValue={p.grade}
                  required
                />
              </label>
              <label>
                Subjects separated by commas
                <input
                  name="subjects"
                  defaultValue={p.subjects.join(", ")}
                  required
                />
              </label>
              <label>
                Goal
                <input name="goal" defaultValue={p.goal} />
              </label>
              <label>
                Exam date
                <input
                  name="target"
                  type="date"
                  defaultValue={p.target || ""}
                />
              </label>
              <label>
                Remind me this many days before
                <input
                  type="number"
                  name="reminder"
                  min={0}
                  max={30}
                  defaultValue={p.reminder ?? 1}
                  required
                />
              </label>
              <label>
                Study minutes per day
                <input
                  type="number"
                  name="minutes"
                  min={1}
                  max={1440}
                  defaultValue={p.minutes}
                  required
                />
              </label>
              <button disabled={busy}>Save changes</button>
            </form>
          </details>
        </section>
      )}
      {tab === "Create Mock" && (
        <section>
          <h1 className="view-title">{t("Start a collection")}</h1>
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
            <button disabled={busy}>{t("Continue to upload")}</button>
          </form>
        </section>
      )}
      {["Home", "My Exams"].includes(tab) && (
        <>
          {tab === "Home" ? (
            <h2>{t("My Exams")}</h2>
          ) : (
            <h1 className="view-title">{t("My Exams")}</h1>
          )}
          {!list.length && <p>Create a collection to save your first mock.</p>}
          {list.map((c) => (
            <section key={c.id}>
              <small>
                {c.subject} · {c.question_count} saved questions
              </small>
              <h2>{c.name}</h2>
              {!c.catalog_key && (
                <>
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
                    {busy
                      ? "Updating…"
                      : c.files.length
                        ? c.files.join(" · ")
                        : ""}
                  </p>
                  {c.upload_errors?.map(({ name, reason }) => {
                    const [kind, number, expected] = reason.split("/");
                    const messages: Record<string, string> = {
                      budget:
                        "Processing stopped at the local AI spending limit.",
                      service: "The AI service was unavailable.",
                      marks: "The marks do not add up to the printed total.",
                      section:
                        "The marks in the section starting at question " +
                        number +
                        " do not match the instructions.",
                      boundary:
                        "Question boundaries on page " +
                        number +
                        " could not be confirmed.",
                      count:
                        "Found " +
                        number +
                        " questions. The paper specifies " +
                        expected +
                        ".",
                      missing:
                        "No matching questions were found for this subject.",
                      attachment:
                        "A diagram or map for question " +
                        number +
                        " could not be attached.",
                      size: "The question images exceed the processing limit.",
                    };
                    return (
                      <p role="alert" key={name}>
                        <strong>{name}</strong>{" "}
                        {messages[kind] ||
                          "We could not verify the extracted page data."}{" "}
                        Your upload and completed work are saved.
                      </p>
                    );
                  })}
                  {!!c.upload_errors?.length && (
                    <button
                      disabled={busy}
                      onClick={() =>
                        run(async () => {
                          await api(
                            "/student/collections/" + c.id + "/retry",
                            {},
                          );
                        })
                      }
                    >
                      Retry failed uploads
                    </button>
                  )}
                  {c.files.length > 0 && (
                    <button
                      onClick={() =>
                        run(async () => {
                          if (
                            confirm(
                              "Delete all pending files in this collection? Saved questions and mocks will stay.",
                            )
                          )
                            await api(
                              "/student/collections/" + c.id + "/clear",
                              {},
                            );
                        })
                      }
                    >
                      Discard pending uploads
                    </button>
                  )}
                  <button
                    disabled={busy || !(c.files.length || c.question_count)}
                    onClick={() =>
                      run(async () => {
                        const generated = await api(
                          "/student/collections/" + c.id + "/generate",
                          {},
                        );
                        show(
                          generated.identified +
                            " identified · " +
                            generated.duplicates +
                            " duplicates removed · " +
                            generated.unique +
                            " unique questions saved",
                        );
                        if (generated.excluded)
                          fail(
                            generated.excluded +
                              " questions excluded because the text or a required visual was unreadable.",
                          );
                      })
                    }
                  >
                    {t("Generate mock")}
                  </button>
                  {c.question_count > 0 && !c.files.length && (
                    <button
                      className="ghost"
                      disabled={busy}
                      onClick={() =>
                        run(async () => {
                          await api(
                            "/student/collections/" +
                              c.id +
                              "/generate?frequent=true",
                            {},
                          );
                          show(
                            "Mock saved using questions found in two or more papers.",
                          );
                        })
                      }
                    >
                      {t("Frequently asked questions")}
                    </button>
                  )}
                  {c.question_count > 0 && (
                    <Review cid={c.id} refresh={refresh} />
                  )}
                </>
              )}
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
        <Library
          language={p.language}
          board={p.board}
          grade={p.grade}
          start={start}
        />
      )}
      {["Performance", "Results"].includes(tab) && (
        <History language={p.language} charts={tab === "Performance"} />
      )}
    </div>
  );
}

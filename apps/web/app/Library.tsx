import { locale } from "./locale";
import { useState, useEffect } from "react";
import { api } from "./client";
type Paper = {
  id: string;
  title: string;
  saved: boolean;
  download: boolean;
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
  language,
  board,
  grade,
  start,
}: {
  board: string;
  grade: number;
  language: string;
  start: (id: string) => void;
}) {
  const { t } = locale(language);
  const [papers, set] = useState<Paper[]>([]),
    [b, select] = useState(board),
    [g, choose] = useState(grade),
    [saved, onlySaved] = useState(false),
    [query, search] = useState(""),
    [err, fail] = useState("");
  useEffect(() => {
    api("/student/library")
      .then(set)
      .catch((e) => fail(e.message));
  }, []);
  const matches = papers.filter(
    (x) =>
      (!saved || x.saved) &&
      x.board === b &&
      x.grade === g &&
      [x.title, x.subject, x.syllabus, x.type, x.difficulty, x.minutes, x.marks]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  return (
    <section>
      <h1 className="view-title">{t("Mock Tests")}</h1>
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
      <label>
        <input
          type="checkbox"
          checked={saved}
          onChange={(e) => onlySaved(e.target.checked)}
        />{" "}
        Bookmarks only
      </label>
      {err && <p role="alert">{err}</p>}
      {!matches.length && <p>No approved papers match your selection yet.</p>}
      {matches.map((x) => (
        <article key={x.id}>
          <h2>{x.title}</h2>
          <p>
            {x.subject} · {x.type} · {x.difficulty} · {x.count} questions ·{" "}
            {x.minutes} minutes · {x.marks} marks
          </p>
          <p>{x.syllabus}</p>
          <button
            className="ghost"
            aria-pressed={x.saved}
            onClick={() =>
              api("/student/library/" + x.id + "/bookmark", {})
                .then((r) =>
                  set((prev) =>
                    prev.map((y) =>
                      x.id === y.id ? { ...y, saved: r.saved } : y,
                    ),
                  ),
                )
                .catch((e) => fail(e.message))
            }
          >
            {x.saved ? "Bookmarked" : "Bookmark"}
          </button>
          {x.download && (
            <button
              className="ghost"
              onClick={async () => {
                try {
                  const rows = await api("/student/library/" + x.id + "/print");
                  const frame = document.createElement("iframe");
                  frame.style.cssText =
                    "position:fixed;left:-10000px;top:0;width:800px;height:1000px";
                  frame.title = "Printable examination";
                  frame.tabIndex = -1;
                  frame.setAttribute("aria-hidden", "true");
                  document.body.append(frame);
                  const doc = frame.contentDocument!;
                  doc.title = x.title;
                  const main = doc.createElement("main");
                  main.setAttribute("aria-label", "Printable examination");
                  doc.body.append(main);
                  const heading = doc.createElement("h1");
                  heading.textContent = x.title;
                  main.append(heading);
                  for (const [i, q] of rows.entries()) {
                    if (q.section !== rows[i - 1]?.section) {
                      const title = doc.createElement("h2");
                      title.textContent = q.section;
                      main.append(title);
                    }
                    const p = doc.createElement("p");
                    p.style.breakInside = "avoid";
                    p.dir = "auto";
                    p.style.whiteSpace = "pre-wrap";
                    p.textContent = [
                      i + 1 + ". " + q.text + " [" + q.marks + "]",
                      ...[...q.options, ...q.subparts].map(
                        (z) => z.label + ". " + z.text,
                      ),
                    ].join("\n");
                    if (q.figure) {
                      const picture = doc.createElement("img");
                      picture.alt = "Question diagram";
                      picture.style.cssText =
                        "display:block;max-width:100%;max-height:400px";
                      picture.src = q.figure;
                      p.append(picture);
                      await picture.decode();
                    }
                    main.append(p);
                  }
                  frame.contentWindow!.print();
                  setTimeout(() => frame.remove(), 60000);
                } catch (e) {
                  fail(String(e));
                }
              }}
            >
              Print / Save PDF
            </button>
          )}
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

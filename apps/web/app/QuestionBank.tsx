import { useRef, useState } from "react";
import type { Question, Tags } from "./QuestionEditor";

type Copy = Pick<
  Question,
  | "number"
  | "page"
  | "line"
  | "ordinal"
  | "tags"
  | "confirmed"
  | "text"
  | "options"
  | "subparts"
  | "answer"
  | "marks"
> & { filename: string; document_id: string };
const keys: (keyof Tags)[] = [
  "subject",
  "topic",
  "chapter",
  "format",
  "difficulty",
];

export default function QuestionBank({
  load,
  review,
}: {
  load: () => Promise<Copy[][]>;
  review: (document: string, ordinal: number) => Promise<void>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [groups, setGroups] = useState<Copy[][]>([]);
  const [filters, setFilters] = useState<Partial<Tags>>({});
  const [duplicates, setDuplicates] = useState(false);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const sources = groups.flat();
  const matches = (q: Copy) =>
    keys.every((k) => filters[k] === undefined || q.tags[k] === filters[k]) &&
    [q.text, ...q.options.map((p) => p.text), ...q.subparts.map((p) => p.text)]
      .join(" ")
      .toLowerCase()
      .includes(search.toLowerCase().trim());
  const visible = groups.filter(
    (g) => (!duplicates || g.length > 1) && g.some(matches),
  );

  return (
    <>
      <button
        className="link"
        type="button"
        onClick={async () => {
          setFilters({});
          setSearch("");
          setDuplicates(false);
          setError("");
          setGroups([]);
          dialog.current?.showModal();
          setBusy(true);
          try {
            setGroups(await load());
          } catch {
            setError("Could not load the question bank. Please reopen it.");
          } finally {
            setBusy(false);
          }
        }}
      >
        Question bank
      </button>
      <dialog ref={dialog} className="editor bank" aria-label="Question bank">
        <header>
          <h2>Question bank</h2>
          <button onClick={() => dialog.current?.close()}>Close</button>
        </header>
        <div role="status">
          {busy
            ? "Loading…"
            : visible.length +
              " of " +
              groups.length +
              " unique questions · " +
              sources.length +
              " source entries"}
        </div>
        <label>
          Search questions
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </label>
        <div className="tag-fields">
          {keys.map((k) => (
            <label key={k}>
              {k}
              <select
                value={filters[k] === undefined ? "*" : "=" + filters[k]}
                onChange={(e) =>
                  setFilters({
                    ...filters,
                    [k]:
                      e.target.value === "*"
                        ? undefined
                        : e.target.value.slice(1),
                  })
                }
              >
                <option value="*">All</option>
                {[...new Set(sources.map((q) => q.tags[k]))].sort().map((t) => (
                  <option key={t} value={"=" + t}>
                    {t || "Untagged"}
                  </option>
                ))}
              </select>
            </label>
          ))}
        </div>
        <label className="pick">
          <input
            type="checkbox"
            checked={duplicates}
            onChange={(e) => setDuplicates(e.target.checked)}
          />
          Show duplicates only
        </label>
        {error && <div role="alert">{error}</div>}
        {!busy && !error && !visible.length && <p>No matching questions.</p>}
        {visible.map((group) => {
          const q = group.find(matches)!;
          return (
            <article key={q.document_id + ":" + q.ordinal}>
              <b>{q.text || "Multipart question"}</b>
              {[...q.subparts, ...q.options].map((part, i) => (
                <div key={i}>
                  ({part.label}) {part.text}
                </div>
              ))}
              <details open={group.length === 1}>
                <summary>
                  {group.length === 1
                    ? "Source"
                    : group.length + " matching sources"}
                </summary>
                {group.map((copy) => (
                  <div
                    className="copy"
                    key={copy.document_id + ":" + copy.ordinal}
                  >
                    <div>
                      {copy.filename} ·{" "}
                      {copy.filename.toLowerCase().endsWith(".pdf")
                        ? "Page"
                        : "Section"}{" "}
                      {copy.page}
                      {" · Q"}
                      {copy.number} · {copy.confirmed ? "Confirmed" : "Draft"}
                      <div>
                        <small>
                          {keys
                            .map((k) => copy.tags[k])
                            .filter(Boolean)
                            .join(" · ") || "Untagged"}
                        </small>
                      </div>
                    </div>
                    <button
                      disabled={busy}
                      onClick={async () => {
                        setBusy(true);
                        setError("");
                        try {
                          await review(copy.document_id, copy.ordinal);
                          dialog.current?.close();
                        } catch {
                          setError(
                            "Source changed or unavailable. Reopen the bank to refresh.",
                          );
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      Review source
                    </button>
                  </div>
                ))}
              </details>
            </article>
          );
        })}
      </dialog>
    </>
  );
}

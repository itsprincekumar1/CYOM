import { useRef, useState } from "react";

type Part = { label: string; text: string };
export type Tags = {
  subject: string;
  chapter: string;
  topic: string;
  format: string;
  difficulty: string;
};
type Content = {
  tags: Tags;
  number: string;
  section: string;
  text: string;
  marks: number | null;
  options: Part[];
  subparts: Part[];
  answer: string | null;
};
export type Question = Content & {
  source_id: string | null;
  original: Omit<Content, "tags">;
  ordinal: number;
  revision: number;
  confirmed: boolean;
  page: number;
  line: number;
};
type Props = {
  question: Question;
  filename: string;
  source: string;
  confidence: number | null;
  getOriginal?: () => Promise<{ text: string; confidence: number | null }>;
  save: (
    values: Content & { revision: number; confirmed: boolean },
  ) => Promise<void>;
};

function fields(q: Content): Content {
  const { number, section, text, marks, options, subparts, answer, tags } = q;
  return { number, section, text, marks, options, subparts, answer, tags };
}

export default function QuestionEditor({
  question: q,
  filename,
  source,
  confidence,
  getOriginal,
  save,
}: Props) {
  const [snapshot, setSnapshot] = useState<{
    text: string;
    confidence: number | null;
  }>();
  const [sourceError, setSourceError] = useState(false);
  const [loading, setLoading] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const [draft, setDraft] = useState(fields(q));
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  function parts(key: "options" | "subparts", title: string) {
    const items = draft[key];
    const change = (i: number, patch: Partial<Part>) =>
      setDraft({
        ...draft,
        [key]: items.map((p, j) => (i === j ? { ...p, ...patch } : p)),
      });
    return (
      <div>
        {items.map((part, i) => (
          <div key={i} className="part">
            <input
              aria-label={title + " label " + (i + 1)}
              value={part.label}
              required
              maxLength={32}
              placeholder="Label"
              onChange={(e) => change(i, { label: e.target.value })}
            />
            <textarea
              aria-label={title + " text " + (i + 1)}
              required
              value={part.text}
              onChange={(e) => change(i, { text: e.target.value })}
            />
            <button
              type="button"
              className="link"
              aria-label={"Remove " + title + " " + (i + 1)}
              onClick={() =>
                setDraft({ ...draft, [key]: items.filter((_, j) => j !== i) })
              }
            >
              ×
            </button>
          </div>
        ))}
        <button
          type="button"
          className="link"
          onClick={() =>
            setDraft({ ...draft, [key]: [...items, { label: "", text: "" }] })
          }
        >
          Add {title}
        </button>
      </div>
    );
  }

  return (
    <>
      {sourceError && (
        <div role="alert">Saved source unavailable. Reopen the review.</div>
      )}
      <button
        className="link"
        disabled={loading}
        onClick={async () => {
          if (getOriginal) {
            setSourceError(false);
            setLoading(true);
            try {
              setSnapshot(await getOriginal());
            } catch {
              setSourceError(true);
              return;
            } finally {
              setLoading(false);
            }
          }
          setDraft(fields(q));
          setError("");
          dialog.current?.showModal();
          requestAnimationFrame(() =>
            dialog.current
              ?.querySelector("mark")
              ?.scrollIntoView({ block: "center" }),
          );
        }}
      >
        {q.confirmed ? "Edit confirmed question" : "Review and correct"}
      </button>
      <dialog
        ref={dialog}
        className="editor"
        aria-label="Review question"
        onCancel={(e) => {
          if (saving) e.preventDefault();
        }}
      >
        <header>
          <h2>Review question {q.number}</h2>
          <button disabled={saving} onClick={() => dialog.current?.close()}>
            Cancel
          </button>
        </header>
        <div className="review-columns">
          <div>
            <h3>
              {snapshot
                ? "Original source before reprocessing"
                : "Original source"}
            </h3>
            <small>
              {filename} ·{" "}
              {filename.toLowerCase().endsWith(".pdf") ? "Page" : "Section"}{" "}
              {q.page}
              {" · Line "}
              {q.line} ·{" "}
              {(snapshot || { confidence }).confidence === null
                ? "Embedded text"
                : "OCR " + (snapshot || { confidence }).confidence + "%"}
            </small>
            <pre>
              {(snapshot?.text ?? source)
                .split(/\r\n|[\r\n\u2028\u2029]/)
                .map((line, i) => (
                  <div key={i}>
                    {i + 1 === q.line ? <mark>{line}</mark> : line || " "}
                  </div>
                ))}
            </pre>
            <button
              className="link"
              disabled={saving}
              onClick={() =>
                setDraft(fields({ ...q.original, tags: draft.tags }))
              }
            >
              Restore original extraction in editor
            </button>
          </div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const confirmed =
                (e.nativeEvent as SubmitEvent).submitter?.getAttribute(
                  "value",
                ) === "confirm";
              setSaving(true);
              setError("");
              try {
                await save({
                  ...draft,
                  answer: draft.answer?.trim() || null,
                  revision: q.revision,
                  confirmed,
                });
                dialog.current?.close();
              } catch (err) {
                setError(
                  err instanceof Error ? err.message : "Unable to save.",
                );
              } finally {
                setSaving(false);
              }
            }}
          >
            <fieldset disabled={saving}>
              <legend>
                {q.confirmed ? "Confirmed" : "Needs review"} · Revision{" "}
                {q.revision}
              </legend>
              <label>
                Question number
                <input
                  required
                  maxLength={40}
                  value={draft.number}
                  onChange={(e) =>
                    setDraft({ ...draft, number: e.target.value })
                  }
                />
              </label>
              <label>
                Section
                <input
                  value={draft.section}
                  onChange={(e) =>
                    setDraft({ ...draft, section: e.target.value })
                  }
                />
              </label>
              <label>
                Question
                <textarea
                  rows={4}
                  required={!draft.subparts.length}
                  value={draft.text}
                  onChange={(e) => setDraft({ ...draft, text: e.target.value })}
                />
              </label>
              {parts("subparts", "subpart")}
              {parts("options", "option")}
              <label>
                Marks
                <input
                  type="number"
                  min="0"
                  step="any"
                  value={draft.marks ?? ""}
                  onChange={(e) =>
                    setDraft({
                      ...draft,
                      marks:
                        e.target.value === "" ? null : Number(e.target.value),
                    })
                  }
                />
              </label>
              <label>
                Answer key
                <textarea
                  value={draft.answer ?? ""}
                  onChange={(e) =>
                    setDraft({ ...draft, answer: e.target.value })
                  }
                />
              </label>
              <div className="tag-fields">
                {(["subject", "chapter", "topic"] as const).map((k) => (
                  <label key={k}>
                    {k}
                    <input
                      maxLength={k === "subject" ? 100 : 120}
                      value={draft.tags[k]}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          tags: { ...draft.tags, [k]: e.target.value },
                        })
                      }
                    />
                  </label>
                ))}
                {(["format", "difficulty"] as const).map((k) => (
                  <label key={k}>
                    {k}
                    <select
                      value={draft.tags[k]}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          tags: { ...draft.tags, [k]: e.target.value },
                        })
                      }
                    >
                      <option value="">Untagged</option>
                      {(k === "format"
                        ? [
                            "MCQ",
                            "Multiple select",
                            "Numerical",
                            "Short answer",
                            "Long answer",
                            "True/false",
                            "Multipart",
                            "Other",
                          ]
                        : ["Easy", "Medium", "Hard"]
                      ).map((v) => (
                        <option key={v}>{v}</option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
              {error && <div role="alert">{error}</div>}
              {q.confirmed && (
                <small>Saving a draft reopens this question for review.</small>
              )}
              <button className="link" type="submit" value="draft">
                Save draft
              </button>
              <button type="submit" value="confirm">
                Save and confirm
              </button>
            </fieldset>
          </form>
        </div>
      </dialog>
    </>
  );
}

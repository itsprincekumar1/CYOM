import QuestionBank from "./QuestionBank";
import { useEffect, useState } from "react";

import QuestionEditor, { type Question } from "./QuestionEditor";
type DocumentRow = {
  id: string;
  filename: string;
  size_bytes: number;
  status: string;
  reprocess_pages: number[] | null;
  reprocess_failed: boolean;
};

export default function Documents({
  workspace,
  project,
}: {
  workspace: string;
  project: string;
}) {
  const base =
    "/api/workspaces/" + workspace + "/projects/" + project + "/documents";
  const [rows, setRows] = useState<DocumentRow[]>([]);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");

  const [open, setOpen] = useState(false);
  const [preview, setPreview] = useState<{
    id: string;
    questions: Question[];
    pages: { number: number; text: string; confidence: number | null }[];
  }>();
  const [selected, setSelected] = useState<number[]>([]);
  const pending = rows.some(
    (row) =>
      row.reprocess_pages ||
      ["queued", "scanning", "extracting"].includes(row.status),
  );

  useEffect(() => {
    if (!pending || busy || !open) return;
    let stopped = false;
    async function refresh() {
      try {
        const r = await fetch(base, { cache: "no-store" });
        if (r.status === 401) window.location.reload();
        if (!r.ok) throw new Error();
        const next = await r.json();
        if (!stopped) setRows(next);
      } catch {
        if (!stopped) setMessage("Status unavailable. Reconnecting...");
      }
    }
    const timer = setInterval(refresh, 3000);
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [pending, busy, open, base]);

  async function request(path: string, options?: RequestInit) {
    const r = await fetch(base + path, { cache: "no-store", ...options });
    if (!r.ok) {
      if (r.status === 401) window.location.reload();
      const info = await r.json().catch(() => null);
      throw new Error(info?.detail || "Request failed. Try again.");
    }
    return r;
  }

  async function run(label: string, task: () => Promise<void>) {
    setBusy(label);
    setMessage("");
    try {
      await task();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Try again.");
    } finally {
      setBusy("");
    }
  }

  async function upload(files: File[]) {
    const results = [];
    for (const [i, file] of files.entries()) {
      setBusy("Uploading " + (i + 1) + " of " + files.length);
      try {
        if (file.size > 8 * 1024 * 1024) throw new Error("Exceeds 8 MiB.");
        const r = await request("", {
          method: "POST",
          body: file,
          headers: {
            "X-CYOM": "1",
            "X-Filename": encodeURIComponent(file.name),
            "Content-Type": "application/octet-stream",
          },
        });
        const doc: DocumentRow = await r.json();
        setRows((old) => [doc, ...old.filter((d) => d.id !== doc.id)]);
        if (r.status === 200)
          results.push(file.name + " already stored as " + doc.filename);
      } catch (e) {
        results.push(
          file.name +
            ": " +
            (e instanceof Error ? e.message : "Upload failed."),
        );
      }
    }
    setMessage(results.join(" · ") || "Upload complete.");
  }

  async function download(doc: DocumentRow) {
    const headers = { "X-CYOM": "1" };
    const path = "/" + doc.id;
    const { ticket } = await (
      await request(path + "/ticket", { method: "POST", headers })
    ).json();
    const r = await request(path + "/download", {
      method: "POST",
      headers: { ...headers, "X-Ticket": ticket },
    });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(await r.blob());
    link.download = doc.filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }

  return (
    <details
      onToggle={(e) => {
        setOpen(e.currentTarget.open);
        if (e.currentTarget.open && !busy)
          void run("Loading…", async () => {
            setRows(await (await request("")).json());
          });
      }}
    >
      <summary>Private documents</summary>
      <QuestionBank
        load={async () => (await request("/question-bank")).json()}
        review={async (id, ordinal) => {
          const docs = await (await request("")).json();
          const pages = await (await request("/" + id + "/pages")).json();
          const questions: Question[] = await (
            await request("/" + id + "/questions")
          ).json();
          if (!questions.some((q) => q.ordinal === ordinal))
            throw new Error("Source changed");
          setRows(docs);
          setSelected([]);
          setPreview({ id, pages, questions });
          requestAnimationFrame(() => {
            const item = document.getElementById(id + "-" + ordinal);
            item?.focus();
            item?.scrollIntoView({ block: "center" });
          });
        }}
      />

      <form
        onSubmit={(e) => {
          e.preventDefault();
          const input = e.currentTarget.elements.namedItem(
            "files",
          ) as HTMLInputElement;
          const files = Array.from(input.files || []);
          input.value = "";
          void run("Uploading…", () => upload(files));
        }}
      >
        <label>
          PDF, DOCX, PNG or JPEG · up to 8 MiB each
          <input
            name="files"
            type="file"
            accept=".pdf,.docx,.png,.jpg,.jpeg"
            multiple
            required
            disabled={!!busy}
          />
        </label>
        <button disabled={!!busy}>Upload files</button>
      </form>
      <small role="status">{busy || message}</small>
      {rows.map((doc) => (
        <article key={doc.id}>
          <b>{doc.filename}</b> · {Math.ceil(doc.size_bytes / 1024)} KiB
          <div role="status">
            {
              (
                {
                  queued: "Queued for processing",
                  scanning: "Scanning for malware...",
                  extracting: "Reading text and questions...",
                  ready: "Text ready",
                  needs_ocr:
                    "Some pages are still unreadable after processing.",
                  quarantined: "Quarantined by scanner. Access blocked.",
                  failed:
                    "Processing failed. Check the file and scanner before retrying.",
                } as Record<string, string>
              )[doc.status]
            }
          </div>
          {doc.status === "failed" && (
            <button
              disabled={!!busy}
              onClick={() =>
                void run("Retrying...", async () => {
                  await request("/" + doc.id + "/retry", {
                    method: "POST",
                    headers: { "X-CYOM": "1" },
                  });
                  setRows(await (await request("")).json());
                })
              }
            >
              Retry processing
            </button>
          )}
          {["ready", "needs_ocr"].includes(doc.status) && (
            <>
              {doc.reprocess_failed && (
                <div role="alert">
                  Reprocessing failed. Previous results are intact. Select the
                  material again to retry.
                </div>
              )}
              {doc.reprocess_pages && (
                <div role="status">
                  Reprocessing {doc.reprocess_pages.length} selected. Reopen
                  review when complete.
                </div>
              )}
              <button
                className="link"
                disabled={!!busy || !!doc.reprocess_pages}
                onClick={() =>
                  void run("Loading text...", async () => {
                    if (preview?.id === doc.id) return setPreview(undefined);
                    const pages = await (
                      await request("/" + doc.id + "/pages")
                    ).json();
                    const questions = await (
                      await request("/" + doc.id + "/questions")
                    ).json();
                    setSelected([]);
                    setPreview({ id: doc.id, pages, questions });
                  })
                }
              >
                {preview?.id === doc.id
                  ? "Hide review"
                  : "Review text and questions"}
              </button>
              {preview?.id === doc.id && (
                <div className="preview">
                  <h4>
                    {preview.questions.length} questions ·{" "}
                    {preview.questions.filter((q) => q.confirmed).length}{" "}
                    confirmed
                  </h4>
                  <small>
                    Check the draft against the source. OCR scores describe text
                    recognition only.
                  </small>
                  <div className="rerun">
                    <small>
                      Only unreviewed questions starting on selected pages or
                      sections will be replaced. Saved drafts and confirmations
                      keep their original sources.
                    </small>
                    <button
                      disabled={!!busy || !selected.length}
                      onClick={() =>
                        void run("Queueing…", async () => {
                          await request("/" + doc.id + "/reprocess", {
                            method: "POST",
                            headers: {
                              "Content-Type": "application/json",
                              "X-CYOM": "1",
                            },
                            body: JSON.stringify({ pages: selected }),
                          });
                          setRows((old) =>
                            old.map((r) =>
                              r.id === doc.id
                                ? {
                                    ...r,
                                    reprocess_pages: selected,
                                    reprocess_failed: false,
                                  }
                                : r,
                            ),
                          );
                          setPreview(undefined);
                        })
                      }
                    >
                      Reprocess selected ({selected.length})
                    </button>
                  </div>
                  {preview.pages.map((page) => (
                    <div key={page.number}>
                      <label className="pick">
                        <input
                          type="checkbox"
                          checked={selected.includes(page.number)}
                          onChange={(e) =>
                            setSelected(
                              e.target.checked
                                ? [...selected, page.number]
                                : selected.filter((n) => n !== page.number),
                            )
                          }
                        />
                        Select{" "}
                        {doc.filename.toLowerCase().endsWith(".pdf")
                          ? "page"
                          : "section"}{" "}
                        {page.number}
                      </label>
                      <h4>
                        {doc.filename.toLowerCase().endsWith(".pdf")
                          ? "Page"
                          : "Section"}{" "}
                        {page.number}
                        {page.confidence !== null &&
                          " · OCR " + page.confidence + "%"}
                      </h4>
                      {(!page.text ||
                        (page.confidence !== null && page.confidence < 80)) && (
                        <b>Review needed</b>
                      )}
                      <pre>{page.text || "No readable text found."}</pre>
                      {preview.questions
                        .filter((q) => q.page === page.number)
                        .map((q) => (
                          <article
                            key={q.ordinal}
                            id={doc.id + "-" + q.ordinal}
                            tabIndex={-1}
                          >
                            <div>
                              <small>
                                {Object.values(q.tags)
                                  .filter(Boolean)
                                  .join(" · ") || "Untagged"}
                              </small>
                            </div>
                            <b>{q.confirmed ? "Confirmed" : "Needs review"}</b>
                            <br />
                            <small>
                              {q.section} · Line {q.line}
                              {q.marks !== null && " · " + q.marks + " marks"}
                            </small>
                            <div>
                              <b>{q.number}. </b>
                              {q.text || "Check missing question text"}
                            </div>
                            {[...q.subparts, ...q.options].map((part, i) => (
                              <div key={i}>
                                ({part.label}) {part.text}
                              </div>
                            ))}
                            <small>
                              {q.answer
                                ? "Answer: " + q.answer
                                : "No answer detected"}
                            </small>
                            <QuestionEditor
                              key={q.source_id || "live"}
                              question={q}
                              getOriginal={
                                q.source_id
                                  ? async () =>
                                      (
                                        await request(
                                          "/" +
                                            doc.id +
                                            "/sources/" +
                                            q.source_id,
                                        )
                                      ).json()
                                  : undefined
                              }
                              filename={doc.filename}
                              source={page.text}
                              confidence={page.confidence}
                              save={async (values) => {
                                const updated = await (
                                  await request(
                                    "/" + doc.id + "/questions/" + q.ordinal,
                                    {
                                      method: "PUT",
                                      headers: {
                                        "Content-Type": "application/json",
                                        "X-CYOM": "1",
                                      },
                                      body: JSON.stringify(values),
                                    },
                                  )
                                ).json();
                                setPreview(
                                  (old) =>
                                    old && {
                                      ...old,
                                      questions: old.questions.map((item) =>
                                        item.ordinal === updated.ordinal
                                          ? updated
                                          : item,
                                      ),
                                    },
                                );
                              }}
                            />
                          </article>
                        ))}
                    </div>
                  ))}
                </div>
              )}
              <button
                className="link"
                disabled={!!busy}
                onClick={() => void run("Downloading...", () => download(doc))}
              >
                Download original
              </button>
            </>
          )}
        </article>
      ))}
    </details>
  );
}

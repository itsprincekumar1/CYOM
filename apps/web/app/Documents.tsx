import { useState } from "react";

type DocumentRow = { id: string; filename: string; size_bytes: number };

export default function Documents({ workspace, project }: { workspace: string; project: string }) {
  const base = "/api/workspaces/" + workspace + "/projects/" + project + "/documents";
  const [rows, setRows] = useState<DocumentRow[]>([]);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");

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
    try { await task(); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Try again."); }
    finally { setBusy(""); }
  }

  async function upload(files: File[]) {
    const results = [];
    for (const [i, file] of files.entries()) {
      setBusy("Uploading " + (i + 1) + " of " + files.length);
      try {
        if (file.size > 8 * 1024 * 1024) throw new Error("Exceeds 8 MiB.");
        const r = await request("", {
          method: "POST", body: file,
          headers: { "X-CYOM": "1", "X-Filename": encodeURIComponent(file.name),
                     "Content-Type": "application/octet-stream" },
        });
        const doc: DocumentRow = await r.json();
        setRows(old => [doc, ...old.filter(d => d.id !== doc.id)]);
        if (r.status === 200) results.push(file.name + " already stored as " + doc.filename);
      } catch (e) {
        results.push(file.name + ": " + (e instanceof Error ? e.message : "Upload failed."));
      }
    }
    setMessage(results.join(" · ") || "Upload complete.");
  }

  async function download(doc: DocumentRow) {
    const headers = { "X-CYOM": "1" };
    const path = "/" + doc.id;
    const { ticket } = await (await request(path + "/ticket", { method: "POST", headers })).json();
    const r = await request(path + "/download", {
      method: "POST", headers: { ...headers, "X-Ticket": ticket },
    });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(await r.blob());
    link.download = doc.filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }

  return <details onToggle={e => {
    if (e.currentTarget.open && !busy) void run("Loading…", async () => {
      setRows(await (await request("")).json());
    });
  }}>
    <summary>Private documents</summary>
    <form onSubmit={e => {
      e.preventDefault();
      const input = e.currentTarget.elements.namedItem("files") as HTMLInputElement;
      const files = Array.from(input.files || []);
      input.value = "";
      void run("Uploading…", () => upload(files));
    }}>
      <label>PDF or DOCX · up to 8 MiB each
        <input name="files" type="file" accept=".pdf,.docx" multiple required disabled={!!busy} />
      </label>
      <button disabled={!!busy}>Upload files</button>
    </form>
    <small role="status">{busy || message}</small>
    {rows.map(doc => <button key={doc.id} className="link" disabled={!!busy}
      onClick={() => void run("Downloading…", () => download(doc))}>
      Download {doc.filename} · {Math.ceil(doc.size_bytes / 1024)} KiB
    </button>)}
  </details>;
}

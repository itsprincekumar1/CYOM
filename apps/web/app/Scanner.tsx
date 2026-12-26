import { useState } from "react";
export default function Scanner({
  submit,
}: {
  submit: (file: File) => Promise<void>;
}) {
  const [pages, set] = useState<File[]>([]),
    [busy, wait] = useState(false),
    [msg, say] = useState("");
  async function send() {
    wait(true);
    say("");
    try {
      const { PDFDocument } = await import("pdf-lib");
      const doc = await PDFDocument.create();
      for (const f of pages) {
        const bitmap = await createImageBitmap(f);
        const ratio = Math.min(1, 1800 / Math.max(bitmap.width, bitmap.height));
        const canvas = document.createElement("canvas");
        canvas.width = Math.round(bitmap.width * ratio);
        canvas.height = Math.round(bitmap.height * ratio);
        canvas
          .getContext("2d")!
          .drawImage(bitmap, 0, 0, canvas.width, canvas.height);
        bitmap.close();
        const photo = await doc.embedJpg(canvas.toDataURL("image/jpeg", 0.82));
        doc.addPage([photo.width, photo.height]).drawImage(photo);
      }
      const pdf = new File([new Uint8Array(await doc.save())], "answers.pdf", {
        type: "application/pdf",
      });
      if (pdf.size > 20971520) throw Error("PDF exceeds 20 MiB.");
      await submit(pdf);
    } catch (e) {
      say(String(e));
    } finally {
      wait(false);
    }
  }
  return (
    <details>
      <summary>Scan pages with your camera</summary>
      <p>Add photos in order. The PDF is assembled on this device.</p>
      <label>
        Add a page
        <input
          type="file"
          capture="environment"
          accept="image/*"
          disabled={busy || pages.length >= 30}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) set([...pages, f]);
            e.target.value = "";
          }}
        />
      </label>
      {pages.map((f, i) => (
        <div key={i}>
          Page {i + 1} · {f.name}{" "}
          <button
            disabled={busy}
            className="ghost"
            onClick={() => set(pages.filter((_, n) => n !== i))}
          >
            Remove
          </button>
        </div>
      ))}
      <button disabled={busy || !pages.length} onClick={send}>
        Submit {pages.length} pages as one PDF
      </button>
      <p role="status">{msg}</p>
    </details>
  );
}

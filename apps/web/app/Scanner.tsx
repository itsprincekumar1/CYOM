import { useEffect, useRef, useState } from "react";

type SheetPage = { file: File; turns: number; id: string };

function Preview({ page, number }: { page: SheetPage; number: number }) {
  const image = useRef<HTMLImageElement>(null);
  useEffect(() => {
    const url = URL.createObjectURL(page.file);
    if (image.current) image.current.src = url;
    return () => URL.revokeObjectURL(url);
  }, [page.file]);
  // A rotating object URL is available only in the student's browser.
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      ref={image}
      alt={"Preview of page " + number}
      style={{
        width: "100%",
        height: 180,
        objectFit: "contain",
        transform: "rotate(" + page.turns * 90 + "deg)",
        maxWidth: 180,
      }}
    />
  );
}
export default function Scanner({
  submit,
}: {
  submit: (file: File) => Promise<void>;
}) {
  const [pages, set] = useState<SheetPage[]>([]),
    [busy, wait] = useState(false),
    [msg, say] = useState("");
  async function send() {
    wait(true);
    say("");
    try {
      const { PDFDocument } = await import("pdf-lib");
      const doc = await PDFDocument.create();
      for (const { file, turns } of pages) {
        const bitmap = await createImageBitmap(file);
        const ratio = Math.min(1, 1800 / Math.max(bitmap.width, bitmap.height));
        const canvas = document.createElement("canvas");
        const w = Math.round(bitmap.width * ratio),
          h = Math.round(bitmap.height * ratio);
        canvas.width = turns % 2 ? h : w;
        canvas.height = turns % 2 ? w : h;
        const ctx = canvas.getContext("2d")!;
        ctx.translate(canvas.width / 2, canvas.height / 2);
        ctx.rotate((turns * Math.PI) / 2);
        ctx.drawImage(bitmap, -w / 2, -h / 2, w, h);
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
            if (f)
              set([...pages, { file: f, turns: 0, id: crypto.randomUUID() }]);
            e.target.value = "";
          }}
        />
      </label>
      {pages.map((page, i) => (
        <section key={page.id}>
          <Preview page={page} number={i + 1} />
          <p>
            Page {i + 1} · {page.file.name}
          </p>
          <button
            className="ghost"
            disabled={busy}
            aria-label={"Rotate page " + (i + 1)}
            onClick={() =>
              set(
                pages.map((p, n) =>
                  i === n ? { ...p, turns: (p.turns + 1) % 4 } : p,
                ),
              )
            }
          >
            Rotate
          </button>
          {i > 0 && (
            <button
              className="ghost"
              disabled={busy}
              aria-label={"Move page " + (i + 1) + " up"}
              onClick={() => {
                const next = [...pages];
                [next[i - 1], next[i]] = [next[i], next[i - 1]];
                set(next);
              }}
            >
              Move up
            </button>
          )}
          <button
            disabled={busy}
            className="ghost"
            onClick={() => set(pages.filter((_, n) => n !== i))}
          >
            Remove
          </button>
        </section>
      ))}
      <button disabled={busy || !pages.length} onClick={send}>
        Submit {pages.length} pages as one PDF
      </button>
      <p role="status">{msg}</p>
    </details>
  );
}

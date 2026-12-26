import { useState } from "react";
export default function Account() {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  return (
    <details>
      <summary>Export or delete my data</summary>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          const action = (e.nativeEvent as SubmitEvent).submitter?.getAttribute(
            "value",
          );
          if (
            action === "delete" &&
            !confirm(
              "Permanently delete your account, collections, files and results? This cannot be undone.",
            )
          )
            return;
          setBusy(true);
          setMessage("");
          try {
            const r = await fetch("/api/account/" + action, {
              method: "POST",
              headers: { "X-CYOM": "1", "Content-Type": "application/json" },
              body: JSON.stringify({ password: f.get("password") }),
            });
            if (!r.ok) throw new Error((await r.json()).detail);
            if (action === "delete") return location.reload();
            const a = document.createElement("a");
            a.href = URL.createObjectURL(await r.blob());
            a.download = "cyom.zip";
            a.click();
            setTimeout(() => URL.revokeObjectURL(a.href), 30000);
          } catch (err) {
            setMessage(err instanceof Error ? err.message : "Please retry.");
          } finally {
            setBusy(false);
          }
        }}
      >
        <small>
          Exports include personal data and cleared source documents. Keep the
          ZIP file private.
        </small>
        <label>
          Current password (leave blank within 5 minutes of Google or phone
          sign-in)
          <input
            type="password"
            autoComplete="current-password"
            name="password"
          />
        </label>
        <button value="export" disabled={busy}>
          Download my data
        </button>
        <button className="danger" value="delete" disabled={busy}>
          Delete my account
        </button>
        <div role="status">{message}</div>
      </form>
    </details>
  );
}

import { useEffect, useState } from "react";
import { api } from "./client";
export default function Account() {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [google, setGoogle] = useState<{
    linked: boolean;
    can_link: boolean;
  }>();
  useEffect(() => {
    api("/auth/provider/google/status")
      .then(setGoogle)
      .catch(() => setGoogle(undefined));
  }, []);
  return (
    <>
      {google?.linked && <p>Google sign-in connected</p>}
      {google?.can_link && (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const password = new FormData(e.currentTarget).get("password");
            setBusy(true);
            try {
              const res = await api("/auth/provider/google/link", { password });
              location.assign(res.url);
            } catch (err) {
              setMessage(err instanceof Error ? err.message : "Try again.");
              setBusy(false);
            }
          }}
        >
          <h2>Connect Google</h2>
          <p>
            Confirm your password, then choose the Google account with the same
            email within five minutes. Your exams and results stay here.
          </p>
          <label>
            Confirm password
            <input
              required
              type="password"
              autoComplete="current-password"
              name="password"
            />
          </label>
          <button disabled={busy}>Connect Google</button>
          {message && <p role="status">{message}</p>}
        </form>
      )}
      <details>
        <summary>Export or delete my data</summary>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            const action = (
              e.nativeEvent as SubmitEvent
            ).submitter?.getAttribute("value");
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
    </>
  );
}

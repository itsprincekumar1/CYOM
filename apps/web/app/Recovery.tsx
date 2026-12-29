import { useState } from "react";
export default function Recovery({ verify = false }: { verify?: boolean }) {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent<HTMLFormElement>, action: string) {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await fetch("/api/auth/" + action, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CYOM": "1" },
        body: JSON.stringify(Object.fromEntries(new FormData(e.currentTarget))),
      });
      if (!r.ok) throw new Error((await r.json()).detail);
      if (action === "verify") return location.reload();
      setMessage(
        action === "reset"
          ? "Password changed. Sign in again."
          : "Check your email for a code. It expires in 20 minutes.",
      );
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Try again.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <details>
      <summary>{verify ? "Verify email" : "Forgot password?"}</summary>
      <form onSubmit={(e) => submit(e, verify ? "verification" : "forgot")}>
        {!verify && (
          <label>
            Account email
            <input type="email" name="email" required />
          </label>
        )}
        <button disabled={busy}>Send code</button>
      </form>
      <div role="status">{message}</div>
      <form onSubmit={(e) => submit(e, verify ? "verify" : "reset")}>
        <label>
          {verify ? "Email code (6 digits)" : "Email code"}
          <input
            required
            name="code"
            autoComplete="one-time-code"
            inputMode={verify ? "numeric" : undefined}
            pattern={verify ? "[0-9]{6}" : undefined}
            maxLength={verify ? 6 : undefined}
          />
        </label>
        {!verify && (
          <label>
            New password
            <input
              required
              autoComplete="new-password"
              name="password"
              minLength={15}
              maxLength={128}
              type="password"
            />
          </label>
        )}
        <button disabled={busy}>
          {verify ? "Verify email" : "Change password"}
        </button>
      </form>
    </details>
  );
}

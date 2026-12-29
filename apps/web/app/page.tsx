"use client";
import { useState, useEffect } from "react";
import Recovery from "./Recovery";
import Student from "./Student";

import { api } from "./client";
export default function Home() {
  const [providers, methods] = useState<string[]>([]);
  const [stage, set] = useState("loading"),
    [error, fail] = useState(""),
    [dark, theme] = useState(false);
  useEffect(() => {
    queueMicrotask(() => theme(localStorage.theme === "dark"));
    api("/auth/provider/available")
      .then(methods)
      .catch(() => methods([]));
    const message = new URLSearchParams(location.search).get("login");
    if (message)
      queueMicrotask(() => {
        set("login");
        fail(
          message === "linked"
            ? "Google connected. You can now sign in either way."
            : message === "link-failed"
              ? "Google was not connected. Retry from Settings with your matching Google email."
              : message === "existing"
                ? "Sign in with your password, then open Settings to connect Google."
                : "Sign-in failed. Please retry.",
        );
        history.replaceState(null, "", "/");
      });
    api("/auth/me")
      .then((u) => set(u.verified ? "student" : "verify"))
      .catch(() => set(message ? "login" : "home"));
  }, []);
  const demo = stage === "demo",
    login = stage === "login",
    signup = stage === "register";
  return (
    <div className={dark ? "shell dark" : "shell"}>
      <main>
        <header>
          <button className="brand" onClick={() => location.reload()}>
            <svg width="40" height="40" viewBox="0 0 40 40" aria-hidden>
              <rect width="40" height="40" rx="12" fill="#5145d9" />
              <path
                d="M27 10H11V30H27V23M17 17L21 21L31 11"
                stroke="white"
                strokeWidth="3"
                fill="none"
              />
            </svg>
            CYOM
          </button>
          <button
            className="ghost"
            onClick={() => {
              theme(!dark);
              localStorage.theme = dark ? "light" : "dark";
            }}
          >
            {dark ? "Light" : "Dark"} mode
          </button>
          {["student", "verify"].includes(stage) ? (
            <button
              onClick={() =>
                api("/auth/logout", {})
                  .then(() => location.reload())
                  .catch((e) => fail(e.message))
              }
            >
              Sign out
            </button>
          ) : (
            <button onClick={() => set("login")}>Sign in</button>
          )}
        </header>
        {error && <p role="alert">{error}</p>}
        {stage === "loading" && <p>Opening CYOM…</p>}
        {stage === "student" && <Student />}
        {stage === "verify" && (
          <section>
            <h1 className="view-title">Confirm your email to continue</h1>
            <Recovery verify />
          </section>
        )}
        {demo && (
          <section>
            <small>Sample paper · Mathematics</small>
            <h1 className="view-title">Try these on paper</h1>
            <p>1. Solve 3x + 7 = 28.</p>
            <p>2. A square has perimeter 48 cm. Find its area.</p>
            <details>
              <summary>Check your work</summary>1. x = 7 · 2. 144 cm²
            </details>
            <button onClick={() => set("register")}>Create account</button>
          </section>
        )}
        {stage === "home" && (
          <div className="hero">
            <article>
              <small>For classes 6–12 · India</small>
              <h1>
                Your papers.
                <br />
                <em>Your exam.</em>
              </h1>
              <p>
                Turn question papers into a timed mock. Write by hand, just like
                exam day.
              </p>
              <button onClick={() => set("register")}>
                Create your account →
              </button>{" "}
              <button className="ghost" onClick={() => set("demo")}>
                Try a demo
              </button>
            </article>
            <section className="sample">
              <small>Sample paper &nbsp; / &nbsp; 01</small>
              <h2>Mathematics</h2>
              <hr />
              <p>01 &nbsp; Find the area of the shaded triangle.</p>
              <svg
                viewBox="0 0 260 130"
                width="100%"
                aria-label="Right triangle with base 12 and height 8"
              >
                <path
                  d="M38 12V105H224Z"
                  fill="#c7f2ea"
                  stroke="#126d65"
                  strokeWidth="2"
                />
                <path d="M38 94H49V105" fill="none" stroke="#126d65" />
                <text x="12" y="65">
                  8
                </text>
                <text x="116" y="126">
                  12
                </text>
              </svg>
              <hr />
              <b>Section A · 2 marks</b>
            </section>
          </div>
        )}
        {(login || signup) && (
          <section className="narrow">
            <h1 className="view-title">
              {signup ? "Create your account" : "Welcome back"}
            </h1>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                fail("");
                try {
                  const u = await api(
                    "/auth/" + stage,
                    Object.fromEntries(new FormData(e.currentTarget)),
                  );
                  set(u.verified ? "student" : "verify");
                } catch (e) {
                  fail(String(e));
                }
              }}
            >
              <label>
                Email
                <input type="email" name="email" required />
              </label>
              <label>
                Password · 15 characters minimum
                <input
                  type="password"
                  name="password"
                  minLength={15}
                  maxLength={128}
                  required
                />
              </label>
              <button>{signup ? "Create account" : "Sign in"}</button>
            </form>
            <button
              className="ghost"
              onClick={() => set(login ? "register" : "login")}
            >
              {login ? "Create account" : "Already registered?"}
            </button>
            {providers.map((x) => (
              <a className="ghost" key={x} href={"/api/auth/provider/" + x}>
                {x === "google"
                  ? "Continue with Google"
                  : "Continue with mobile OTP"}
              </a>
            ))}
            {login && <Recovery />}
          </section>
        )}
      </main>
    </div>
  );
}

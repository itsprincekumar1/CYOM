"use client";

import Account from "./Account";
import Recovery from "./Recovery";
import Practice from "./Practice";
import Documents from "./Documents";
import { useEffect, useState } from "react";

type Space = { id: string; name: string };
type Project = Space & {
  board: string;
  state_board: string;
  grade: number | null;
  subject: string;
  created_at: string;
};
type Student = { id: string; verified: boolean; email: string };

export default function Home() {
  const [user, setUser] = useState<Student | null>(null);
  const [register, setRegister] = useState(false);
  const [spaces, setSpaces] = useState<Space[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selected, select] = useState("");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const active = spaces.find((s) => s.id === selected) || spaces[0];

  function clear() {
    setUser(null);
    setProjects([]);
    setSpaces([]);
    select("");
  }

  async function api(path: string, method = "GET", body?: object) {
    const res = await fetch("/api" + path, {
      method,
      cache: "no-store",
      headers: { "Content-Type": "application/json", "X-CYOM": "1" },
      body: JSON.stringify(body),
    });
    if (res.status === 401) {
      clear();
      if (path === "/auth/me") return null;
    }
    const data = await res.json().catch(() => null);
    if (!res.ok || !data)
      throw new Error(data?.detail || "Service unavailable. Please try again.");
    return data;
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Please try again.");
    } finally {
      setBusy(false);
    }
  }

  async function openSpace(id: string) {
    const items = await api("/workspaces/" + id + "/projects");
    setProjects(items);
    select(id);
  }

  async function load(student: Student | null) {
    if (!student) return;
    const list = await api("/workspaces");
    await openSpace(list[0].id);
    setSpaces(list);
    setUser(student);
  }

  useEffect(() => {
    void run(async () => load(await api("/auth/me")));
  }, []);

  return (
    <main>
      <header>
        <strong>CYOM</strong>
        {user && (
          <button
            disabled={busy}
            onClick={() =>
              run(async () => {
                await api("/auth/logout", "POST");
                clear();
                setRegister(false);
              })
            }
          >
            Sign out
          </button>
        )}
      </header>
      {error && <div role="alert">{error}</div>}
      {user ? (
        <>
          <p>{user.email}</p>
          <Account />
          {!user.verified && <Recovery verify />}
          <h2>Your workspaces</h2>
          <div className="grid">
            <section>
              {spaces.map((s) => (
                <button
                  key={s.id}
                  disabled={busy}
                  aria-pressed={active?.id === s.id}
                  onClick={() => run(() => openSpace(s.id))}
                >
                  {s.name}
                </button>
              ))}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const form = e.currentTarget;
                  const name = new FormData(form).get("name");
                  void run(async () => {
                    const space = await api("/workspaces", "POST", { name });
                    setSpaces([...spaces, space]);
                    setProjects([]);
                    select(space.id);
                    form.reset();
                  });
                }}
              >
                <label>
                  New workspace
                  <input
                    name="name"
                    required
                    maxLength={80}
                    placeholder="e.g. Physics revision"
                  />
                </label>
                <button disabled={busy}>Create workspace</button>
              </form>
            </section>
            {active && (
              <section key={active.id}>
                <h2>{active.name}</h2>
                <small>Private · Only you have access</small>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const form = e.currentTarget;
                    const fields = new FormData(form);
                    void run(async () => {
                      const project = await api(
                        "/workspaces/" + active.id + "/projects",
                        "POST",
                        {
                          ...Object.fromEntries(fields),
                          grade: fields.get("grade") || null,
                        },
                      );
                      setProjects([project, ...projects]);
                      form.reset();
                    });
                  }}
                >
                  <label>
                    New project
                    <input
                      name="name"
                      required
                      maxLength={80}
                      pattern=".*\S.*"
                      placeholder="e.g. Mechanics mock exam"
                    />
                  </label>
                  <div className="tag-fields">
                    <label>
                      Board
                      <select name="board">
                        <option value="">Unspecified</option>
                        <option>CBSE</option>
                        <option>ICSE</option>
                        <option>State board</option>
                      </select>
                    </label>
                    <label>
                      Class
                      <select name="grade">
                        <option value="">Unspecified</option>
                        {[6, 7, 8, 9, 10, 11, 12].map((n) => (
                          <option key={n}>{n}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      State board name
                      <input name="state_board" maxLength={120} />
                    </label>
                    <label>
                      Subject
                      <input
                        name="subject"
                        maxLength={120}
                        placeholder="Any subject"
                      />
                    </label>
                  </div>
                  <button disabled={busy}>Create project</button>
                </form>
                <div aria-live="polite">
                  <h3>Projects ({projects.length})</h3>
                  {projects.length === 0 ? (
                    <small>Create your first project above.</small>
                  ) : (
                    <ul className="projects">
                      {projects.map((project) => (
                        <li key={project.id}>
                          <strong>{project.name}</strong>
                          <div>
                            {[
                              project.board,
                              project.state_board,
                              project.grade && "Class " + project.grade,
                              project.subject,
                            ]
                              .filter(Boolean)
                              .join(" · ")}
                          </div>
                          <small>
                            Created{" "}
                            {new Date(project.created_at).toLocaleDateString()}
                          </small>
                          <Practice
                            workspace={active.id}
                            project={project.id}
                          />
                          <Documents
                            workspace={active.id}
                            project={project.id}
                          />
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                <details>
                  <summary>Workspace settings</summary>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      const name = new FormData(e.currentTarget).get("name");
                      void run(async () => {
                        const updated = await api(
                          "/workspaces/" + active.id,
                          "PATCH",
                          { name },
                        );
                        setSpaces(
                          spaces.map((s) => (s.id === active.id ? updated : s)),
                        );
                      });
                    }}
                  >
                    <label>
                      Workspace name
                      <input
                        name="name"
                        defaultValue={active.name}
                        required
                        maxLength={80}
                      />
                    </label>
                    <button disabled={busy}>Rename workspace</button>
                  </form>
                  {spaces.length > 1 && (
                    <button
                      className="danger"
                      disabled={busy}
                      onClick={() => {
                        if (
                          confirm(
                            "Permanently delete “" +
                              active.name +
                              "” and all its projects and documents?",
                          )
                        )
                          void run(async () => {
                            await api("/workspaces/" + active.id, "DELETE");
                            const remaining = spaces.filter(
                              (s) => s.id !== active.id,
                            );
                            setSpaces(remaining);
                            select(remaining[0].id);
                            setProjects([]);
                            await openSpace(remaining[0].id);
                          });
                      }}
                    >
                      Delete workspace
                    </button>
                  )}
                </details>
              </section>
            )}
          </div>
        </>
      ) : (
        <div className="grid">
          <div>
            <p>STUDENT WORKSPACE</p>
            <h1>
              Create Your
              <br />
              Own Mock<span>.</span>
            </h1>
            Organize your exam preparation in private workspaces.
          </div>
          <section>
            <h2>{register ? "Create an account" : "Sign in"}</h2>
            <form
              key={String(register)}
              onSubmit={(e) => {
                e.preventDefault();
                const data = Object.fromEntries(new FormData(e.currentTarget));
                void run(async () =>
                  load(
                    await api(
                      register ? "/auth/register" : "/auth/login",
                      "POST",
                      data,
                    ),
                  ),
                );
              }}
            >
              <label>
                Email
                <input
                  name="email"
                  type="email"
                  autoComplete="username"
                  required
                />
              </label>
              <label>
                Password
                <input
                  name="password"
                  type="password"
                  minLength={15}
                  maxLength={128}
                  autoComplete={register ? "new-password" : "current-password"}
                  required
                />
              </label>
              <small>Use 15–128 characters.</small>
              <button disabled={busy}>
                {busy ? "Please wait…" : register ? "Register" : "Sign in"}
              </button>
            </form>
            <button
              className="link"
              disabled={busy}
              onClick={() => {
                setRegister(!register);
                setError("");
              }}
            >
              {register ? "Already registered? Sign in" : "Create an account"}
            </button>
            {!register && <Recovery />}
          </section>
        </div>
      )}
    </main>
  );
}

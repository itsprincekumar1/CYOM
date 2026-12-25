async function apiOnline() {
  const api = process.env.API_URL || "http://127.0.0.1:8000";
  try {
    const response = await fetch(api + "/health", {
      cache: "no-store",
      signal: AbortSignal.timeout(2000),
    });
    return response.ok && (await response.json()).status === "ok";
  } catch {
    return false;
  }
}

export default async function Home() {
  const online = await apiOnline();
  return (
    <main>
      <header><strong>CYOM</strong><span data-online={online}>
        API {online ? "online" : "unavailable"}
      </span></header>
      <p>DEVELOPMENT PREVIEW</p>
      <h1>Create Your<br />Own Mock<span>.</span></h1>
      <section>
        Turn past papers into timed practice exams. Upload, question review,
        and scoring are planned for the first release.
      </section>
      <a href="https://github.com/itsprincekumar1/CYOM#development-roadmap">
        View the roadmap →
      </a>
    </main>
  );
}

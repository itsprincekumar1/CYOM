export async function api(path: string, body?: object) {
  const file = body instanceof File;
  const r = await fetch("/api" + path, {
    cache: "no-store",
    keepalive: path.startsWith("/student/sittings/"),
    method: body ? "POST" : "GET",
    headers: {
      "X-CYOM": "1",
      ...(file
        ? { "X-Filename": encodeURIComponent(body.name) }
        : { "Content-Type": "application/json" }),
    },
    body: file ? body : JSON.stringify(body),
  });
  if (r.status === 401 && path.startsWith("/student/")) {
    location.reload();
    throw Error("Session expired.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data)
    throw Error(data?.detail || "Connection interrupted. Please retry.");
  return data;
}

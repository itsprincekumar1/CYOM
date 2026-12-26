export async function api(path: string, body?: object) {
  const file = body instanceof File;
  const r = await fetch("/api" + path, {
    cache: "no-store",
    method: body ? "POST" : "GET",
    headers: {
      "X-CYOM": "1",
      ...(file
        ? { "X-Filename": encodeURIComponent(body.name) }
        : { "Content-Type": "application/json" }),
    },
    body: file ? body : JSON.stringify(body),
  });
  const data = await r.json().catch(() => null);
  if (!r.ok || !data)
    throw Error(data?.detail || "Connection interrupted. Please retry.");
  return data;
}

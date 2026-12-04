const 基 = "/api";

export async function 取(path) {
  const r = await fetch(基 + path);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export function 样张址(口名 = "") {
  return 基 + "/互斥账样张" + (口名 ? `?口名=${encodeURIComponent(口名)}` : "");
}

export async function 发(path, body = {}) {
  const r = await fetch(基 + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const t = await r.text();
  let data;
  try {
    data = t ? JSON.parse(t) : {};
  } catch {
    data = { raw: t };
  }
  if (!r.ok) {
    const e = new Error(data.detail || data.文案 || t || r.statusText);
    e.data = data;
    e.status = r.status;
    throw e;
  }
  return data;
}

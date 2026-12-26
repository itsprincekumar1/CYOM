import { useEffect, useState } from "react";
import Image from "next/image";
import { api } from "./client";
export default function Portrait() {
  const [src, set] = useState(""),
    [err, fail] = useState("");
  useEffect(() => {
    api("/student/portrait")
      .then((r) => set(r.photo))
      .catch((e) => fail(e.message));
  }, []);
  async function update(file?: File) {
    try {
      fail("");
      if (file) await api("/student/portrait", file);
      else await api("/student/portrait/remove", {});
      set((await api("/student/portrait")).photo);
    } catch (e) {
      fail(String(e));
    }
  }
  return (
    <div>
      {src && (
        <>
          <Image
            unoptimized
            src={src}
            alt="Profile photo"
            width={100}
            height={100}
            style={{ borderRadius: "50%" }}
          />
          <button className="ghost" onClick={() => update()}>
            Remove photo
          </button>
        </>
      )}
      <label>
        Private profile photo (optional) · JPEG or PNG up to 3 MiB
        <input
          type="file"
          accept="image/jpeg,image/png"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void update(f);
            e.target.value = "";
          }}
        />
      </label>
      {err && <p role="alert">{err}</p>}
    </div>
  );
}

import Figure from "./Figure";
import { useState } from "react";
import { api } from "./client";
type Item = {
  text: string;
  figure?: string;
  options: { label: string; text: string }[];
  subparts: { label: string; text: string }[];
};
export default function Review({
  cid,
  refresh,
}: {
  cid: string;
  refresh: () => Promise<void>;
}) {
  const [pool, set] = useState<{ revision: string; items: Item[] }>(),
    [error, fail] = useState("");
  const url = "/student/collections/" + cid + "/questions";
  async function load() {
    try {
      set(await api(url));
      fail("");
    } catch (e) {
      fail(String(e));
    }
  }
  async function change(index: number, text: string | null) {
    try {
      await api(url, { revision: pool?.revision, index, text });
      await load();
      await refresh();
    } catch (e) {
      fail(String(e));
    }
  }
  return (
    <details
      onToggle={(e) => {
        if (e.currentTarget.open) void load();
        else set(undefined);
      }}
    >
      <summary>Advanced · Review saved questions</summary>
      <p>
        Changes affect future mocks only. Previously saved papers keep their
        questions.
      </p>
      {error && <p role="alert">{error}</p>}
      {pool?.items.map((q, i) => (
        <article key={i}>
          <p>
            {i + 1}. {q.text}
          </p>
          {q.figure && <Figure src={q.figure} />}
          {[...q.options, ...q.subparts].map((x, j) => (
            <p key={j}>
              {x.label}. {x.text}
            </p>
          ))}
          <button
            onClick={() => {
              const text = prompt("Correct the question", q.text);
              if (text) void change(i, text);
            }}
          >
            Edit question
          </button>
          <button
            className="ghost"
            onClick={() => {
              if (confirm("Remove this question from future papers?"))
                void change(i, null);
            }}
          >
            Mark wrong and delete
          </button>
        </article>
      ))}
    </details>
  );
}

import { useState } from "react";
export default function ExamTools({ calculator }: { calculator: boolean }) {
  const [result, set] = useState("");
  return (
    <details>
      <summary>Rough work{calculator ? " and calculator" : ""}</summary>
      <label>
        Temporary notes · cleared on reload or submission
        <textarea
          style={{ display: "block", width: "100%", font: "inherit" }}
          rows={4}
          maxLength={3000}
        />
      </label>
      {calculator && (
        <form
          className="row"
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget),
              a = Number(f.get("a")),
              b = Number(f.get("b"));
            const n = (
              { "+": a + b, "−": a - b, "×": a * b, "÷": a / b } as Record<
                string,
                number
              >
            )[String(f.get("op"))];
            set(
              Number.isFinite(n)
                ? String(Number(n.toPrecision(12)))
                : "Undefined",
            );
          }}
        >
          <label>
            First number
            <input type="number" name="a" step="any" required />
          </label>
          <label>
            Operation
            <select name="op">
              {["+", "−", "×", "÷"].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          <label>
            Second number
            <input type="number" name="b" step="any" required />
          </label>
          <button>Calculate</button>
          <output>{result}</output>
        </form>
      )}
    </details>
  );
}

import { useState } from "react";
import Image from "next/image";
export default function Figure({
  src,
  question,
}: {
  src: string;
  question?: string;
}) {
  const [zoom, toggle] = useState(false);
  return (
    <div style={{ overflow: "auto", maxWidth: "100%" }}>
      <button
        className="ghost"
        aria-pressed={zoom}
        onClick={() => toggle(!zoom)}
      >
        {question
          ? zoom
            ? "Fit question"
            : "Zoom question"
          : zoom
            ? "Fit diagram"
            : "Zoom diagram"}
      </button>
      <Image
        unoptimized
        src={src}
        alt={question || "Reference diagram for this question"}
        width={1200}
        height={800}
        style={{
          display: "block",
          height: "auto",
          width: zoom ? "180%" : "100%",
          maxWidth: "none",
          background: "white",
        }}
      />
    </div>
  );
}

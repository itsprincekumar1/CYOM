import type { ReactNode } from "react";
import "./styles.css";

export const metadata = { title: "CYOM | Create Your Own Mock" };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

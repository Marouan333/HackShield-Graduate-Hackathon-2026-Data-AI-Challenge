import Link from "next/link";

/** Header shared by the review screen and the measures page. */
export function SiteHeader({ active }: { active: "revue" | "mesures" }) {
  return (
    <header className="top">
      <h1>VeriClaim</h1>
      <nav className="pages" aria-label="Pages">
        <Link href="/" className={active === "revue" ? "page active" : "page"} aria-current={active === "revue" ? "page" : undefined}>
          Revue des dossiers
        </Link>
        <Link
          href="/mesures"
          className={active === "mesures" ? "page active" : "page"}
          aria-current={active === "mesures" ? "page" : undefined}
        >
          Mesures
        </Link>
      </nav>
    </header>
  );
}

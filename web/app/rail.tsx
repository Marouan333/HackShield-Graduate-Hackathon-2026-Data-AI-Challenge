import Link from "next/link";

const ICONS = {
  revue: (
    <svg viewBox="0 0 20 20" aria-hidden="true">
      <path d="M4 3.5h12a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-11a1 1 0 0 1 1-1Zm4 0v13" />
      <path d="M10.5 7.5h4M10.5 10.5h4M10.5 13.5h2.5" />
    </svg>
  ),
  mesures: (
    <svg viewBox="0 0 20 20" aria-hidden="true">
      <path d="M3.5 16.5h13M5.5 13.5v-4M9 13.5v-8M12.5 13.5v-6M16 13.5v-2.5" />
    </svg>
  ),
};

/** Left navigation shared by the review screen and the measures page. */
export function Rail({ active }: { active: "revue" | "mesures" }) {
  const items = [
    { key: "revue" as const, href: "/", text: "Revue" },
    { key: "mesures" as const, href: "/mesures", text: "Mesures" },
  ];
  return (
    <nav className="rail" aria-label="Pages">
      <Link href="/" className="mark" aria-label="VeriClaim, revue des dossiers">
        VC
      </Link>
      {items.map((item) => (
        <Link
          key={item.key}
          href={item.href}
          className={item.key === active ? "rail-link active" : "rail-link"}
          aria-current={item.key === active ? "page" : undefined}
        >
          {ICONS[item.key]}
          <span>{item.text}</span>
        </Link>
      ))}
    </nav>
  );
}

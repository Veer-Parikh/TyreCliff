"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Pit wall" },
  { href: "/story", label: "Story" },
  { href: "/explorer", label: "Race explorer" },
  { href: "/results", label: "Results" },
  { href: "/playground", label: "Strategy lab" },
  { href: "/predictions", label: "Predictions" },
];

function BrandMark() {
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden>
      <circle cx="12" cy="12" r="9.5" stroke="currentColor" strokeWidth="1.8" opacity="0.85" />
      <circle cx="12" cy="12" r="3.4" fill="var(--accent)" />
      <path
        d="M12 2.5 A9.5 9.5 0 0 1 21.5 12"
        stroke="var(--accent)"
        strokeWidth="2.6"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function Nav() {
  const pathname = usePathname();
  return (
    <nav className="nav">
      <div className="nav-inner">
        <Link href="/" className="brand">
          <BrandMark />
          TyreCliff
        </Link>
        <div className="nav-links">
          {LINKS.map(({ href, label }) => (
            <Link
              key={href}
              href={href}
              className={`nav-link ${pathname === href ? "active" : ""}`}
            >
              {label}
            </Link>
          ))}
        </div>
      </div>
    </nav>
  );
}
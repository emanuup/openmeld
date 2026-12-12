/** Brand mark — 2×2 tiles + assemble corner (Deska-clean geometric, Lucide weight). */
export function OpenMeldMark({ size = 21, className }: { size?: number; className?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="currentColor"
      aria-hidden="true"
      className={className}
    >
      <rect x="3.5" y="3.5" width="7" height="7" rx="1.6" />
      <rect x="13.5" y="3.5" width="7" height="7" rx="1.6" />
      <rect x="3.5" y="13.5" width="7" height="7" rx="1.6" />
      <path d="M13.5 20.5V13.5H20.5L13.5 20.5Z" />
    </svg>
  );
}

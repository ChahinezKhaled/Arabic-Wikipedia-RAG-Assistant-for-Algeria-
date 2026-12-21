export default function BrandMark({ className = "h-11 w-11", decorative = false }) {
  return (
    <span
      className={`relative inline-flex shrink-0 items-center justify-center overflow-hidden rounded-[30%] bg-pine-800 shadow-[0_8px_20px_-10px_rgba(10,46,36,0.9)] ${className}`}
      aria-hidden={decorative ? "true" : undefined}
    >
      <svg viewBox="0 0 64 64" className="h-full w-full" role={decorative ? undefined : "img"} aria-label={decorative ? undefined : "شعار معرفة"}>
        <rect width="64" height="64" fill="#0d3b2e" />
        <circle cx="52" cy="10" r="20" fill="#12503d" opacity="0.7" />
        <circle cx="10" cy="56" r="18" fill="#0a2e24" opacity="0.6" />
        <g fill="none" stroke="#e6b75c" strokeWidth="2.1" strokeLinejoin="round">
          <rect x="17" y="17" width="30" height="30" rx="4" />
          <rect x="17" y="17" width="30" height="30" rx="4" transform="rotate(45 32 32)" />
        </g>
        <circle cx="32" cy="32" r="9.5" fill="#c94b32" />
        <path d="M37.4 32a5.5 5.5 0 1 1-2.1-4.3 4.5 4.5 0 1 0 2.1 4.3z" fill="#faf6ec" />
        <circle cx="36.4" cy="28.1" r="1.25" fill="#e6b75c" />
      </svg>
    </span>
  );
}

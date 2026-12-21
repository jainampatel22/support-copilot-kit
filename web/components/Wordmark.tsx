import Link from "next/link";

export default function Wordmark({ href = "/", className = "" }: { href?: string; className?: string }) {
  return (
    <Link href={href} className={`group inline-flex items-center gap-2 ${className}`}>
      <span
        aria-hidden
        className="relative h-5 w-5 rounded-full bg-[conic-gradient(from_200deg,#F5B544,#6EB6F2,#F5B544)] shadow-[inset_0_0_0_3px_rgba(255,255,255,0.65)]"
      />
      <span className="text-[17px] font-medium tracking-[-0.03em] text-ink">support-copilot-kit</span>
    </Link>
  );
}

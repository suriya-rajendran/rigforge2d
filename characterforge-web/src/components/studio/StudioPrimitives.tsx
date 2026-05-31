import { cn } from "@/lib/utils";

export function PanelHeader({
  icon,
  title,
}: {
  icon: React.ReactNode;
  title: string;
}) {
  return (
    <div className="flex h-14 shrink-0 items-center gap-3 border-b border-[#E5E7EB] px-4">
      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#111827] text-white">
        {icon}
      </div>
      <span className="text-xs font-black uppercase tracking-[0.18em] text-[#111827]">
        {title}
      </span>
    </div>
  );
}

export function SidebarSection({
  title,
  children,
  className,
}: {
  title?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("rounded-xl border border-[#E5E7EB] bg-white p-3 shadow-sm", className)}>
      {title && (
        <h3 className="mb-3 text-[11px] font-black uppercase tracking-[0.16em] text-[#6B7280]">
          {title}
        </h3>
      )}
      {children}
    </section>
  );
}

export function ToolbarButton({
  title,
  icon,
  label,
  active,
  onClick,
  disabled,
}: {
  title: string;
  icon: React.ReactNode;
  label?: string;
  active?: boolean;
  onClick?: () => void;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      title={title}
      aria-label={title}
      onClick={onClick}
      disabled={disabled}
      className={cn(
        "flex h-8 items-center justify-center gap-1.5 rounded-lg border px-2 text-[#4B5563] transition-colors",
        active
          ? "border-[#2563EB] bg-[#EFF6FF] text-[#2563EB]"
          : "border-transparent hover:border-[#E5E7EB] hover:bg-[#F8FAFC] hover:text-[#111827]",
        disabled && "cursor-not-allowed opacity-45",
      )}
    >
      {icon}
      {label && <span className="text-xs font-bold">{label}</span>}
    </button>
  );
}

export function AnimationButton({
  label,
  frameCount,
  selected,
  disabled,
  onClick,
}: {
  label: string;
  frameCount?: number;
  selected: boolean;
  disabled?: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={cn(
        "flex h-9 w-full items-center justify-between rounded-lg border px-3 text-left text-sm transition-colors",
        selected
          ? "border-[#2563EB] bg-[#EFF6FF] font-bold text-[#1D4ED8]"
          : "border-[#E5E7EB] bg-white font-semibold text-[#374151] hover:border-[#CBD5E1] hover:bg-[#F8FAFC]",
        disabled && "cursor-not-allowed opacity-60",
      )}
    >
      <span>{label}</span>
      {typeof frameCount === "number" && (
        <span className="font-mono text-xs text-[#6B7280]">{frameCount}f</span>
      )}
    </button>
  );
}

export function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-[#E5E7EB] bg-[#F8FAFC] p-3 shadow-sm">
      <div className="text-[11px] font-bold uppercase tracking-wide text-[#6B7280]">{label}</div>
      <div className="mt-1 text-xl font-black leading-none text-[#111827]">{value}</div>
    </div>
  );
}

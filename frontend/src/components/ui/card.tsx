import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export const Card = ({ className, ...p }: HTMLAttributes<HTMLDivElement>) => (
  <div className={cn("rounded-lg border border-line bg-panel", className)} {...p} />
);

export const CardHeader = ({ title, note, action }: { title: string; note?: string; action?: React.ReactNode }) => (
  <div className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
    <div>
      <h2 className="text-sm font-semibold">{title}</h2>
      {note && <p className="mt-0.5 text-xs text-muted">{note}</p>}
    </div>
    {action}
  </div>
);

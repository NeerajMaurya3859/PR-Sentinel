import type { DayCount, FindingDay } from "@/api/types";

export interface Segment { label: string; value: number; color: string }

/** One horizontal bar split into labelled parts, with a legend underneath. */
export function SplitBar({ segments, empty }: { segments: Segment[]; empty: string }) {
  const total = segments.reduce((n, s) => n + s.value, 0);
  if (!total) return <p className="text-sm text-muted">{empty}</p>;
  return (
    <div>
      <div role="img" aria-label={segments.map((s) => `${s.label}: ${s.value}`).join(", ")}
        className="flex h-2.5 overflow-hidden rounded-full bg-subtle">
        {segments.filter((s) => s.value).map((s) => (
          <div key={s.label} style={{ width: `${(s.value / total) * 100}%`, background: s.color }} />
        ))}
      </div>
      <ul className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1.5 text-sm">
        {segments.map((s) => (
          <li key={s.label} className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2">
              <span className="size-2 rounded-sm" style={{ background: s.color }} />{s.label}
            </span>
            <span className="tabular-nums text-muted">{s.value}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Labelled horizontal bars that share one scale. */
export function BarList({ rows, empty }: { rows: Segment[]; empty: string }) {
  const max = Math.max(0, ...rows.map((r) => r.value));
  if (!max) return <p className="text-sm text-muted">{empty}</p>;
  return (
    <ul className="space-y-2.5">
      {rows.map((r) => (
        <li key={r.label} className="grid grid-cols-[5.5rem_1fr_2rem] items-center gap-3 text-sm">
          <span className="text-muted">{r.label}</span>
          <div className="h-2 rounded-full bg-subtle">
            <div className="h-2 rounded-full" style={{ width: `${(r.value / max) * 100}%`, background: r.color }} />
          </div>
          <span className="text-right tabular-nums">{r.value}</span>
        </li>
      ))}
    </ul>
  );
}

/** Analyses per day. The failed part of each day is drawn in red. */
export function DayBars({ days }: { days: DayCount[] }) {
  const max = Math.max(1, ...days.map((d) => d.total));
  const total = days.reduce((n, d) => n + d.total, 0);
  const W = 600, H = 120, gap = 3;
  const bar = (W - gap * (days.length - 1)) / days.length;
  if (!total) return <p className="text-sm text-muted">No analyses in the last 30 days.</p>;
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} className="h-32 w-full" role="img"
        aria-label={`${total} analyses in the last 30 days, ${days.reduce((n, d) => n + d.failed, 0)} failed`}>
        {days.map((d, i) => {
          const h = (d.total / max) * (H - 4), f = (d.failed / max) * (H - 4), x = i * (bar + gap);
          return (
            <g key={d.date}>
              <title>{`${d.date}: ${d.total} analyses, ${d.failed} failed`}</title>
              <rect x={x} y={0} width={bar} height={H} fill="transparent" />
              <rect x={x} y={H - Math.max(h, d.total ? 2 : 0)} width={bar} height={Math.max(h, d.total ? 2 : 0)}
                rx={1.5} fill="var(--accent)" opacity={0.85} />
              {d.failed > 0 && <rect x={x} y={H - f} width={bar} height={f} rx={1.5} fill="var(--sev-high)" />}
            </g>
          );
        })}
      </svg>
      <div className="mt-1 flex justify-between text-xs text-muted">
        <span>{days[0].date}</span><span>{days[days.length - 1].date}</span>
      </div>
    </div>
  );
}

const LEVELS = [
  { key: "critical", label: "Critical", color: "var(--sev-critical)" },
  { key: "high", label: "High", color: "var(--sev-high)" },
  { key: "medium", label: "Medium", color: "var(--sev-medium)" },
  { key: "low", label: "Low", color: "var(--sev-low)" },
] as const;

/** Findings per day, stacked by severity. Each bar is the findings in each pull request's last finished analysis that day. */
export function FindingBars({ days }: { days: FindingDay[] }) {
  const sum = (d: FindingDay) => d.critical + d.high + d.medium + d.low;
  const max = Math.max(1, ...days.map(sum));
  const total = days.reduce((n, d) => n + sum(d), 0);
  const W = 600, H = 120, gap = 3;
  const bar = (W - gap * (days.length - 1)) / days.length;
  if (!total) return <p className="text-sm text-muted">No findings in the last 30 days.</p>;
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} className="h-32 w-full" role="img" aria-label={`${total} findings in the last 30 days`}>
        {days.map((d, i) => {
          const x = i * (bar + gap);
          let y = H;
          return (
            <g key={d.date}>
              <title>{`${d.date}: ${LEVELS.map((l) => `${d[l.key]} ${l.label.toLowerCase()}`).join(", ")}`}</title>
              <rect x={x} y={0} width={bar} height={H} fill="transparent" />
              {LEVELS.map((l) => {
                const h = (d[l.key] / max) * (H - 4);
                if (!h) return null;
                y -= h;
                return <rect key={l.key} x={x} y={y} width={bar} height={h} fill={l.color} />;
              })}
            </g>
          );
        })}
      </svg>
      <div className="mt-1 flex justify-between text-xs text-muted">
        <span>{days[0].date}</span><span>{days[days.length - 1].date}</span>
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        {LEVELS.map((l) => (
          <li key={l.key} className="flex items-center gap-1.5">
            <span className="inline-block size-2 rounded-sm" style={{ background: l.color }} />
            {l.label} {days.reduce((n, d) => n + d[l.key], 0)}
          </li>
        ))}
      </ul>
    </div>
  );
}

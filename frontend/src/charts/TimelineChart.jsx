import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { colorFor } from "../constants/emotions";
import { formatDate, pct } from "../utils";

function TimelineTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="chart-tip">
      <strong style={{ color: colorFor(p.emotion) }}>{p.emotion}</strong>
      <span>{formatDate(p.timestamp)}</span>
      <span>confidence {pct(p.confidence)}</span>
      {p.is_demo && <em>demo result</em>}
    </div>
  );
}

/** Each dot is one analysed entry: x = date, y = model confidence, colour = emotion. */
export default function TimelineChart({ timeline = [], height = 260 }) {
  const data = timeline.map((t) => ({ ...t, time: new Date(t.timestamp).getTime() }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ScatterChart margin={{ top: 10, right: 12, bottom: 0, left: -14 }}>
        <CartesianGrid stroke="var(--line)" />
        <XAxis dataKey="time" type="number" scale="time" domain={["auto", "auto"]} tickLine={false} axisLine={false}
          tickFormatter={(t) => formatDate(new Date(t).toISOString(), { day: "numeric", month: "short" })}
          tick={{ fontSize: 12, fill: "var(--ink-soft)" }} />
        <YAxis dataKey="confidence" domain={[0, 1]} tickFormatter={(v) => pct(v)} tickLine={false} axisLine={false}
          tick={{ fontSize: 12, fill: "var(--ink-soft)" }} />
        <ZAxis range={[90, 90]} />
        <Tooltip content={<TimelineTooltip />} />
        <Scatter data={data} shape={(props) => (
          <circle cx={props.cx} cy={props.cy} r={7} fill={colorFor(props.payload.emotion)}
            stroke="var(--surface)" strokeWidth={2} opacity={props.payload.is_demo ? 0.75 : 1} />
        )} />
      </ScatterChart>
    </ResponsiveContainer>
  );
}

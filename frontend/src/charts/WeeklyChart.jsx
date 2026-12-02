import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { colorFor, PLUTCHIK } from "../constants/emotions";
import { formatDate } from "../utils";

/** Stacked weekly counts per emotion. */
export default function WeeklyChart({ weekly = [], height = 260 }) {
  const data = weekly.map((w) => ({ week: formatDate(w.week_start, { day: "numeric", month: "short" }), ...w.counts }));
  const used = PLUTCHIK.filter((e) => data.some((d) => d[e] > 0));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -20 }}>
        <CartesianGrid vertical={false} stroke="var(--line)" />
        <XAxis dataKey="week" tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "var(--ink-soft)" }} />
        <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "var(--ink-soft)" }} />
        <Tooltip />
        <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
        {used.map((e) => (
          <Bar key={e} dataKey={e} stackId="w" fill={colorFor(e)} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

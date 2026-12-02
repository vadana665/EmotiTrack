import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { colorFor, PLUTCHIK } from "../constants/emotions";

export default function DistributionChart({ frequency = {}, height = 240 }) {
  const data = PLUTCHIK.map((emotion) => ({ emotion, count: frequency[emotion] || 0 }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -20 }}>
        <CartesianGrid vertical={false} stroke="var(--line)" />
        <XAxis dataKey="emotion" tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "var(--ink-soft)" }} interval={0} />
        <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "var(--ink-soft)" }} />
        <Tooltip cursor={{ fill: "rgba(62,110,106,0.08)" }} formatter={(v) => [v, "entries"]} />
        <Bar dataKey="count" radius={[6, 6, 2, 2]}>
          {data.map((d) => (
            <Cell key={d.emotion} fill={colorFor(d.emotion)} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

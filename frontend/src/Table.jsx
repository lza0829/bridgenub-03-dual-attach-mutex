import React from "react";

export default function Table({ rows, cols, 色 }) {
  if (!rows || !rows.length) return <p className="空">暂无行</p>;
  const keys = cols || Object.keys(rows[0]);
  const 取色 = (r, k) => (typeof 色 === "function" ? 色(r, k) : 色?.[k]) || "";
  return (
    <div className="表壳">
      <table>
        <thead>
          <tr>
            {keys.map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {keys.map((k) => (
                <td key={k} className={取色(r, k)}>{String(r[k] ?? "")}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

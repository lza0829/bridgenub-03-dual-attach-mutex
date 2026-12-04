import React, { useEffect, useState } from "react";
import { 取, 发 } from "../api.js";
import Table from "../Table.jsx";

export default function 挂缆单() {
  const [rows, setRows] = useState([]);
  const [正, set正] = useState([]);
  const [错, set错] = useState("");
  const [败, set败] = useState("");
  const 刷新 = async () => {
    set错("");
    try {
      setRows(await 取("/挂缆单"));
      set正(await 取("/互斥账"));
    } catch (e) { set错(String(e.message || e)); }
  };
  useEffect(() => { 刷新(); }, []);
  const 最新 = rows.find((r) => r.态 === "挂" || r.态 === "忙");
  const 胜证 = (缆号) => 正.find((x) => x.缆号 === 缆号 && x.结果 === "胜")?.证号 || "—";
  return (
    <div className="卡">
      <h2>挂缆单</h2>
      <p>口挂入桥须落互斥证（胜）；同口被占即互斥落败。占忙后再强拆应落拆缆账。半截残留可「拉起清残」回挂前水位。</p>
      <div className="钮行">
        <button className="主" onClick={async () => { set败(""); try { const r = await 发("/挂缆入桥", {}); set败(`挂绿：缆 ${r.缆号}，互斥证 ${r.证号}`); await 刷新(); } catch (e) { set败(e.data?.文案 || String(e.message || e)); await 刷新(); } }}>挂缆入桥</button>
        <button className="次主" disabled={!最新} onClick={async () => { try { await 发("/占忙点", { 缆号: 最新.缆号 }); await 刷新(); } catch (e) { set错(String(e.message || e)); } }}>占忙点</button>
        <button disabled={!最新} onClick={async () => { try { await 发("/强拆挂缆", { 缆号: 最新.缆号 }); await 刷新(); } catch (e) { set错(String(e.message || e)); } }}>强拆</button>
        <button onClick={async () => { try { const r = await 发("/拉起清残"); set败(`拉起：清缆 ${r.清缆数}，清证 ${r.清证数}`); await 刷新(); } catch (e) { set错(String(e.message || e)); } }}>拉起清残</button>
        <button onClick={刷新}>刷新</button>
      </div>
      {败 && <p className={败.startsWith("挂绿") || 败.startsWith("拉起") ? "过" : "错"}>{败}</p>}
      {错 && <p className="错">{错}</p>}
      <Table rows={rows.map((r) => ({ ...r, 互斥证: 胜证(r.缆号) }))} />
    </div>
  );
}

import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";

export default function 桥纽核() {
  const [核, set核] = useState(null);
  const [错, set错] = useState("");
  const 刷新 = async () => {
    set错("");
    try { set核(await 取("/桥纽核")); } catch (e) { set错(String(e.message || e)); }
  };
  useEffect(() => { 刷新(); }, []);
  return (
    <div className="卡">
      <h2>桥纽核</h2>
      <p>桥纽核出口名 / 挂缆数 / 互斥有无，与挂缆单、对端口、拆缆账、互斥账同源；仪表不做本地加减。</p>
      <div className="钮行"><button className="主" onClick={刷新}>再核</button></div>
      {错 && <p className="错">{错}</p>}
      {核 && (
        <>
          <p className={核.核对位 === "通过" ? "过" : "漂"}>核对位：{核.核对位}</p>
          <div className="格">
            <div className="项"><span>挂缆数</span><b>{核.挂缆数}</b></div>
            <div className="项"><span>互斥有无</span><b>{核.互斥有无}</b></div>
            <div className="项"><span>占用口数</span><b>{核.口名?.length ?? 0}</b></div>
          </div>
          {核.口名?.length > 0 && (
            <p className="注">占用口：{核.口名.map((x) => <span key={x} className="甲色">{x}</span>)}</p>
          )}
          {核.问题?.length > 0 && (
            <ul className="错">{核.问题.map((x, i) => <li key={i}>{x}</li>)}</ul>
          )}
          <div className="格" style={{ marginTop: 12 }}>
            {Object.entries(核.总览 || {}).map(([k, v]) => (
              <div className="项" key={k}><span>{k}</span><b>{v}</b></div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

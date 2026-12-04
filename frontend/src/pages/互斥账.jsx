import React, { useEffect, useState } from "react";
import { 取, 样张址 } from "../api.js";
import Table from "../Table.jsx";
import 口色, { 端映射, 结果色 } from "../口色.js";

export default function 互斥账() {
  const [口名, set口名] = useState("");
  const [rows, setRows] = useState([]);
  const [映射, set映射] = useState({});
  const [错, set错] = useState("");
  const 刷新 = async (口 = 口名) => {
    set错("");
    try {
      setRows(await 取("/互斥账" + (口 ? `?口名=${encodeURIComponent(口)}` : "")));
    } catch (e) {
      set错(String(e.message || e));
    }
  };
  useEffect(() => {
    取("/对端口").then((r) => set映射(端映射(r))).catch(() => {});
    刷新("");
  }, []);
  return (
    <div className="卡">
      <h2>互斥账</h2>
      <p>证据只走专账流水一路（证号前缀「挂斥」），不设口占用位。按口名过滤，样张可下载。</p>
      <div className="钮行">
        <input
          className="入"
          placeholder="按口名过滤（留空为全部）"
          value={口名}
          onChange={(e) => set口名(e.target.value)}
        />
        <button className="主" onClick={() => 刷新()}>按口名过滤</button>
        <a className="钮" href={样张址(口名)} download>下载样张</a>
        <button onClick={() => { set口名(""); 刷新(""); }}>清过滤</button>
      </div>
      {错 && <p className="错">{错}</p>}
      <Table
        rows={rows}
        cols={["证号", "口名", "缆号", "结果", "原因", "记时"]}
        色={(r, k) => (k === "结果" ? 结果色(r.结果) : k === "口名" ? 口色(r.口名, 映射) : "")}
      />
      <p className="注">口名分色：甲端 <span className="甲色">甲</span> / 乙端 <span className="乙色">乙</span>；结果 <span className="胜">胜</span> 为绿，<span className="败">废</span> 为红。</p>
    </div>
  );
}

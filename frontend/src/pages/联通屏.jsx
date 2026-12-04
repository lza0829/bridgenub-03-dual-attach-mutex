import React, { useEffect, useState } from "react";
import { 取, 发 } from "../api.js";

export default function 联通屏() {
  const [概, set概] = useState(null);
  const [核, set核] = useState(null);
  const [空桩, set空桩] = useState([]);
  const [口, set口] = useState(null);
  const [对撞, set对撞] = useState(null);
  const [错, set错] = useState("");

  const 刷新 = async () => {
    set错("");
    try {
      set概(await 取("/总览"));
      set核(await 取("/桥纽核"));
      set空桩(await 取("/空桩"));
    } catch (e) {
      set错(String(e.message || e));
    }
  };
  useEffect(() => { 刷新(); }, []);

  const 跑 = async (fn) => {
    set错("");
    try {
      await fn();
      await 刷新();
    } catch (e) {
      set错(e.data?.文案 || String(e.message || e));
    }
  };

  const 建桥 = async (域号) => 跑(async () => { await 发("/演示建桥", { 域号 }); });

  const 对撞一次 = async () => {
    // 现场对撞：同口两笔同时发出，一绿一红；走真接口，非本地加减。
    set对撞(null);
    set错("");
    try {
      const 端 = await 取("/对端口");
      if (!端.length) throw new Error("请先演示成对");
      const 甲端 = 端[0].甲端;
      const 桥 = (await 取("/桥盘台")).find((b) => b.所属域 === 端[0].甲域 && b.态 === "开");
      if (!桥) throw new Error("请先在甲域演示建桥");
      const 两笔 = await Promise.all(
        ["甲", "乙"].map(async (名) => {
          try {
            const r = await 发("/挂缆入桥", { 口名: 甲端, 桥号: 桥.桥号 });
            return { 名, 绿: true, 体: r };
          } catch (e) {
            return { 名, 绿: false, 体: e.data || { 文案: String(e.message || e) } };
          }
        })
      );
      const 绿数 = 两笔.filter((x) => x.绿).length;
      set对撞({
        口: 甲端,
        两笔,
        判定: 绿数 === 1 && 两笔.some((x) => !x.绿 && (x.体?.文案 || "").includes("互斥落败"))
          ? "通过：一绿一红，互斥证在"
          : "错：双绿或互斥落败文案缺失",
      });
      await 刷新();
    } catch (e) {
      set错(String(e.message || e));
    }
  };

  return (
    <div className="卡">
      <h2>联通屏</h2>
      <p>现场点完：清台 → 成对 → 建桥 → 对撞（一绿一红）→ 拉起清残。挂缆数与互斥有无跟桥纽核同源，仪表不做本地加减。</p>
      <div className="钮行">
        <button className="主" onClick={() => 跑(() => 发("/演示清台"))}>演示清台</button>
        <button className="次主" onClick={() => 跑(() => 发("/演示成对"))}>演示成对</button>
        <button onClick={() => 建桥("域甲")}>甲域建桥</button>
        <button onClick={() => 建桥("域乙")}>乙域建桥</button>
        <button className="主" onClick={对撞一次}>同口对撞</button>
        <button onClick={() => 跑(() => 发("/拉起清残"))}>拉起清残</button>
        <button onClick={() => 刷新()}>刷新</button>
      </div>
      {错 && <p className="错">{错}</p>}
      {对撞 && (
        <div className="撞">
          <p className={对撞.判定.startsWith("通过") ? "过" : "漂"}>对撞 {对撞.口}：{对撞.判定}</p>
          {对撞.两笔.map((x) => (
            <div className="撞行" key={x.名}>
              <span className={x.绿 ? "胜" : "败"}>{x.绿 ? "绿" : "红"}</span>
              <span>{x.名}：{x.绿 ? `证 ${x.体.证号}` : x.体.文案}</span>
            </div>
          ))}
        </div>
      )}
      {核 && (
        <div className="格">
          <div className="项"><span>挂缆数（核）</span><b>{核.挂缆数}</b></div>
          <div className="项"><span>互斥有无</span><b>{核.互斥有无}</b></div>
          <div className="项"><span>核对位</span><b className={核.核对位 === "通过" ? "过" : "漂"}>{核.核对位}</b></div>
        </div>
      )}
      {概 && (
        <div className="格">
          {Object.entries(概).map(([k, v]) => (
            <div className="项" key={k}><span>{k}</span><b>{v}</b></div>
          ))}
        </div>
      )}
      <h2 style={{ marginTop: 18 }}>空桩 ({空桩.length})</h2>
      <div className="表壳">
        <table>
          <thead><tr><th>名</th><th>说明</th><th>态</th></tr></thead>
          <tbody>
            {空桩.map((r) => (
              <tr key={r.名}><td>{r.名}</td><td>{r.说明}</td><td>{r.态}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

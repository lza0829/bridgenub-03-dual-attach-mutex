export function 端映射(对端口列表 = []) {
  const m = {};
  for (const 对 of 对端口列表) {
    if (对.甲端) m[对.甲端] = "甲";
    if (对.乙端) m[对.乙端] = "乙";
  }
  return m;
}

export default function 口色(口名, 映射 = {}) {
  const 端 = 映射[口名];
  return 端 === "甲" ? "甲色" : 端 === "乙" ? "乙色" : "";
}

export function 结果色(结果) {
  return 结果 === "胜" ? "胜" : 结果 === "废" ? "败" : "";
}

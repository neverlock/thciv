// Keyboard & mouse cheat-sheet.
import { icon } from "../ui/icon.js";

const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");
const MOD = isMac ? "⌘" : "Ctrl";

const ROWS = [
  ["เลื่อนแผนที่", [
    [["ลาก", "←↑→↓", "WASD"], "เลื่อนแผนที่"],
    [["ลูกกลิ้ง", "+", "–"], "ซูมเข้าและออก"],
    [["ดับเบิลคลิก"], "ซูมเข้าที่จุดนั้น"],
    [["สองนิ้ว"], "ถ่างเพื่อซูม ลากเพื่อเลื่อน (จอสัมผัส)"],
    [["แผนที่เล็ก"], "คลิกหรือลากเพื่อกระโดด"],
  ]],
  ["สำรวจ", [
    [["คลิกเมือง"], "เปิดหน้าเมือง"],
    [["คลิกแผ่นดิน"], "เปิดจังหวัดนั้น"],
    [["/", `${MOD} K`], "ค้นหาเมืองและจังหวัด"],
    [["L", "Shift L"], "เลนส์ถัดไป / ก่อนหน้า"],
    [["คำอธิบายสี"], "ชี้หรือลากแถบสีเพื่อดูเฉพาะช่วงนั้น"],
    [["R"], "แสดงหรือซ่อนทรัพยากร"],
  ]],
  ["แผง", [
    [["?"], "ความช่วยเหลือนี้"],
    [["Esc"], "ปิดความช่วยเหลือ การค้นหา สารานุกรม แล้วจึงปิดแผง"],
  ]],
];

export function initHelp() {
  const modal = document.getElementById("help");
  if (!modal) return { open() {}, close() {}, get isOpen() { return false; } };
  const card = modal.querySelector(".help-card");
  let restore = null;
  card.innerHTML = `
    <button class="icon-btn help-close" data-close aria-label="ปิดความช่วยเหลือ">${icon("close", "✕", { size: 13 })}</button>
    <h2 id="help-title">${icon("help", "?", { size: 22 })}<span>วิธีใช้</span></h2>
    <div class="help-cols">${ROWS.map(([title, rows]) => `
      <section><h3>${title}</h3>${rows.map(([keys, what]) => `
        <div class="help-row"><span class="keys">${keys.map((k) => `<kbd>${k}</kbd>`).join("")}</span><span>${what}</span></div>`).join("")}
      </section>`).join("")}</div>
    <p class="help-foot">ตัวเลขทุกตัวย้อนไปถึงข้อมูลเปิดได้: เปิด<b>สารานุกรม</b>เพื่อดูแหล่งที่มา
      ลิงก์ในแถบที่อยู่เปิดมุมมองนี้ซ้ำได้เสมอ
      โค้ด: <a href="thciv-source.zip" download>thciv-source.zip</a> (MIT ดัดแปลงจาก usaciv ของ Andrej Karpathy)</p>`;

  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restore && document.contains(restore)) restore.focus();
    restore = null;
  };
  modal.addEventListener("click", (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  });
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    e.preventDefault(); // the only focusable control is the close button
    card.querySelector("[data-close]").focus();
  });

  return {
    open() {
      if (!modal.hidden) return;
      restore = document.activeElement;
      modal.hidden = false;
      card.querySelector("[data-close]").focus();
    },
    close,
    toggle() { modal.hidden ? this.open() : close(); },
    get isOpen() { return !modal.hidden; },
  };
}

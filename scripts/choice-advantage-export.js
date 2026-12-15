/*
 * Hotel Ops: one-click choiceADVANTAGE export.
 *
 * Run while signed in to choiceADVANTAGE (as a bookmarklet, or pasted into the console).
 * It runs three reports as CSV in a hidden frame and saves them to your Downloads folder:
 *   hotel-ops-in-house.csv      In House List
 *   hotel-ops-future.csv        Future Reservations, arrivals from today for the next 30 days
 *   hotel-ops-stats-mtd.csv     Hotel Statistics, month to date through yesterday
 * hotel-ops-mcp picks them up from Downloads when [import] from = "~/Downloads" is set.
 * Nothing is sent anywhere except choiceADVANTAGE itself.
 */
(async () => {
  const BASE = "https://www.choiceadvantage.com/choicehotels/";
  const box = document.createElement("div");
  box.style.cssText = "position:fixed;z-index:2147483647;top:12px;right:12px;padding:12px 16px;" +
    "background:#1f2937;color:#fff;font:14px/1.4 system-ui,sans-serif;border-radius:8px;" +
    "box-shadow:0 4px 16px rgba(0,0,0,.3);max-width:320px";
  const say = (html) => { box.innerHTML = "<b>Hotel Ops export</b><br>" + html; };
  document.body.appendChild(box);
  window.__hotelOpsExport = { status: "running", results: [] };

  if (!location.hostname.endsWith("choiceadvantage.com")) {
    say("Open choiceADVANTAGE and sign in first, then click again.");
    window.__hotelOpsExport.status = "wrong_site";
    return;
  }

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const pad = (n) => String(n).padStart(2, "0");
  const us = (d) => `${pad(d.getMonth() + 1)}/${pad(d.getDate())}/${d.getFullYear()}`;
  const today = new Date();
  const in30 = new Date(today); in30.setDate(in30.getDate() + 30);
  const yesterday = new Date(today); yesterday.setDate(yesterday.getDate() - 1);
  const monthStart = new Date(yesterday.getFullYear(), yesterday.getMonth(), 1);

  const frame = document.createElement("iframe");
  frame.style.cssText = "position:fixed;width:1px;height:1px;left:-9999px;top:-9999px";
  document.body.appendChild(frame);

  const loadReports = () => new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error("the Reports page did not load")), 30000);
    frame.onload = () => { clearTimeout(t); resolve(frame.contentWindow); };
    frame.src = BASE + "ReportViewStart.init?hotelOps=" + Date.now();
  });
  const waitFor = async (fn, ms = 20000) => {
    const t0 = Date.now();
    while (Date.now() - t0 < ms) { const v = fn(); if (v) return v; await sleep(250); }
    return null;
  };

  async function runReport({ link, file, fill }) {
    const w = await loadReports();
    const d = w.document;
    const a = await waitFor(() => [...d.querySelectorAll("a")].find((x) => x.textContent.trim() === link));
    if (!a) {
      const signedOut = /login|sign.?in/i.test(w.location.href + d.title);
      throw new Error(signedOut ? "you are signed out of choiceADVANTAGE" : `report "${link}" not found`);
    }
    a.click();
    const csv = await waitFor(() => d.querySelector("input[name=CSVcheckbox]"));
    if (!csv) throw new Error(`the ${link} form did not open`);
    if (fill) fill(d);
    if (!csv.checked) csv.click();

    const body = await new Promise((resolve, reject) => {
      const t = setTimeout(() => reject(new Error(`${link} did not submit`)), 20000);
      const orig = w.HTMLFormElement.prototype.submit;
      const grab = (form) => {
        if (!/ReportProxyServlet/.test(form.action)) return false;
        clearTimeout(t);
        w.HTMLFormElement.prototype.submit = orig;
        resolve({ action: form.action, data: new URLSearchParams(new w.FormData(form)) });
        return true;
      };
      w.HTMLFormElement.prototype.submit = function () { if (!grab(this)) return orig.call(this); };
      d.addEventListener("submit", (e) => { if (grab(e.target)) e.preventDefault(); }, true);
      const submit = [...d.querySelectorAll("a,button,input[type=button],input[type=submit]")]
        .find((x) => (x.textContent || x.value || "").trim().toUpperCase() === "SUBMIT");
      if (!submit) { clearTimeout(t); reject(new Error(`no Submit button on ${link}`)); return; }
      submit.click();
    });

    const res = await fetch(body.action, { method: "POST", body: body.data, credentials: "include" });
    const text = await res.text();
    if (!res.ok || !text.trim().startsWith('"')) throw new Error(`${link} did not return a CSV`);
    const url = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
    const dl = document.createElement("a");
    dl.href = url; dl.download = file;
    document.body.appendChild(dl); dl.click(); dl.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    return Math.max(text.split(/\r?\n/).filter((l) => l.trim()).length - 1, 0);
  }

  const setVal = (d, name, value) => {
    const el = d.querySelector(`input[name="${name}"]`);
    if (el) { el.value = value; el.dispatchEvent(new Event("change", { bubbles: true })); }
  };
  const reports = [
    { label: "In-house guests", link: "In House List", file: "hotel-ops-in-house.csv" },
    { label: "Future reservations", link: "Future Reservations", file: "hotel-ops-future.csv",
      fill: (d) => { setVal(d, "arrivalDateFrom", us(today)); setVal(d, "arrivalDateTo", us(in30)); } },
    { label: "Hotel statistics (MTD)", link: "Hotel Statistics", file: "hotel-ops-stats-mtd.csv",
      fill: (d) => { setVal(d, "startDate", us(monthStart)); setVal(d, "endDate", us(yesterday)); } },
  ];

  const lines = [];
  for (const r of reports) {
    say(lines.concat(`⏳ ${r.label}…`).join("<br>"));
    try {
      const rows = await runReport(r);
      lines.push(`✅ ${r.label}: ${rows} row${rows === 1 ? "" : "s"}`);
      window.__hotelOpsExport.results.push({ file: r.file, rows, ok: true });
    } catch (e) {
      lines.push(`❌ ${r.label}: ${e.message}`);
      window.__hotelOpsExport.results.push({ file: r.file, ok: false, error: e.message });
    }
    await sleep(800);
  }
  frame.remove();
  const ok = window.__hotelOpsExport.results.every((r) => r.ok);
  window.__hotelOpsExport.status = ok ? "done" : "failed";
  say(lines.join("<br>") + (ok ? "<br><br>Saved to Downloads. Claude will pick them up." : ""));
  setTimeout(() => box.remove(), ok ? 15000 : 60000);
})();

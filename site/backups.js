"use strict";
(() => {
  const $ = id => document.getElementById(id);
  let backups = [], game = null, sample = false, results = [], generation = 0;
  function status(text, error=false) {
    $("status").textContent = text;
    $("status").classList.toggle("alert", error);
  }
  function draw() {
    const mode = $("filter").value;
    const visible = results.filter(r => ({
      all:true, match:r.match===true, other:r.match===false, same:r.group, errors:r.skip||r.error
    })[mode]);
    $("list").replaceChildren();
    $("empty").hidden = !!visible.length;
    for (const row of visible) {
      const item = document.createElement("li"), info = document.createElement("div");
      const title = document.createElement("strong"), badge = document.createElement("span");
      title.textContent = row.name;
      title.dir = "auto";
      info.append(title);
      if (row.header) {
        const h = row.header, meta = document.createElement("p");
        meta.textContent = [BackupCheck.systems.get(h.system), h.scope+" build",
          h.origin==="adjacent"?"beside game":"user folder", h.bytes.toLocaleString()+" bytes",
          row.group?"Identical set "+row.group:""].filter(Boolean).join(" · ");
        info.append(meta);
        badge.textContent = row.match===null?"Checksum OK":row.match?"Game matches":"Other game";
        if (row.match===false) badge.className="other";
      } else {
        badge.textContent = row.skip?"Skipped · "+row.skip:row.error;
        badge.className = row.skip?"other":"failed";
      }
      item.append(info,badge);
      $("list").append(item);
    }
  }
  function reset() {
    ++generation;
    results = [];
    $("results").hidden = true;
    $("filter").value = "all";
    $("list").replaceChildren();
    $("clear").hidden = !backups.length && !game && !sample;
    $("clear").textContent = "Clear all";
    $("game").hidden = sample;
    $("remove").hidden = !game || sample;
    $("game").textContent = game?"Change game":"Choose game";
    $("romName").textContent = game ? game.name : "Select the original game file, up to 64 MiB.";
    status("");
    return generation;
  }
  async function check() {
    const current = reset();
    if (game && (!game.size || game.size>64*1024*1024)) {
      status("Choose a nonempty game file up to 64 MiB.",true);
      return;
    }
    if (!backups.length) {
      if (game) status("Game selected. Choose backups to compare.");
      return;
    }
    const prefix = sample?"Sample files · ":"";
    const counter = (done,n)=>status(prefix+"Checking "+done+" of "+n+"…");
    counter(0,backups.length);
    $("clear").textContent = "Cancel";
    try {
      const rows = await BackupCheck.scan(backups,game,counter,()=>current!==generation);
      if (current!==generation || !rows) return;
      results = rows;
      const ok = rows.filter(r=>r.header).length;
      const failed = rows.filter(r=>r.error).length;
      const skipped = rows.filter(r=>r.skip).length;
      status(prefix+[ok+" passed",failed+" failed",skipped+" skipped"].join(" · "));
      const matching = rows.filter(r=>r.match).length;
      const sets = new Set(rows.map(r=>r.group).filter(Boolean)).size;
      $("summary").textContent = (game ? matching+" game match"+(matching===1?"":"es")+" · ":"")+
        sets+" identical set"+(sets===1?"":"s");
      for (const opt of $("filter").options) {
        opt.disabled = !game && ["match","other"].includes(opt.value);
      }
      draw();
      $("results").hidden = false;
    } catch (error) {
      if (current===generation) status(error.message,true);
    } finally {
      if (current===generation) $("clear").textContent = "Clear all";
    }
  }
  function clear() {
    backups = [];
    game = null;
    sample = false;
    $("rom").value = $("packets").value = "";
    reset();
  }
  function select(files) {
    if (!files.length) return;
    if (files.length>100) {
      if (sample) clear();
      backups = [];
      reset();
      status("Choose at most 100 backups at a time. No files checked.",true);
      return;
    }
    // The input's FileList is live. Clear sample state only after taking a copy.
    const selection = Array.from(files);
    if (sample) clear();
    backups = selection;
    check();
  }
  $("choose").onclick = ()=>$("packets").click();
  $("packets").onchange = e=>{select(e.target.files); e.target.value="";};
  $("game").onclick = ()=>$("rom").click();
  $("rom").onchange = e=>{
    if (!e.target.files.length) return;
    game = e.target.files[0];
    e.target.value="";
    check();
  };
  $("remove").onclick = ()=>{game=null;check();};
  $("filter").onchange = draw;
  $("clear").onclick = ()=>{clear(); status("Files cleared.");};
  for (const event of ["dragover","drop"]) {
    window.addEventListener(event,e=>e.preventDefault());
  }
  $("drop").ondragover = ()=>$("drop").classList.add("over");
  $("drop").ondragleave = ()=>$("drop").classList.remove("over");
  $("drop").ondrop = e=>{ $("drop").classList.remove("over"); select(e.dataTransfer.files); };
  window.addEventListener("pagehide",clear);

  // Exercise the same reader with synthetic bytes, never a commercial game or real save.
  $("demo").onclick = async()=>{
    clear();
    sample=true;
    const current=reset();
    status("Preparing sample files…");
    try {
      const example = new File(["Anything Plays example"],"Sample game.gb");
      const payload = new Uint8Array(8192).fill(23);
      const meta = {system:"gb",scope:"stable",origin:"user",bytes:payload.length,
        save_sha256:await BackupCheck.digest(payload),
        rom_sha256:await BackupCheck.digest(await example.arrayBuffer())};
      if (current!==generation) return;
      function packet(name,h,bytes) {
        const header = new TextEncoder().encode(JSON.stringify(h));
        const prefix = new Uint8Array([65,80,83,82,65,77,0,1,0,0,0,0]);
        new DataView(prefix.buffer).setUint32(8,header.length);
        return new File([prefix,header,bytes],name+".apsave");
      }
      game=example;
      backups=[packet("Morning",meta,payload),packet("Morning copy",meta,payload),
        packet("Another game",{...meta,rom_sha256:"a".repeat(64)},payload),
        packet("Damaged copy",meta,new Uint8Array(payload.length))];
      check();
    } catch {
      if (current===generation) { clear(); status("Open this page in a current browser over HTTPS.",true); }
    }
  };
})();

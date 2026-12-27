// Read-only APSRAM v1 verification. Keep in sync with save_recovery._decode_packet.
"use strict";
const BackupCheck = (() => {
  const MiB = 1024 * 1024;
  const systems = new Map(Object.entries({
    gb:"Game Boy", gbc:"Game Boy Color", gba:"Game Boy Advance", snes:"Super Nintendo",
    nes:"NES", genesis:"Sega Genesis", mastersystem:"Master System", gamegear:"Game Gear",
    sg1000:"SG-1000", atari2600:"Atari 2600", atari7800:"Atari 7800", pce:"PC Engine",
    ws:"WonderSwan", wsc:"WonderSwan Color"
  }));
  const signature = [65,80,83,82,65,77,0,1];
  const fields = ["system","origin","scope","bytes","save_sha256","rom_sha256"];
  const invalid = () => { throw Error("Invalid metadata"); };

  // The format permits a flat object with strings and one positive decimal integer.
  // Read each key separately so even escaped duplicate keys are rejected.
  function metadata(bytes) {
    let source;
    try { source = new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(bytes); }
    catch { invalid(); }
    const tokens = /[ \t\r\n]*("(?:[^"\\\x00-\x1f]|\\.)*"|[1-9][0-9]*|[{}:,])/y;
    let offset = 0;
    function next() {
      tokens.lastIndex = offset;
      const part = tokens.exec(source);
      if (!part) invalid();
      offset = tokens.lastIndex;
      return part[1];
    }
    function string(token) {
      if (!token.startsWith('"')) invalid();
      try { return JSON.parse(token); } catch { invalid(); }
    }
    const h = Object.create(null);
    if (next() !== "{") invalid();
    for (let i = 0; i < fields.length; ++i) {
      if (i && next() !== ",") invalid();
      const key = string(next());
      if (!fields.includes(key) || key in h || next() !== ":") invalid();
      const token = next();
      h[key] = key === "bytes" ? Number(token) : string(token);
    }
    if (next() !== "}" || /[^ \t\r\n]/.test(source.slice(offset)) ||
        !systems.has(h.system) || !["user","adjacent"].includes(h.origin) ||
        !["stable","private"].includes(h.scope) || (h.scope === "private" && h.origin !== "user") ||
        !Number.isSafeInteger(h.bytes) || h.bytes < 1 || h.bytes > 64*MiB ||
        ![h.rom_sha256,h.save_sha256].every(s => /^[a-f0-9]{64}$/.test(s))) invalid();
    return h;
  }
  async function digest(data) {
    const hash = await crypto.subtle.digest("SHA-256",data);
    return Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,"0")).join("");
  }
  async function verify(data) {
    if (data.length < 13 || signature.some((x,i)=>data[i] !== x)) throw Error("Unknown format");
    const length = new DataView(data.buffer,data.byteOffset,12).getUint32(8);
    if (!length || length > 2048 || length+12 >= data.length) throw Error("Invalid header");
    const header = metadata(data.subarray(12,12+length));
    const payload = data.subarray(12+length);
    if (header.bytes !== payload.length) throw Error("Wrong save length");
    if (header.save_sha256 !== await digest(payload)) throw Error("Checksum mismatch");
    return header;
  }
  async function read(file) {
    try {
      const bytes = new Uint8Array(await file.arrayBuffer());
      if (bytes.length === file.size) return bytes;
    } catch { /* Do not expose paths or device errors. */ }
    throw Error("Read failed");
  }
  async function scan(files,rom,progress=()=>{},canceled=()=>false) {
    if (!files.length || files.length>100) throw Error("Choose between 1 and 100 backups.");
    if (!globalThis.crypto?.subtle) throw Error("Use a current browser over HTTPS to check files.");
    if (rom && (!rom.size || rom.size>64*MiB)) throw Error("Choose a nonempty game file up to 64 MiB.");
    const game = rom ? await digest(await read(rom)) : null;
    const rows = [], groups = new Map();
    let budget = 128*MiB, group = 0;
    for (const file of files) {
      if (canceled()) return null;
      const row = {name:file.name};
      if (!/\.apsave$/i.test(file.name)) row.skip = "Choose .apsave";
      else if (file.size > 64*MiB+2060) row.skip = "File too large";
      else if (file.size > budget) row.skip = "Batch limit";
      else {
        budget -= file.size;
        try {
          const h = await verify(await read(file));
          row.header = h;
          row.match = game ? h.rom_sha256 === game : null;
          const key = [h.system,h.scope,h.rom_sha256,h.save_sha256].join("/");
          if (!groups.has(key)) groups.set(key,[]);
          groups.get(key).push(row);
        } catch (e) { row.error = e.message; }
      }
      if (canceled()) return null;
      rows.push(row);
      progress(rows.length,files.length);
    }
    for (const entries of groups.values()) {
      if (entries.length<2) continue;
      ++group;
      for (const row of entries) row.group = group;
    }
    return rows;
  }
  return {systems,verify,digest,scan};
})();
if (typeof module !== "undefined") module.exports = BackupCheck;

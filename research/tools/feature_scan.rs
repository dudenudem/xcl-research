//! Temporary experiment: per-program feature scan of a shader pack.
//! Not part of XCL upstream. Build for the Windows target and run under Wine.
//!
//!   cargo build --release --locked -p xcl --bin feature_scan --target x86_64-pc-windows-gnu
//!   wine target/.../feature_scan.exe Z:\path\to\shaders.rpf Z:\tmp\features.tsv

use std::collections::BTreeMap;
use std::io::Write;

use xcl::gpu::{pack, rdna2, recomp, shader, xbox};

#[derive(Default, Clone)]
struct Flags {
    insts: u32,
    wqm: bool,
    saveexec: bool,
    cmpx: bool,
    readlane: bool,
    readfirst: bool,
    dswizzle: bool,
    dsperm: bool,
    permlane: bool,
    barrier: bool,
    bvh: bool,
    bvh64: bool,
    indirect: bool,
    interp: bool,
    lds: bool,
    atomic: bool,
    fmamix: bool,
    mullegacy: bool,
    cvt16: bool,
    mbcnt: bool,
    clamp: u32,
    omod: u32,
    cube: u32,
}

impl Flags {
    fn hard(&self, wave_hazard: bool) -> u32 {
        [
            self.wqm,
            self.cmpx,
            self.saveexec,
            self.readlane || self.readfirst,
            self.dswizzle || self.dsperm || self.permlane,
            self.bvh,
            self.indirect,
            self.clamp > 0,
            self.omod > 0,
            self.fmamix,
            wave_hazard,
        ]
        .iter()
        .filter(|&&b| b)
        .count() as u32
    }
}

struct Row {
    name: String,
    api: String,
    hw: String,
    wave64: bool,
    wave_hazard: bool,
    f: Flags,
}

fn main() {
    let mut args = std::env::args().skip(1);
    let path = args.next().expect("usage: feature_scan <shaders.rpf> [out.tsv]");
    let out_path = args.next();
    let data = std::fs::read(&path).expect("read pack");
    let recs = pack::scan(&data, 0);
    eprintln!("records: {}", recs.len());

    let mut rows: Vec<Row> = Vec::new();
    let mut parsed = 0usize;
    let mut failed = 0usize;

    for r in &recs {
        let Some(blob) = pack::inflate(&data, r) else {
            failed += 1;
            continue;
        };
        if shader::classify(&blob).0 != shader::Kind::XboxNative {
            continue;
        }
        let Some(sh) = xbox::parse(&blob) else {
            failed += 1;
            continue;
        };
        parsed += 1;
        for f in &sh.fssm {
            let mode = recomp::interface(&blob, &sh, f);
            for p in &f.programs {
                let Some(code) = f.data.get(p.offset..p.offset + p.len) else { continue };
                if code.is_empty() {
                    continue;
                }
                let wave64 = recomp::fssm_wave64(f, code);
                let mut fl = Flags::default();
                let mut off = 0usize;
                while off + 4 <= code.len() {
                    let Ok(d) = rdna2::decode(&code[off..], off as u64) else { break };
                    off += d.len;
                    fl.insts += 1;
                    let n = d.inst.name;
                    if n.starts_with("S_WQM") { fl.wqm = true; }
                    if n.contains("SAVEEXEC") { fl.saveexec = true; }
                    if n.starts_with("V_CMPX") { fl.cmpx = true; }
                    if n.starts_with("V_READLANE") { fl.readlane = true; }
                    if n.starts_with("V_READFIRSTLANE") { fl.readfirst = true; }
                    if n.starts_with("DS_SWIZZLE") { fl.dswizzle = true; }
                    if n.starts_with("DS_BPERMUTE") || n.starts_with("DS_PERMUTE") { fl.dsperm = true; }
                    if n.starts_with("V_PERMLANE") { fl.permlane = true; }
                    if n == "S_BARRIER" { fl.barrier = true; }
                    if n.contains("BVH") {
                        fl.bvh = true;
                        if n.contains("BVH64") { fl.bvh64 = true; }
                    }
                    if n == "S_GETPC_B64" || n == "S_SETPC_B64" || n == "S_SWAPPC_B64" { fl.indirect = true; }
                    if n.starts_with("V_INTERP") { fl.interp = true; }
                    if n.starts_with("DS_") { fl.lds = true; }
                    if n.contains("ATOMIC") { fl.atomic = true; }
                    if n.starts_with("V_FMA_MIX") { fl.fmamix = true; }
                    if n == "V_MUL_LEGACY_F32" { fl.mullegacy = true; }
                    if n.starts_with("V_CVT_F16") || n.starts_with("V_CVT_F32_F16") || n.starts_with("V_CVT_PKRTZ") { fl.cvt16 = true; }
                    if n.starts_with("V_MBCNT") { fl.mbcnt = true; }
                    if n.starts_with("IMAGE_") {
                        if let Some(dim) = rdna2::field_value(d.enc, &d.words, "DIM") {
                            if dim == 3 { fl.cube += 1; }
                        }
                    }
                    if rdna2::field_value(d.enc, &d.words, "CLAMP") == Some(1) { fl.clamp += 1; }
                    if rdna2::field_value(d.enc, &d.words, "OMOD").is_some_and(|v| v != 0) { fl.omod += 1; }
                }
                let (haz, _) = recomp::wave_lane_reads(code);
                let wave_hazard = wave64 && !haz.is_empty();
                rows.push(Row {
                    name: r.name.clone(),
                    api: sh.stage.clone(),
                    hw: f.stage_label(),
                    wave64,
                    wave_hazard,
                    f: fl,
                });
                let _ = mode;
            }
        }
    }

    eprintln!("parsed shaders: {parsed}, failed: {failed}, programs: {}", rows.len());

    let total = rows.len() as f64;
    let pct = |n: usize| if total > 0.0 { 100.0 * n as f64 / total } else { 0.0 };

    let mut by_stage: BTreeMap<String, usize> = BTreeMap::new();
    for r in &rows { *by_stage.entry(r.hw.clone()).or_default() += 1; }
    println!("programs: {}", rows.len());
    println!("by hardware stage: {by_stage:?}");
    println!();

    macro_rules! feat {
        ($label:expr, $pred:expr) => {{
            let n = rows.iter().filter(|r| $pred(*r)).count();
            println!("{:<34} {:>6}  {:5.1}%", $label, n, pct(n));
        }};
    }
    feat!("wave64", |r: &Row| r.wave64);
    feat!("wave64 + lane hazard", |r: &Row| r.wave_hazard);
    feat!("WQM (s_wqm*)", |r: &Row| r.f.wqm);
    feat!("s_*_saveexec*", |r: &Row| r.f.saveexec);
    feat!("v_cmpx*", |r: &Row| r.f.cmpx);
    feat!("WQM + v_cmpx", |r: &Row| r.f.wqm && r.f.cmpx);
    feat!("v_readlane", |r: &Row| r.f.readlane);
    feat!("v_readfirstlane", |r: &Row| r.f.readfirst);
    feat!("ds_swizzle", |r: &Row| r.f.dswizzle);
    feat!("ds_bpermute/permute", |r: &Row| r.f.dsperm);
    feat!("v_permlane*", |r: &Row| r.f.permlane);
    feat!("s_barrier", |r: &Row| r.f.barrier);
    feat!("image_bvh*", |r: &Row| r.f.bvh);
    feat!("image_bvh64*", |r: &Row| r.f.bvh64);
    feat!("s_getpc/setpc/swappc", |r: &Row| r.f.indirect);
    feat!("v_interp*", |r: &Row| r.f.interp);
    feat!("any ds_* (LDS)", |r: &Row| r.f.lds);
    feat!("atomics", |r: &Row| r.f.atomic);
    feat!("v_fma_mix*", |r: &Row| r.f.fmamix);
    feat!("v_mul_legacy_f32", |r: &Row| r.f.mullegacy);
    feat!("16-bit cvt/pack", |r: &Row| r.f.cvt16);
    feat!("v_mbcnt*", |r: &Row| r.f.mbcnt);
    feat!("CLAMP modifier", |r: &Row| r.f.clamp > 0);
    feat!("OMOD modifier", |r: &Row| r.f.omod > 0);
    feat!("cube (MIMG DIM=3)", |r: &Row| r.f.cube > 0);
    echo_intersections(&rows, total);
    echo_hard(&rows);
    echo_examples(&rows);

    if let Some(path) = out_path {
        let mut w = std::io::BufWriter::new(std::fs::File::create(&path).expect("create tsv"));
        writeln!(w, "name\tapi\thw\twave64\twave_hazard\tinsts\twqm\tsaveexec\tcmpx\treadlane\treadfirst\tdswizzle\tdsperm\tpermlane\tbarrier\tbvh\tindirect\tinterp\tlds\tatomic\tfmamix\tmullegacy\tcvt16\tmbcnt\tclamp\tomod\tcube").unwrap();
        for r in &rows {
            writeln!(w, "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                r.name, r.api, r.hw, r.wave64 as u8, r.wave_hazard as u8, r.f.insts,
                r.f.wqm as u8, r.f.saveexec as u8, r.f.cmpx as u8, r.f.readlane as u8,
                r.f.readfirst as u8, r.f.dswizzle as u8, r.f.dsperm as u8, r.f.permlane as u8,
                r.f.barrier as u8, r.f.bvh as u8, r.f.indirect as u8, r.f.interp as u8,
                r.f.lds as u8, r.f.atomic as u8, r.f.fmamix as u8, r.f.mullegacy as u8,
                r.f.cvt16 as u8, r.f.mbcnt as u8, r.f.clamp, r.f.omod, r.f.cube).unwrap();
        }
    }
}

fn echo_intersections(rows: &[Row], total: f64) {
    let pct = |n: usize| 100.0 * n as f64 / total;
    println!("\nintersections:");
    macro_rules! x {
        ($label:expr, $pred:expr) => {{
            let n = rows.iter().filter(|r| $pred(*r)).count();
            println!("{:<40} {:>6}  {:5.1}%", $label, n, pct(n));
        }};
    }
    x!("WQM + cmpx + interp", |r: &Row| r.f.wqm && r.f.cmpx && r.f.interp);
    x!("wave64 + (readlane|readfirst)", |r: &Row| r.wave64 && (r.f.readlane || r.f.readfirst));
    x!("wave64 + ds_swizzle", |r: &Row| r.wave64 && r.f.dswizzle);
    x!("wave64 + barrier", |r: &Row| r.wave64 && r.f.barrier);
    x!("bvh + wave64", |r: &Row| r.f.bvh && r.wave64);
    x!("bvh + indirect", |r: &Row| r.f.bvh && r.f.indirect);
    x!("fma_mix + clamp/omod", |r: &Row| r.f.fmamix && (r.f.clamp > 0 || r.f.omod > 0));
    x!("readfirst + indirect", |r: &Row| r.f.readfirst && r.f.indirect);
    x!("atomic + wave64", |r: &Row| r.f.atomic && r.wave64);
}

fn echo_hard(rows: &[Row]) {
    let mut hist = BTreeMap::new();
    for r in rows {
        *hist.entry(r.f.hard(r.wave_hazard)).or_insert(0usize) += 1;
    }
    println!("\nprograms by count of hard features (0..11): {hist:?}");
    let insts: u64 = rows.iter().map(|r: &Row| r.f.insts as u64).sum();
    let clamp: u64 = rows.iter().map(|r: &Row| r.f.clamp as u64).sum();
    let omod: u64 = rows.iter().map(|r: &Row| r.f.omod as u64).sum();
    let cube: u64 = rows.iter().map(|r: &Row| r.f.cube as u64).sum();
    println!("instructions: {insts}, CLAMP: {clamp}, OMOD: {omod}, cube MIMG: {cube}");
}

fn echo_examples(rows: &[Row]) {
    println!("\nexamples:");
    macro_rules! ex {
        ($label:expr, $pred:expr) => {{
            let v: Vec<&Row> = rows.iter().filter(|r| $pred(*r)).take(3).collect();
            if !v.is_empty() {
                let names: Vec<String> = v.iter().map(|r| format!("{} [{}]", r.name, r.hw)).collect();
                println!("{:<26} {}", $label, names.join(" | "));
            }
        }};
    }
    ex!("WQM+cmpx", |r: &Row| r.f.wqm && r.f.cmpx);
    ex!("wave64+hazard", |r: &Row| r.wave_hazard);
    ex!("bvh", |r: &Row| r.f.bvh);
    ex!("CLAMP", |r: &Row| r.f.clamp > 0);
    ex!("OMOD", |r: &Row| r.f.omod > 0);
    ex!("cube", |r: &Row| r.f.cube > 0);
    ex!("indirect", |r: &Row| r.f.indirect);
    ex!("fmamix", |r: &Row| r.f.fmamix);
}

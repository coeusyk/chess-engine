//! Read-only Slice 1 auditor for Empyrean successor research.
//! Reuses vexnet's exact FEN parsing, legality, best-move classification, and canonical/exact keys
//! without modifying 2026-12-17-first-own-network-data/vexnet.
//!
//! Subcommands:
//!   index-bf TRAIN.bf HOLDOUT.bf OUT_DIR
//!     Writes sorted train_canon.u64, train_exact.u64, holdout_canon.u64, holdout_exact.u64,
//!     and prints character histograms for train.bf and holdout.bf.
//!   audit-parquets INDEX_DIR YARDSTICK.fens THREADS OUT_DIR FILE.parquet...
//!     Streams all parquet files deterministically, reconciling prep.rs sequential drop counts,
//!     measuring independent filter overlaps, collisions against train.bf/holdout.bf, label quality
//!     and multi-depth stability, mate distance/sign, material classes, phase, imbalance, and score bands.
//!   check-keys INDEX_DIR KEYS_TSV
//!     Checks a TSV of (canon_hex, exact_hex, id) against train and holdout sorted key tables.

use arrow_array::{Array, Int8Array, Int16Array, Int32Array, Int64Array, ListArray, RecordBatch, StringArray, UInt8Array, UInt16Array, UInt32Array, cast::AsArray};
use bulletformat::ChessBoard;
use parquet::arrow::arrow_reader::ParquetRecordBatchReaderBuilder;
use std::{
    collections::{BTreeMap, HashSet},
    fs::File,
    io::{BufRead, BufReader, BufWriter, Read, Write},
    sync::Mutex,
};
use vexnet::{Best, Pos, classify, in_check, keys, material, parse_fen, record};

const MAX_CP: i64 = 10_000;

// Independent filter bitmask flags (evaluated without short-circuiting for valid positions)
const F_MATE: u8 = 1 << 0;
const F_NO_CP: u8 = 1 << 1;
const F_SCORE_LIMIT: u8 = 1 << 2;
const F_IN_CHECK: u8 = 1 << 3;
const F_BAD_BEST: u8 = 1 << 4;
const F_CAPTURE: u8 = 1 << 5;
const F_PROMO: u8 = 1 << 6;
const F_YARDSTICK: u8 = 1 << 7;

#[derive(Default)]
struct Stats(BTreeMap<String, f64>);
impl Stats {
    fn add(&mut self, k: impl Into<String>, v: f64) {
        *self.0.entry(k.into()).or_default() += v;
    }
    fn merge(&mut self, o: Stats) {
        for (k, v) in o.0 {
            self.add(k, v);
        }
    }
    fn write_tsv(&self, path: &str) {
        let mut w = BufWriter::new(File::create(path).unwrap());
        for (k, v) in &self.0 {
            if v.fract() == 0.0 && v.abs() < 9e15 {
                writeln!(w, "{k}\t{}", *v as i64).unwrap();
            } else {
                writeln!(w, "{k}\t{v:.6}").unwrap();
            }
        }
    }
}

fn int_col(col: &dyn Array, i: usize) -> Option<i64> {
    macro_rules! read {
        ($($t:ty),*) => {
            $(if let Some(x) = col.as_any().downcast_ref::<$t>() {
                return (!x.is_null(i)).then(|| i64::from(x.value(i)));
            })*
        };
    }
    read!(Int8Array, Int16Array, Int32Array, Int64Array, UInt8Array, UInt16Array, UInt32Array);
    panic!("unexpected column type {:?}", col.data_type());
}

fn text_col(col: &dyn Array, i: usize) -> Option<&str> {
    if col.is_null(i) {
        return None;
    }
    col.as_any()
        .downcast_ref::<StringArray>()
        .map(|x| x.value(i))
        .or_else(|| col.as_string_view_opt().map(|x| x.value(i)))
        .or_else(|| col.as_string_opt::<i64>().map(|x| x.value(i)))
}

fn write_sorted_u64(path: &str, v: &mut [u64]) {
    v.sort_unstable();
    let mut w = BufWriter::with_capacity(1 << 23, File::create(path).unwrap());
    for chunk in v.chunks(1 << 16) {
        let mut buf = Vec::with_capacity(chunk.len() * 8);
        for x in chunk {
            buf.extend_from_slice(&x.to_le_bytes());
        }
        w.write_all(&buf).unwrap();
    }
    w.flush().unwrap();
}

fn load_sorted_u64(path: &str) -> Vec<u64> {
    let mut f = File::open(path).unwrap();
    let len = f.metadata().unwrap().len() as usize;
    assert!(len % 8 == 0, "{path}: partial u64");
    let n = len / 8;
    let mut out = Vec::with_capacity(n);
    let mut buf = vec![0u8; 8 * 65536];
    loop {
        let k = f.read(&mut buf).unwrap();
        if k == 0 {
            break;
        }
        assert!(k % 8 == 0);
        for c in buf[..k].chunks_exact(8) {
            out.push(u64::from_le_bytes(c.try_into().unwrap()));
        }
    }
    assert_eq!(out.len(), n);
    out
}

/// Phase matching standard tapered eval (N=1, B=1, R=2, Q=4, max 24).
fn phase_of(p: &Pos) -> u32 {
    let n = |t: usize| p.bbs[t].count_ones();
    (n(3) + n(4) + 2 * n(5) + 4 * n(6)).min(24)
}

fn side_sig(p: &Pos, c: usize) -> (u32, u32, u32, u32, u32) {
    let n = |t: usize| (p.bbs[c] & p.bbs[t]).count_ones();
    (n(6), n(5), n(4), n(3), n(2)) // Q, R, B, N, P
}

/// Material class (unordered sides, stronger/lex-larger first) covering Slice 1 required classes.
fn material_class(p: &Pos) -> (&'static str, bool) {
    let men = (p.bbs[0] | p.bbs[1]).count_ones();
    let a = side_sig(p, 0);
    let b = side_sig(p, 1);
    let (hi, lo) = if a >= b { (a, b) } else { (b, a) };
    let no_pawns = hi.4 == 0 && lo.4 == 0;
    let bare_king_pawnless = no_pawns && (lo == (0, 0, 0, 0, 0));
    let cls = match (hi, lo) {
        ((0, 0, 0, 0, 0), (0, 0, 0, 0, 0)) => "KK",
        ((0, 0, 0, 0, 1), (0, 0, 0, 0, 0)) => "KPK",
        ((0, 0, 0, 0, 2), (0, 0, 0, 0, 0)) => "KPPK",
        ((0, 0, 0, 0, 1), (0, 0, 0, 0, 1)) => "KPvKP",
        ((0, 1, 0, 0, 0), (0, 0, 0, 0, 0)) => "KRK",
        ((0, 1, 0, 0, 1), (0, 1, 0, 0, 0)) => "KRPKR",
        ((0, 1, 0, 0, 0), (0, 0, 0, 0, 1)) => "KRKP",
        ((1, 0, 0, 0, 0), (0, 0, 0, 0, 0)) => "KQK",
        ((1, 0, 0, 0, 0), (0, 1, 0, 0, 0)) => "KQKR",
        ((0, 0, 1, 1, 0), (0, 0, 0, 0, 0)) => "KBNK",
        ((0, 0, 2, 0, 0), (0, 0, 0, 0, 0)) => "KBBK",
        ((0, 0, 1, 0, 0), (0, 0, 0, 0, 0)) => "KBK",
        ((0, 0, 0, 1, 0), (0, 0, 0, 0, 0)) => "KNK",
        ((0, 0, 0, 2, 0), (0, 0, 0, 0, 0)) => "KNNK",
        ((0, 1, 0, 0, 0), (0, 0, 1, 0, 0)) => "KRKB",
        ((0, 1, 0, 0, 0), (0, 0, 0, 1, 0)) => "KRKN",
        _ if hi.0 == 0 && hi.1 == 0 && lo.0 == 0 && lo.1 == 0 && hi.2 + hi.3 + lo.2 + lo.3 == 0 && hi.4 + lo.4 >= 2 => "pawn_2plus",
        _ if bare_king_pawnless => "bare_king_pawnless_other",
        _ if men <= 8 && hi.0 == 0 && hi.1 == 0 && lo.0 == 0 && lo.1 == 0 && hi.2 + hi.3 + lo.2 + lo.3 > 0 => "minor_only_le8",
        _ if men <= 5 => "other_le5",
        _ if men <= 7 => "other_6_7",
        _ if men <= 11 => "other_8_11",
        _ => "other_12plus",
    };
    (cls, bare_king_pawnless)
}

fn men_bin(men: u32) -> &'static str {
    match men {
        2 => "2",
        3 => "3",
        4 => "4",
        5 => "5",
        6 => "6",
        7 => "7",
        8..=11 => "8_11",
        12..=15 => "12_15",
        16..=19 => "16_19",
        20..=23 => "20_23",
        24..=27 => "24_27",
        28..=31 => "28_31",
        _ => "32",
    }
}

fn phase_bin(ph: u32) -> &'static str {
    match ph {
        0 => "00",
        1..=4 => "01_04",
        5..=8 => "05_08",
        9..=16 => "09_16",
        _ => "17_24",
    }
}

fn knodes_bin(k: i64) -> &'static str {
    match k {
        ..=9 => "00_lt10",
        10..=99 => "01_10_99",
        100..=999 => "02_100_999",
        1_000..=9_999 => "03_1k_10k",
        10_000..=99_999 => "04_10k_100k",
        100_000..=999_999 => "05_100k_1M",
        _ => "06_1M_plus",
    }
}

fn score_bin_cp(abs_cp: i64) -> &'static str {
    match abs_cp {
        0..=49 => "00000",
        50..=99 => "00050",
        100..=199 => "00100",
        200..=399 => "00200",
        400..=799 => "00400",
        800..=1599 => "00800",
        1600..=3199 => "01600",
        3200..=9999 => "03200",
        _ => "10000plus",
    }
}

fn mate_dist_bin(abs_m: i64) -> &'static str {
    match abs_m {
        0 => "0",
        1 => "1",
        2 => "2",
        3 => "3",
        4 => "4",
        5 => "5",
        6 => "6",
        7..=10 => "07_10",
        11..=20 => "11_20",
        _ => "21_plus",
    }
}

fn board_to_pos(b: &ChessBoard) -> Pos {
    let mut p = Pos::default();
    for (pc, sq) in b.into_iter() {
        let theirs = usize::from((pc >> 3) != 0);
        let t = usize::from(pc & 7); // 0=P,1=N,2=B,3=R,4=Q,5=K
        let bit = 1u64 << usize::from(sq);
        p.bbs[theirs] |= bit;
        p.bbs[2 + t] |= bit;
    }
    p
}

fn add_char_hist(s: &mut Stats, prefix: &str, p: &Pos, b: &ChessBoard, score_tag: &str) {
    let men = (p.bbs[0] | p.bbs[1]).count_ones();
    let (cls, bare_pawnless) = material_class(p);
    let imb = material(b).abs().min(9);
    let ph = phase_of(p);
    s.add(format!("{prefix}.n"), 1.0);
    s.add(format!("{prefix}.men.{}", men_bin(men)), 1.0);
    s.add(format!("{prefix}.class.{cls}"), 1.0);
    if bare_pawnless {
        s.add(format!("{prefix}.bare_king_pawnless"), 1.0);
    }
    s.add(format!("{prefix}.imb.{imb}"), 1.0);
    s.add(format!("{prefix}.phase.{}", phase_bin(ph)), 1.0);
    s.add(format!("{prefix}.score.{score_tag}"), 1.0);
}

fn index_bf(a: &[String]) {
    let (train_path, hold_path, out_dir) = (&a[0], &a[1], &a[2]);
    std::fs::create_dir_all(out_dir).unwrap();
    let mut stats = Stats::default();
    for (label, path, c_out, e_out) in [
        ("train", train_path, format!("{out_dir}/train_canon.u64"), format!("{out_dir}/train_exact.u64")),
        ("holdout", hold_path, format!("{out_dir}/holdout_canon.u64"), format!("{out_dir}/holdout_exact.u64")),
    ] {
        let len = std::fs::metadata(path).unwrap().len() as usize;
        assert!(len % 32 == 0, "{path}: not multiple of 32");
        let n = len / 32;
        let mut r = BufReader::with_capacity(1 << 23, File::open(path).unwrap());
        let mut canons = Vec::with_capacity(n);
        let mut exacts = Vec::with_capacity(n);
        let mut rec = [0u8; 32];
        for _ in 0..n {
            r.read_exact(&mut rec).unwrap();
            let b: ChessBoard = unsafe { std::mem::transmute(rec) };
            let (ex, ca) = keys(&b);
            exacts.push(ex);
            canons.push(ca);
            let p = board_to_pos(&b);
            add_char_hist(&mut stats, label, &p, &b, score_bin_cp(i64::from(b.score).abs()));
        }
        write_sorted_u64(&c_out, &mut canons);
        write_sorted_u64(&e_out, &mut exacts);
        eprintln!("indexed {label}: {n} records");
    }
    stats.write_tsv(&format!("{out_dir}/bf-audit.tsv"));
}

#[derive(Default, Clone)]
struct EvalRun {
    line: String,
    depth: i64,
    knodes: i64,
    cp: Option<i64>,
    mate: Option<i64>,
    rival_cp: Option<i64>,
    /// Best (shortest win / longest loss) mover-relative mate among additional PVs at equal (depth, knodes)
    rival_mate_score: Option<i64>,
    pvs: u32,
}

/// Convert mover-relative mate distance to monotonic ordering score (larger = better for mover).
fn mate_order_score(mover_mate: i64) -> i64 {
    if mover_mate > 0 {
        1_000_000 - mover_mate
    } else if mover_mate < 0 {
        -1_000_000 - mover_mate
    } else {
        // mate 0 (already mated) treated as worst/special
        -1_000_000
    }
}

#[derive(Default, Clone)]
struct Group {
    fen: String,
    best: EvalRun,
    second: Option<EvalRun>,
    has_best: bool,
    eval_count: u32,
}

impl Group {
    fn push_eval(&mut self, line: &str, d: i64, k: i64, cp: Option<i64>, mate: Option<i64>, is_black: bool) {
        let mover_cp = cp.map(|x| if is_black { -x } else { x });
        let mover_m = mate.map(|x| if is_black { -x } else { x });
        if !self.has_best {
            self.best = EvalRun { line: line.to_string(), depth: d, knodes: k, cp, mate, rival_cp: None, rival_mate_score: None, pvs: 1 };
            self.has_best = true;
            self.eval_count = 1;
            return;
        }
        match (d, k).cmp(&(self.best.depth, self.best.knodes)) {
            std::cmp::Ordering::Greater => {
                let prev = std::mem::replace(
                    &mut self.best,
                    EvalRun { line: line.to_string(), depth: d, knodes: k, cp, mate, rival_cp: None, rival_mate_score: None, pvs: 1 },
                );
                self.second = Some(prev);
                self.eval_count += 1;
            }
            std::cmp::Ordering::Equal => {
                self.best.pvs += 1;
                if let Some(mc) = mover_cp {
                    self.best.rival_cp = Some(self.best.rival_cp.map_or(mc, |x| x.max(mc)));
                }
                if let Some(mm) = mover_m {
                    let ms = mate_order_score(mm);
                    self.best.rival_mate_score = Some(self.best.rival_mate_score.map_or(ms, |x| x.max(ms)));
                }
            }
            std::cmp::Ordering::Less => {
                if self.second.as_ref().is_none_or(|s| (d, k) > (s.depth, s.knodes)) {
                    self.second = Some(EvalRun { line: line.to_string(), depth: d, knodes: k, cp, mate, rival_cp: None, rival_mate_score: None, pvs: 1 });
                }
                self.eval_count += 1;
            }
        }
    }

    fn join(&mut self, o: Group) {
        if !o.has_best {
            return;
        }
        let prev_second = self.second.clone();
        match (o.best.depth, o.best.knodes).cmp(&(self.best.depth, self.best.knodes)) {
            std::cmp::Ordering::Greater => {
                let old_best = std::mem::replace(&mut self.best, o.best);
                self.second = match o.second {
                    Some(os) if (os.depth, os.knodes) > (old_best.depth, old_best.knodes) => Some(os),
                    _ => Some(old_best),
                };
            }
            std::cmp::Ordering::Equal => {
                self.best.pvs += o.best.pvs;
                let is_b = o.fen.contains(" b ");
                let first_cp = o.best.cp.map(|x| if is_b { -x } else { x });
                self.best.rival_cp = self.best.rival_cp.max(o.best.rival_cp).max(first_cp);
                let first_ms = o.best.mate.map(|x| mate_order_score(if is_b { -x } else { x }));
                self.best.rival_mate_score = self.best.rival_mate_score.max(o.best.rival_mate_score).max(first_ms);
                if let Some(os) = o.second {
                    if prev_second.as_ref().is_none_or(|s| (os.depth, os.knodes) > (s.depth, s.knodes)) {
                        self.second = Some(os);
                    }
                }
            }
            std::cmp::Ordering::Less => {
                if self.second.as_ref().is_none_or(|s| (o.best.depth, o.best.knodes) > (s.depth, s.knodes)) {
                    self.second = Some(o.best);
                }
            }
        }
        self.eval_count += o.eval_count;
    }
}

struct Indices {
    yard: HashSet<u64>,
    train_canon: Vec<u64>,
    train_exact: Vec<u64>,
    hold_canon: Vec<u64>,
    hold_exact: Vec<u64>,
}

fn contains_sorted(v: &[u64], key: u64) -> bool {
    v.binary_search(&key).is_ok()
}

fn emit_group(g: &Group, idx: &Indices, s: &mut Stats) {
    s.add("positions", 1.0);
    let b = &g.best;
    let Some(p) = parse_fen(&g.fen) else {
        s.add("seq_drop.invalid", 1.0);
        return;
    };
    let side = usize::from(p.black);
    if in_check(&p, 1 - side) {
        s.add("seq_drop.invalid", 1.0);
        return;
    }
    s.add("valid_positions", 1.0);

    // Evaluate every filter independently (no short-circuit)
    let mut mask: u8 = 0;
    if b.mate.is_some() {
        mask |= F_MATE;
    }
    if b.cp.is_none() {
        mask |= F_NO_CP;
    }
    if b.cp.is_some_and(|x| x.abs() > MAX_CP) {
        mask |= F_SCORE_LIMIT;
    }
    let checked = in_check(&p, side);
    if checked {
        mask |= F_IN_CHECK;
    }
    let best_uci = b.line.split(' ').next().unwrap_or("");
    let best_cls = classify(&p, best_uci);
    match best_cls {
        Best::Bad => mask |= F_BAD_BEST,
        Best::Capture => mask |= F_CAPTURE,
        Best::Promotion => mask |= F_PROMO,
        Best::Quiet => {}
    }
    let board_cp_i16 = b.cp.map_or(0i16, |x| x.clamp(i16::MIN.into(), i16::MAX.into()) as i16);
    let board = record(&p, board_cp_i16);
    let (exact, canon) = keys(&board);
    if idx.yard.contains(&canon) {
        mask |= F_YARDSTICK;
    }

    // Reconcile exact prep.rs sequential drop reason
    let seq_reason = if b.mate.is_some() {
        "mate"
    } else if b.cp.is_none() {
        "no_cp"
    } else if b.cp.unwrap().abs() > MAX_CP {
        "score_beyond_limit"
    } else if checked {
        "in_check"
    } else {
        match best_cls {
            Best::Bad => "bad_best",
            Best::Capture => "capture",
            Best::Promotion => "promotion",
            Best::Quiet if (mask & F_YARDSTICK) != 0 => "yardstick",
            Best::Quiet => "kept",
        }
    };
    s.add(format!("seq_drop.{seq_reason}"), 1.0);

    // Full independent Venn bitmask count (bits: M=mate, N=nocp, S=scorelim, K=check, B=bad, C=cap, P=promo, Y=yard)
    s.add(format!("mask.{mask:02x}"), 1.0);

    // Check collisions with train.bf and holdout.bf
    let in_tc = contains_sorted(&idx.train_canon, canon);
    let in_te = contains_sorted(&idx.train_exact, exact);
    let in_hc = contains_sorted(&idx.hold_canon, canon);
    let in_he = contains_sorted(&idx.hold_exact, exact);

    let record_class_stats = |s: &mut Stats, tag: &str, do_hist: bool| {
        s.add(format!("cls.{tag}.n"), 1.0);
        s.add(format!("cls.{tag}.depth.{:02}", (b.depth / 5 * 5).min(95)), 1.0);
        s.add(format!("cls.{tag}.depth_sum"), b.depth as f64);
        s.add(format!("cls.{tag}.knodes.{}", knodes_bin(b.knodes)), 1.0);
        if in_tc {
            s.add(format!("cls.{tag}.coll_train_canon"), 1.0);
        }
        if in_te {
            s.add(format!("cls.{tag}.coll_train_exact"), 1.0);
        }
        if in_hc {
            s.add(format!("cls.{tag}.coll_hold_canon"), 1.0);
        }
        if in_he {
            s.add(format!("cls.{tag}.coll_hold_exact"), 1.0);
        }
        if b.pvs > 1 {
            s.add(format!("cls.{tag}.multipv"), 1.0);
            if let Some(cp) = b.cp {
                let mover_cp = if p.black { -cp } else { cp };
                if b.rival_cp.is_none_or(|r| r <= mover_cp) {
                    s.add(format!("cls.{tag}.multipv_first_best_cp"), 1.0);
                }
            }
            if let Some(m) = b.mate {
                let mover_ms = mate_order_score(if p.black { -m } else { m });
                if b.rival_mate_score.is_none_or(|r| r <= mover_ms) {
                    s.add(format!("cls.{tag}.multipv_first_best_mate"), 1.0);
                }
            }
        }
        if let Some(sec) = &g.second {
            s.add(format!("cls.{tag}.has_second_eval"), 1.0);
            match (b.cp, sec.cp, b.mate, sec.mate) {
                (Some(c1), Some(c2), None, None) => {
                    let m1 = if p.black { -c1 } else { c1 };
                    let m2 = if p.black { -c2 } else { c2 };
                    let d = (m1 - m2).abs();
                    s.add(format!("cls.{tag}.stab_cp_n"), 1.0);
                    s.add(format!("cls.{tag}.stab_cp_absdiff_sum"), d as f64);
                    if d > 100 {
                        s.add(format!("cls.{tag}.stab_cp_gt100"), 1.0);
                    }
                    if d > 300 {
                        s.add(format!("cls.{tag}.stab_cp_gt300"), 1.0);
                    }
                    if (m1 > 0 && m2 < 0) || (m1 < 0 && m2 > 0) {
                        s.add(format!("cls.{tag}.stab_cp_signflip"), 1.0);
                    }
                }
                (None, None, Some(m1), Some(m2)) => {
                    let mm1 = if p.black { -m1 } else { m1 };
                    let mm2 = if p.black { -m2 } else { m2 };
                    s.add(format!("cls.{tag}.stab_mate_n"), 1.0);
                    if mm1 == mm2 {
                        s.add(format!("cls.{tag}.stab_mate_exact"), 1.0);
                    }
                    if (mm1 - mm2).abs() <= 1 && mm1.signum() == mm2.signum() {
                        s.add(format!("cls.{tag}.stab_mate_within1"), 1.0);
                    }
                    if mm1.signum() != mm2.signum() {
                        s.add(format!("cls.{tag}.stab_mate_signflip"), 1.0);
                    }
                }
                _ => {
                    s.add(format!("cls.{tag}.stab_type_flip"), 1.0);
                }
            }
        }
        if do_hist {
            let stag = if let Some(m) = b.mate {
                let _ = m;
                "mate"
            } else if let Some(c) = b.cp {
                score_bin_cp(c.abs())
            } else {
                "nocp"
            };
            add_char_hist(s, &format!("hist.{tag}"), &p, &board, stag);
        }
    };

    if seq_reason == "kept" {
        record_class_stats(s, "kept", true);
    }
    if (mask & F_MATE) != 0 {
        record_class_stats(s, "mate_any", true);
        if (mask & !F_MATE & !F_YARDSTICK) == 0 {
            record_class_stats(s, "mate_only", false);
        }
        if let Some(m) = b.mate {
            let mm = if p.black { -m } else { m };
            let sign = if mm > 0 { "pos" } else if mm < 0 { "neg" } else { "zero" };
            s.add(format!("mate.sign.{sign}.{}", mate_dist_bin(mm.abs())), 1.0);
            let men = (p.bbs[0] | p.bbs[1]).count_ones();
            let imb = material(&board).abs();
            if mm.abs() >= 1 && mm.abs() <= 5 {
                let tag = if mm > 0 { "mate_1_5_pos" } else { "mate_1_5_neg" };
                add_char_hist(s, &format!("hist.{tag}"), &p, &board, "mate");
                if men >= 8 && imb >= 4 {
                    s.add(format!("mate.lopsided_1_5.{sign}"), 1.0);
                }
            }
            if checked {
                s.add("mate.in_check", 1.0);
            }
            if best_cls == Best::Capture {
                s.add("mate.best_capture", 1.0);
            }
            if best_cls == Best::Promotion {
                s.add("mate.best_promo", 1.0);
            }
            if men <= 5 {
                s.add(format!("mate.le5.{sign}.{}", mate_dist_bin(mm.abs())), 1.0);
            }
            if men == 3 && p.bbs[2].count_ones() == 1 {
                s.add("mate.kpk", 1.0);
            }
        }
    }
    if (mask & F_IN_CHECK) != 0 {
        record_class_stats(s, "in_check_any", true);
        if (mask & F_MATE) == 0 && (mask & F_SCORE_LIMIT) == 0 {
            record_class_stats(s, "in_check_cp", false);
        }
    }
    if (mask & F_CAPTURE) != 0 {
        record_class_stats(s, "capture_any", true);
        if seq_reason == "capture" {
            record_class_stats(s, "capture_seq", true);
        }
    }
    if (mask & F_PROMO) != 0 {
        record_class_stats(s, "promo_any", true);
        if seq_reason == "promotion" {
            record_class_stats(s, "promo_seq", true);
        }
    }
    if (mask & F_SCORE_LIMIT) != 0 && (mask & F_MATE) == 0 {
        record_class_stats(s, "score_limit_cp", true);
    }
}

fn scan_parquet(path: &str, idx: &Indices) -> (Stats, Group, Group) {
    let reader = ParquetRecordBatchReaderBuilder::try_new(File::open(path).unwrap())
        .unwrap()
        .with_batch_size(65536)
        .build()
        .unwrap();
    let mut s = Stats::default();
    let (mut g, mut head) = (Group::default(), None);
    for batch in reader {
        let b: RecordBatch = batch.unwrap();
        let c = |n: &str| b.column_by_name(n).unwrap().as_ref();
        let (fen, line, depth, knodes, cp, mate) = (c("fen"), c("line"), c("depth"), c("knodes"), c("cp"), c("mate"));
        for i in 0..b.num_rows() {
            s.add("rows", 1.0);
            let f = text_col(fen, i).unwrap();
            let d = int_col(depth, i).unwrap_or(0);
            let k = int_col(knodes, i).unwrap_or(0);
            let cpi = int_col(cp, i);
            let mi = int_col(mate, i);
            let ln = text_col(line, i).unwrap_or("");
            if f != g.fen {
                if !g.fen.is_empty() {
                    if head.is_none() {
                        head = Some(g.clone());
                    } else {
                        emit_group(&g, idx, &mut s);
                    }
                }
                g = Group { fen: f.to_string(), ..Default::default() };
            }
            let is_black = f.contains(" b ");
            g.push_eval(ln, d, k, cpi, mi, is_black);
        }
    }
    (s, head.expect("parquet has >=2 positions"), g)
}

fn audit_parquets(a: &[String]) {
    let (idx_dir, yard_path, threads, out_dir) = (&a[0], &a[1], a[2].parse::<usize>().unwrap(), &a[3]);
    std::fs::create_dir_all(out_dir).unwrap();
    let yard: HashSet<u64> = BufReader::new(File::open(yard_path).unwrap())
        .lines()
        .map(|l| keys(&record(&parse_fen(&l.unwrap()).unwrap(), 0)).1)
        .collect();
    let idx = Indices {
        yard,
        train_canon: load_sorted_u64(&format!("{idx_dir}/train_canon.u64")),
        train_exact: load_sorted_u64(&format!("{idx_dir}/train_exact.u64")),
        hold_canon: load_sorted_u64(&format!("{idx_dir}/holdout_canon.u64")),
        hold_exact: load_sorted_u64(&format!("{idx_dir}/holdout_exact.u64")),
    };
    eprintln!(
        "loaded indices: yard={} tc={} te={} hc={} he={}",
        idx.yard.len(),
        idx.train_canon.len(),
        idx.train_exact.len(),
        idx.hold_canon.len(),
        idx.hold_exact.len()
    );
    let mut paths = a[4..].to_vec();
    paths.sort_by_key(|p| p.rsplit('/').next().unwrap().to_string());
    let todo = Mutex::new(paths.iter().enumerate().rev().collect::<Vec<_>>());
    let total = Mutex::new(Stats::default());
    let edges = Mutex::new(BTreeMap::new());
    std::thread::scope(|sc| {
        for _ in 0..threads {
            sc.spawn(|| {
                while let Some((i, f)) = {
                    let x = todo.lock().unwrap().pop();
                    x
                } {
                    let (s, h, t) = scan_parquet(f, &idx);
                    eprintln!("done {}: pos={}", f.rsplit('/').next().unwrap(), s.0.get("positions").copied().unwrap_or(0.0) as i64);
                    edges.lock().unwrap().insert(i, (h, t));
                    total.lock().unwrap().merge(s);
                }
            });
        }
    });
    let mut chain: Vec<Group> = Vec::new();
    let mut crossing = 0u64;
    for g in edges.into_inner().unwrap().into_values().flat_map(|(h, t)| [h, t]) {
        match chain.last_mut() {
            Some(l) if l.fen == g.fen => {
                l.join(g);
                crossing += 1;
            }
            _ => chain.push(g),
        }
    }
    let mut st = total.into_inner().unwrap();
    st.add("positions_crossing_boundary", crossing as f64);
    for g in &chain {
        emit_group(g, &idx, &mut st);
    }
    st.write_tsv(&format!("{out_dir}/parquet-audit.tsv"));
    eprintln!("wrote {out_dir}/parquet-audit.tsv");
}

fn check_keys(a: &[String]) {
    let (idx_dir, keys_tsv) = (&a[0], &a[1]);
    let tc = load_sorted_u64(&format!("{idx_dir}/train_canon.u64"));
    let te = load_sorted_u64(&format!("{idx_dir}/train_exact.u64"));
    let hc = load_sorted_u64(&format!("{idx_dir}/holdout_canon.u64"));
    let he = load_sorted_u64(&format!("{idx_dir}/holdout_exact.u64"));
    let mut n = 0usize;
    let (mut n_tc, mut n_te, mut n_hc, mut n_he) = (0usize, 0usize, 0usize, 0usize);
    for line in BufReader::new(File::open(keys_tsv).unwrap()).lines() {
        let l = line.unwrap();
        if l.is_empty() || l.starts_with("canon_hex\t") {
            continue;
        }
        let mut it = l.split('\t');
        let c = u64::from_str_radix(it.next().unwrap(), 16).unwrap();
        let e = u64::from_str_radix(it.next().unwrap(), 16).unwrap();
        let id = it.next().unwrap_or("");
        let btc = contains_sorted(&tc, c);
        let bte = contains_sorted(&te, e);
        let bhc = contains_sorted(&hc, c);
        let bhe = contains_sorted(&he, e);
        n += 1;
        n_tc += usize::from(btc);
        n_te += usize::from(bte);
        n_hc += usize::from(bhc);
        n_he += usize::from(bhe);
        if btc || bte || bhc || bhe {
            println!("{id}\ttrain_canon={}\ttrain_exact={}\thold_canon={}\thold_exact={}", usize::from(btc), usize::from(bte), usize::from(bhc), usize::from(bhe));
        }
    }
    eprintln!("checked={n} train_canon={n_tc} train_exact={n_te} hold_canon={n_hc} hold_exact={n_he}");
}

/// Deterministically extract reserved-bucket puzzle candidate rows (mateIn2..5 in bucket 0,
/// non-mate tactical in bucket 1) from Lichess/chess-puzzles parquet files into a TSV.
fn extract_puzzles(a: &[String]) {
    let (out_tsv, pool_mate, pool_def) = (&a[0], a[1].parse::<usize>().unwrap(), a[2].parse::<usize>().unwrap());
    let mut w = BufWriter::new(File::create(out_tsv).unwrap());
    writeln!(w, "bucket\tpuzzle_id\tgame_id\tfen\tmoves\trating\tthemes").unwrap();
    let mut total_rows = 0u64;
    let mut mate_cnt = [0usize; 6];
    let mut def_cnt = 0usize;
    let fnv_bucket = |gid: &str| -> u8 {
        // Deterministic SHA-free mixer using vexnet::mix on FNV-1a (bucket 0 = V-mates, 1 = V-defence, 2..19 = untouched)
        let h = gid.bytes().fold(0xcbf2_9ce4_8422_2325u64, |acc, b| (acc ^ u64::from(b)).wrapping_mul(0x0100_0000_01b3));
        (vexnet::mix(h) % 20) as u8
    };
    let tac_themes = ["advantage", "crushing", "hangingPiece", "fork", "pin", "skewer", "trappedPiece", "sacrifice"];
    for path in &a[3..] {
        let reader = ParquetRecordBatchReaderBuilder::try_new(File::open(path).unwrap())
            .unwrap()
            .with_batch_size(65536)
            .build()
            .unwrap();
        for batch in reader {
            let b: RecordBatch = batch.unwrap();
            let c = |n: &str| b.column_by_name(n).unwrap().as_ref();
            let (pid, gid, fen, moves, rating, themes) = (c("PuzzleId"), c("GameId"), c("FEN"), c("Moves"), c("Rating"), c("Themes"));
            let th_list = themes.as_any().downcast_ref::<ListArray>().expect("Themes should be ListArray");
            let th_vals = th_list.values();
            let offsets = th_list.value_offsets();
            for i in 0..b.num_rows() {
                total_rows += 1;
                let g_raw = text_col(gid, i).unwrap_or("");
                let g = g_raw.split('#').next().unwrap_or(g_raw).split('/').next().unwrap_or(g_raw);
                let bk = fnv_bucket(g);
                if bk > 1 {
                    continue;
                }
                let s0 = offsets[i] as usize;
                let s1 = offsets[i + 1] as usize;
                let mut tlist = Vec::with_capacity(s1 - s0);
                for j in s0..s1 {
                    if let Some(t) = text_col(th_vals.as_ref(), j) {
                        tlist.push(t);
                    }
                }
                if bk == 0 {
                    let mut md = 0usize;
                    for d in 2..=5 {
                        let tag = match d { 2 => "mateIn2", 3 => "mateIn3", 4 => "mateIn4", _ => "mateIn5" };
                        if tlist.contains(&tag) {
                            md = d;
                            break;
                        }
                    }
                    if md >= 2 && mate_cnt[md] < pool_mate {
                        mate_cnt[md] += 1;
                        writeln!(
                            w,
                            "0\t{}\t{}\t{}\t{}\t{}\t{}",
                            text_col(pid, i).unwrap_or(""),
                            g,
                            text_col(fen, i).unwrap_or(""),
                            text_col(moves, i).unwrap_or(""),
                            int_col(rating, i).unwrap_or(0),
                            tlist.join(" ")
                        )
                        .unwrap();
                    }
                } else if bk == 1 && def_cnt < pool_def {
                    if !tlist.contains(&"mate") && tlist.iter().any(|t| tac_themes.contains(t)) {
                        def_cnt += 1;
                        writeln!(
                            w,
                            "1\t{}\t{}\t{}\t{}\t{}\t{}",
                            text_col(pid, i).unwrap_or(""),
                            g,
                            text_col(fen, i).unwrap_or(""),
                            text_col(moves, i).unwrap_or(""),
                            int_col(rating, i).unwrap_or(0),
                            tlist.join(" ")
                        )
                        .unwrap();
                    }
                }
            }
        }
    }
    w.flush().unwrap();
    eprintln!("extract-puzzles: scanned={total_rows} mate={mate_cnt:?} def={def_cnt}");
}

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    match a.first().map(String::as_str) {
        Some("index-bf") => index_bf(&a[1..]),
        Some("audit-parquets") => audit_parquets(&a[1..]),
        Some("check-keys") => check_keys(&a[1..]),
        Some("extract-puzzles") => extract_puzzles(&a[1..]),
        _ => panic!("usage: index-bf | audit-parquets | check-keys | extract-puzzles"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn classes_and_phase() {
        let p = parse_fen("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1").unwrap();
        assert_eq!(material_class(&p), ("KPK", false));
        assert_eq!(phase_of(&p), 0);
        let p2 = parse_fen("8/8/8/4k3/8/8/8/2B1KB2 w - - 0 1").unwrap();
        assert_eq!(material_class(&p2), ("KBBK", true));
        assert_eq!(phase_of(&p2), 2);
        let p3 = parse_fen("4k3/8/8/8/8/8/8/R3K2R w - - 0 1").unwrap();
        assert_eq!(material_class(&p3), ("bare_king_pawnless_other", true));
        assert_eq!(phase_of(&p3), 4);
    }

    #[test]
    fn group_tracks_second_eval_and_multipv_mate() {
        let mut g = Group { fen: "x w -".into(), ..Default::default() };
        g.push_eval("a1a2", 20, 100, None, Some(5), false);
        g.push_eval("b1b2", 25, 50, None, Some(4), false);
        g.push_eval("c1c2", 25, 50, None, Some(3), false); // shorter mate listed second
        assert_eq!(g.best.mate, Some(4));
        assert_eq!(g.best.pvs, 2);
        assert!(g.best.rival_mate_score.unwrap() > mate_order_score(4));
        assert_eq!(g.second.unwrap().mate, Some(5));
    }
}

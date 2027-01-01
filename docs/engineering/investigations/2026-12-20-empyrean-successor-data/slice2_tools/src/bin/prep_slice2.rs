//! Deterministic Slice 2 dataset builder for Empyrean successor (`C1`, `C1b`, `TM`, `TU`, `TE`).
//! Reuses vexnet unchanged via path dependency. Never modifies train.bf or holdout.bf.
//!
//! Subcommands:
//!   build-base TRAIN.bf EXCL_U64 OUT_DIR
//!   permute SRC_BF DST_BF SEED
//!   build-te BASE_BF LE7_COUNTS_TSV EXCL_U64 OUT_DIR SEED
//!   build-tm-tu BASE_BF EXCL_U64 WORK_TMP OUT_TM OUT_TU THREADS SEED PARQUET...
//!   verify-bf TARGET_BF EXCL_U64 EXPECTED_RECORDS

use arrow_array::{Array, Int8Array, Int16Array, Int32Array, Int64Array, RecordBatch, StringArray, UInt8Array, UInt16Array, UInt32Array, cast::AsArray};
use bulletformat::ChessBoard;
use parquet::arrow::arrow_reader::ParquetRecordBatchReaderBuilder;
use rand::{SeedableRng, seq::SliceRandom};
use rand_chacha::ChaCha8Rng;
use std::{
    collections::{BTreeMap, HashMap},
    fs::File,
    io::{BufRead, BufReader, BufWriter, Read, Write},
    sync::Mutex,
};
use vexnet::{Best, Pos, classify, in_check, keys, mix, parse_fen, record};

const BUCKETS: usize = 256;
const MAX_CP: i64 = 10_000;
const FM_NUM: u128 = 32_530_327;
const FM_DEN: u128 = 256_894_897 + 32_530_327;
const FU_NUM: u128 = 81_778_973 + 25_097_699 + 685_631;
const FU_DEN: u128 = 256_894_897 + 107_562_303;
const KQK_REPEAT_CAP: usize = 10;

/// Disjoint <=7-man class shares from data/wdl-selfplay.epd (100,000 rows, verified exact sum = 7,614).
const WDL_SP_LE7_COUNTS: &[(&str, usize)] = &[
    ("KK", 0),
    ("KPK", 208),
    ("KPPK", 96),
    ("KPvKP", 134),
    ("KRK", 41),
    ("KRPKR", 325),
    ("KRKP", 27),
    ("KQK", 5),
    ("KQKR", 2),
    ("KBNK", 0),
    ("KBBK", 0),
    ("KBK", 0),
    ("KNK", 0),
    ("KNNK", 0),
    ("KRKB", 91),
    ("KRKN", 0),
    ("pawn_2plus_le7", 636),
    ("minor_only_le7", 2788),
    ("bare_king_pawnless_other", 2),
    ("other_le5", 536),
    ("other_6_7", 2723),
];
const WDL_SP_TOTAL: f64 = 100_000.0;

#[repr(C)]
#[derive(Clone, Copy)]
struct PoolRec {
    board: ChessBoard,
    exact: u64,
    depth: u32,
    knodes: u32,
    tag: u8, // 0=base, 1=mate_only, 2=capture_seq, 3=in_check_cp, 4=promo_seq
    _pad: [u8; 7],
}

fn as_bytes<T: Copy>(v: &[T]) -> &[u8] {
    unsafe { std::slice::from_raw_parts(v.as_ptr().cast(), std::mem::size_of_val(v)) }
}

fn load_excl(path: &str) -> Vec<u64> {
    let mut f = File::open(path).unwrap();
    let len = f.metadata().unwrap().len() as usize;
    assert!(len % 8 == 0);
    let mut out = Vec::with_capacity(len / 8);
    let mut buf = vec![0u8; 8 * 65536];
    loop {
        let k = f.read(&mut buf).unwrap();
        if k == 0 {
            break;
        }
        for c in buf[..k].chunks_exact(8) {
            out.push(u64::from_le_bytes(c.try_into().unwrap()));
        }
    }
    assert!(out.windows(2).all(|w| w[0] <= w[1]), "exclusion file not sorted");
    out
}

fn is_excl(excl: &[u64], canon: u64) -> bool {
    excl.binary_search(&canon).is_ok()
}

fn board_to_pos(b: &ChessBoard) -> Pos {
    let mut p = Pos::default();
    for (pc, sq) in b.into_iter() {
        let theirs = usize::from((pc >> 3) != 0);
        let t = usize::from(pc & 7);
        let bit = 1u64 << usize::from(sq);
        p.bbs[theirs] |= bit;
        p.bbs[2 + t] |= bit;
    }
    p
}

fn side_sig(p: &Pos, c: usize) -> (u32, u32, u32, u32, u32) {
    let n = |t: usize| (p.bbs[c] & p.bbs[t]).count_ones();
    (n(6), n(5), n(4), n(3), n(2))
}

/// Disjoint <=7-man class name, or None if men >= 8.
fn le7_class(p: &Pos) -> Option<&'static str> {
    let men = (p.bbs[0] | p.bbs[1]).count_ones();
    if men > 7 {
        return None;
    }
    let a = side_sig(p, 0);
    let b = side_sig(p, 1);
    let (hi, lo) = if a >= b { (a, b) } else { (b, a) };
    let no_pawns = hi.4 == 0 && lo.4 == 0;
    let bare = no_pawns && lo == (0, 0, 0, 0, 0);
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
        _ if hi.0 == 0 && hi.1 == 0 && lo.0 == 0 && lo.1 == 0 && hi.2 + hi.3 + lo.2 + lo.3 == 0 && hi.4 + lo.4 >= 2 => "pawn_2plus_le7",
        _ if bare => "bare_king_pawnless_other",
        _ if hi.0 == 0 && hi.1 == 0 && lo.0 == 0 && lo.1 == 0 && hi.2 + hi.3 + lo.2 + lo.3 > 0 => "minor_only_le7",
        _ if men <= 5 => "other_le5",
        _ => "other_6_7",
    };
    Some(cls)
}

/// Bounded mover-relative mate-to-cp mapping verified in slice2-methodology.md section 2.
/// M1 -> +4000, M5 -> +3840, M21+ -> +3200; symmetric negative for getting mated.
fn mate_to_white_cp(white_mate: i64) -> i16 {
    if white_mate == 0 {
        return 0;
    }
    let mag = (4000 - 40 * (white_mate.abs() - 1).min(20)).max(3200);
    (if white_mate > 0 { mag } else { -mag }) as i16
}

fn read_bf_stream(path: &str, mut f: impl FnMut(ChessBoard)) {
    let len = std::fs::metadata(path).unwrap().len() as usize;
    assert!(len % 32 == 0, "{path}: not multiple of 32");
    let mut r = BufReader::with_capacity(1 << 23, File::open(path).unwrap());
    let mut buf = vec![0u8; 32 * 4096];
    loop {
        let k = r.read(&mut buf).unwrap();
        if k == 0 {
            break;
        }
        assert!(k % 32 == 0);
        for c in buf[..k].chunks_exact(32) {
            let arr: [u8; 32] = c.try_into().unwrap();
            f(unsafe { std::mem::transmute::<[u8; 32], ChessBoard>(arr) });
        }
    }
}

fn load_pool_recs(path: &str) -> Vec<PoolRec> {
    let mut f = File::open(path).unwrap();
    let len = f.metadata().unwrap().len() as usize;
    let sz = std::mem::size_of::<PoolRec>();
    assert!(len % sz == 0, "{path}: partial PoolRec");
    let n = len / sz;
    let mut v: Vec<PoolRec> = Vec::with_capacity(n);
    unsafe {
        f.read_exact(std::slice::from_raw_parts_mut(v.as_mut_ptr().cast(), n * sz)).unwrap();
        v.set_len(n);
    }
    v
}

struct BucketWriter {
    dir: String,
    files: Vec<BufWriter<File>>,
}
impl BucketWriter {
    fn new(dir: &str) -> Self {
        std::fs::create_dir_all(dir).unwrap();
        let files = (0..BUCKETS)
            .map(|i| BufWriter::with_capacity(1 << 18, File::create(format!("{dir}/{i:03}")).unwrap()))
            .collect();
        Self { dir: dir.to_string(), files }
    }
    fn push_board(&mut self, b: &ChessBoard, canon: u64) {
        self.files[(canon >> 56) as usize].write_all(as_bytes(std::slice::from_ref(b))).unwrap();
    }
    fn finish_shuffle(mut self, dst_bf: &str, seed: u64) -> usize {
        for f in &mut self.files {
            f.flush().unwrap();
        }
        drop(self.files);
        let mut out = BufWriter::with_capacity(1 << 24, File::create(dst_bf).unwrap());
        let mut total = 0usize;
        for b in 0..BUCKETS {
            let p = format!("{}/{b:03}", self.dir);
            let mut v = Vec::new();
            read_bf_stream(&p, |cb| v.push(cb));
            let mut rng = ChaCha8Rng::seed_from_u64(seed + b as u64);
            v.shuffle(&mut rng);
            total += v.len();
            out.write_all(as_bytes(&v)).unwrap();
        }
        out.flush().unwrap();
        std::fs::remove_dir_all(&self.dir).unwrap();
        assert_eq!(std::fs::metadata(dst_bf).unwrap().len(), total as u64 * 32);
        total
    }
}

fn build_base(a: &[String]) {
    let (train_bf, excl_path, out_dir) = (&a[0], &a[1], &a[2]);
    std::fs::create_dir_all(out_dir).unwrap();
    let excl = load_excl(excl_path);
    let mut w = BufWriter::with_capacity(1 << 24, File::create(format!("{out_dir}/train.bf")).unwrap());
    let (mut kept, mut dropped) = (0usize, 0usize);
    let mut cls_counts: BTreeMap<&'static str, usize> = BTreeMap::new();
    for (name, _) in WDL_SP_LE7_COUNTS {
        cls_counts.insert(*name, 0);
    }
    read_bf_stream(train_bf, |cb| {
        let (_, ca) = keys(&cb);
        if is_excl(&excl, ca) {
            dropped += 1;
            return;
        }
        if let Some(c) = le7_class(&board_to_pos(&cb)) {
            *cls_counts.entry(c).or_default() += 1;
        }
        w.write_all(as_bytes(std::slice::from_ref(&cb))).unwrap();
        kept += 1;
    });
    w.flush().unwrap();
    let mut cw = BufWriter::new(File::create(format!("{out_dir}/le7-counts.tsv")).unwrap());
    writeln!(cw, "total_records\t{kept}").unwrap();
    writeln!(cw, "dropped_by_excl\t{dropped}").unwrap();
    let mut le7_sum = 0usize;
    for (k, v) in &cls_counts {
        writeln!(cw, "{k}\t{v}").unwrap();
        le7_sum += *v;
    }
    writeln!(cw, "le7_total\t{le7_sum}").unwrap();
    cw.flush().unwrap();
    println!("build-base: kept={kept} dropped={dropped} le7_total={le7_sum} ({:.4}%)", 100.0 * le7_sum as f64 / kept as f64);
}

fn permute(a: &[String]) {
    let (src_bf, dst_bf, seed) = (&a[0], &a[1], a[2].parse::<u64>().unwrap());
    let tmp = format!("{dst_bf}.buckets");
    let mut bw = BucketWriter::new(&tmp);
    read_bf_stream(src_bf, |cb| {
        let (_, ca) = keys(&cb);
        bw.push_board(&cb, ca);
    });
    let n = bw.finish_shuffle(dst_bf, seed);
    println!("permute: src={src_bf} dst={dst_bf} seed={seed} records={n}");
}

/// Fixed-point exact quota solver with zero overshoot on any named class.
/// Returns (p_base, extras_by_class).
fn solve_te_quotas(r: usize, tr_counts: &BTreeMap<String, usize>) -> (f64, BTreeMap<String, usize>) {
    let sp_map: HashMap<&str, f64> = WDL_SP_LE7_COUNTS.iter().map(|(k, v)| (*k, *v as f64 / WDL_SP_TOTAL)).collect();
    let mut p_base = 1.0f64;
    let mut extras: BTreeMap<String, usize> = BTreeMap::new();
    for _ in 0..20 {
        extras.clear();
        let mut sum_e = 0usize;
        for (cls, &sp_share) in &sp_map {
            let uniq = *tr_counts.get(*cls).unwrap_or(&0);
            if uniq == 0 || sp_share <= 0.0 {
                continue;
            }
            let target = (r as f64 * sp_share).round() as usize;
            let capped_target = if *cls == "KQK" { target.min(uniq * KQK_REPEAT_CAP) } else { target };
            let base_c = (p_base * uniq as f64).round() as usize;
            let e = capped_target.saturating_sub(base_c);
            if e > 0 {
                extras.insert((*cls).to_string(), e);
                sum_e += e;
            }
        }
        let next_p = (r - sum_e) as f64 / r as f64;
        if (next_p - p_base).abs() < 1e-12 {
            p_base = next_p;
            break;
        }
        p_base = next_p;
    }
    (p_base, extras)
}

fn build_te(a: &[String]) {
    let (base_bf, counts_tsv, excl_path, out_dir, seed) = (&a[0], &a[1], &a[2], &a[3], a[4].parse::<u64>().unwrap());
    std::fs::create_dir_all(out_dir).unwrap();
    let excl = load_excl(excl_path);
    let mut r = 0usize;
    let mut tr_counts: BTreeMap<String, usize> = BTreeMap::new();
    for line in BufReader::new(File::open(counts_tsv).unwrap()).lines() {
        let l = line.unwrap();
        let mut it = l.split('\t');
        let k = it.next().unwrap();
        let v: usize = it.next().unwrap().parse().unwrap();
        if k == "total_records" {
            r = v;
        } else if k != "dropped_by_excl" && k != "le7_total" {
            tr_counts.insert(k.to_string(), v);
        }
    }
    let (p_base, extras) = solve_te_quotas(r, &tr_counts);
    let sum_e: usize = extras.values().sum();
    let want_base = r - sum_e;
    let sp_map: HashMap<&str, f64> = WDL_SP_LE7_COUNTS.iter().map(|(k, v)| (*k, *v as f64 / WDL_SP_TOTAL)).collect();

    println!("build-te: R={r} sum_extra={sum_e} fE={:.4}% p_base={p_base:.6} want_base={want_base}", 100.0 * sum_e as f64 / r as f64);

    // Collect deficit class pools in RAM (small!) and compute exact base threshold via hash sort of base keys?
    // Even simpler and exact: deterministic priority selection over all R base records using a 1-pass exact cutoff on u64 histogram or storing base priority array (2.0 GB).
    let mut pools: HashMap<String, Vec<ChessBoard>> = extras.keys().map(|k| (k.clone(), Vec::new())).collect();
    let mut priorities: Vec<u64> = Vec::with_capacity(r);
    read_bf_stream(base_bf, |cb| {
        let (ex, _) = keys(&cb);
        priorities.push(mix(ex ^ seed));
        if let Some(c) = le7_class(&board_to_pos(&cb)) {
            if let Some(v) = pools.get_mut(c) {
                v.push(cb);
            }
        }
    });
    assert_eq!(priorities.len(), r);
    priorities.sort_unstable();
    let cutoff = priorities[want_base - 1];
    drop(priorities);

    let tmp = format!("{out_dir}/buckets.tmp");
    let mut bw = BucketWriter::new(&tmp);
    let mut written_base = 0usize;
    let mut ties = Vec::new();
    let mut base_cls_real: BTreeMap<String, usize> = BTreeMap::new();
    read_bf_stream(base_bf, |cb| {
        let (ex, ca) = keys(&cb);
        let h = mix(ex ^ seed);
        if h < cutoff {
            bw.push_board(&cb, ca);
            written_base += 1;
            if let Some(c) = le7_class(&board_to_pos(&cb)) {
                *base_cls_real.entry(c.to_string()).or_default() += 1;
            }
        } else if h == cutoff {
            ties.push((cb, ca));
        }
    });
    for (cb, ca) in ties {
        if written_base >= want_base {
            break;
        }
        bw.push_board(&cb, ca);
        written_base += 1;
        if let Some(c) = le7_class(&board_to_pos(&cb)) {
            *base_cls_real.entry(c.to_string()).or_default() += 1;
        }
    }
    assert_eq!(written_base, want_base);

    // Draw exact extra counts from each deficit class using shuffled round-robin passes (repeat diff <= 1)
    let mut written_extra = 0usize;
    let mut rng = ChaCha8Rng::seed_from_u64(seed.wrapping_add(999));
    let mut report = BufWriter::new(File::create(format!("{out_dir}/te-report.tsv")).unwrap());
    writeln!(report, "class\tunique\twdl_sp_share\tbase_realized\textra\ttotal_realized\trealized_share\trepeat_ratio").unwrap();
    for (cls, _) in WDL_SP_LE7_COUNTS {
        let uniq = *tr_counts.get(*cls).unwrap_or(&0);
        let b_cnt = *base_cls_real.get(*cls).unwrap_or(&0);
        let want_e = *extras.get(*cls).unwrap_or(&0);
        if want_e > 0 {
            let v = pools.get_mut(*cls).unwrap();
            assert_eq!(v.len(), uniq);
            let mut left = want_e;
            while left > 0 {
                v.shuffle(&mut rng);
                let take = left.min(v.len());
                for cb in &v[..take] {
                    let (_, ca) = keys(cb);
                    assert!(!is_excl(&excl, ca));
                    bw.push_board(cb, ca);
                }
                left -= take;
                written_extra += take;
            }
        }
        let tot = b_cnt + want_e;
        let rep = if uniq > 0 { tot as f64 / uniq as f64 } else { 0.0 };
        writeln!(report, "{cls}\t{uniq}\t{:.6}\t{b_cnt}\t{want_e}\t{tot}\t{:.6}\t{rep:.3}", sp_map[cls], tot as f64 / r as f64).unwrap();
        println!("  [TE] {cls:25} uniq={uniq:>9} sp={:.4}% base={b_cnt:>9} extra={want_e:>9} tot={tot:>9} ({:.4}%) rep={rep:.2}x", 100.0 * sp_map[cls], 100.0 * tot as f64 / r as f64);
    }
    report.flush().unwrap();
    assert_eq!(written_extra, sum_e);
    let final_n = bw.finish_shuffle(&format!("{out_dir}/train.bf"), seed);
    assert_eq!(final_n, r);
    println!("build-te DONE: {out_dir}/train.bf records={final_n}");
}

#[derive(Default, Clone)]
struct Group {
    fen: String,
    line: String,
    depth: i64,
    knodes: i64,
    cp: Option<i64>,
    mate: Option<i64>,
}
impl Group {
    fn join(&mut self, o: Group) {
        if (o.depth, o.knodes) > (self.depth, self.knodes) {
            *self = o;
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
    panic!("unexpected int col {:?}", col.data_type());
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

fn emit_pool(g: &Group, excl: &[u64], tm_out: &mut [Vec<PoolRec>], tu_out: &mut [Vec<PoolRec>]) {
    let Some(p) = parse_fen(&g.fen) else { return };
    let side = usize::from(p.black);
    if in_check(&p, 1 - side) {
        return;
    }
    let checked = in_check(&p, side);
    let best_cls = classify(&p, g.line.split(' ').next().unwrap_or(""));
    let is_mate = g.mate.is_some();
    let is_cp_ok = g.cp.is_some_and(|x| x.abs() <= MAX_CP);

    // Check mate_only: mate set, cp none, not in check, quiet best move
    if is_mate && g.cp.is_none() && !checked && best_cls == Best::Quiet {
        let wcp = mate_to_white_cp(g.mate.unwrap());
        let board = record(&p, wcp);
        let (exact, canon) = keys(&board);
        if !is_excl(excl, canon) {
            tm_out[(canon >> 56) as usize].push(PoolRec {
                board,
                exact,
                depth: g.depth.max(0) as u32,
                knodes: g.knodes.clamp(0, u32::MAX.into()) as u32,
                tag: 1,
                _pad: [0; 7],
            });
        }
        return;
    }

    // Check HU (non-mate cp within MAX_CP, matching prep.rs sequential order for capture/in_check/promo)
    if !is_mate && is_cp_ok {
        let tag = if checked {
            3u8 // in_check_cp
        } else {
            match best_cls {
                Best::Capture => 2u8,   // capture_seq
                Best::Promotion => 4u8, // promo_seq
                _ => 0u8,
            }
        };
        if tag != 0 {
            let board = record(&p, g.cp.unwrap() as i16);
            let (exact, canon) = keys(&board);
            if !is_excl(excl, canon) {
                tu_out[(canon >> 56) as usize].push(PoolRec {
                    board,
                    exact,
                    depth: g.depth.max(0) as u32,
                    knodes: g.knodes.clamp(0, u32::MAX.into()) as u32,
                    tag,
                    _pad: [0; 7],
                });
            }
        }
    }
}

fn scan_for_pools(
    path: &str,
    excl: &[u64],
    tm_files: &[Mutex<BufWriter<File>>],
    tu_files: &[Mutex<BufWriter<File>>],
) -> (Group, Group) {
    let reader = ParquetRecordBatchReaderBuilder::try_new(File::open(path).unwrap())
        .unwrap()
        .with_batch_size(65536)
        .build()
        .unwrap();
    let mut tm_out: Vec<Vec<PoolRec>> = vec![Vec::new(); BUCKETS];
    let mut tu_out: Vec<Vec<PoolRec>> = vec![Vec::new(); BUCKETS];
    let (mut g, mut head) = (Group::default(), None);
    for batch in reader {
        let b: RecordBatch = batch.unwrap();
        let c = |n: &str| b.column_by_name(n).unwrap().as_ref();
        let (fen, line, depth, knodes, cp, mate) = (c("fen"), c("line"), c("depth"), c("knodes"), c("cp"), c("mate"));
        for i in 0..b.num_rows() {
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
                        emit_pool(&g, excl, &mut tm_out, &mut tu_out);
                    }
                }
                g = Group { fen: f.to_string(), depth: -1, ..Default::default() };
            }
            if (d, k) > (g.depth, g.knodes) {
                g = Group { fen: std::mem::take(&mut g.fen), line: ln.to_string(), depth: d, knodes: k, cp: cpi, mate: mi };
            }
        }
        for (v, f) in tm_out.iter_mut().zip(tm_files) {
            if v.len() > 2048 {
                f.lock().unwrap().write_all(as_bytes(v)).unwrap();
                v.clear();
            }
        }
        for (v, f) in tu_out.iter_mut().zip(tu_files) {
            if v.len() > 4096 {
                f.lock().unwrap().write_all(as_bytes(v)).unwrap();
                v.clear();
            }
        }
    }
    tm_out.iter().zip(tm_files).for_each(|(v, f)| f.lock().unwrap().write_all(as_bytes(v)).unwrap());
    tu_out.iter().zip(tu_files).for_each(|(v, f)| f.lock().unwrap().write_all(as_bytes(v)).unwrap());
    (head.unwrap(), g)
}

/// Deduplicate pool buckets on `exact` key (deepest/most-knodes kept), select exact `want` records
/// uniformly by deterministic `mix(exact ^ seed)`, mix with `r - want` uniformly selected `base_bf` records,
/// and write 256-bucket ChaCha8-shuffled `out_dir/train.bf`.
fn finalize_mix(
    label: &str,
    pool_dir: &str,
    base_bf: &str,
    r: usize,
    want_pool: usize,
    excl: &[u64],
    out_dir: &str,
    seed: u64,
) {
    std::fs::create_dir_all(out_dir).unwrap();
    // 1. Dedup each pool bucket in-place and collect priority hashes
    let mut pool_prios = Vec::new();
    let mut total_dedup = 0usize;
    let mut tag_counts_all = [0usize; 5];
    for b in 0..BUCKETS {
        let p = format!("{pool_dir}/{b:03}");
        let mut v = load_pool_recs(&p);
        v.sort_unstable_by_key(|x| (x.exact, u32::MAX - x.depth, u32::MAX - x.knodes, x.board.score, x.board.occ));
        v.dedup_by_key(|x| x.exact);
        total_dedup += v.len();
        for x in &v {
            pool_prios.push(mix(x.exact ^ seed.wrapping_add(11)));
            tag_counts_all[usize::from(x.tag)] += 1;
        }
        std::fs::write(&p, as_bytes(&v)).unwrap();
    }
    assert!(total_dedup >= want_pool, "{label}: dedup pool {total_dedup} < want {want_pool}");
    pool_prios.sort_unstable();
    let pool_cut = pool_prios[want_pool - 1];
    drop(pool_prios);

    // 2. Base cutoff for exact `want_base = r - want_pool`
    let want_base = r - want_pool;
    let mut base_prios = Vec::with_capacity(r);
    read_bf_stream(base_bf, |cb| {
        let (ex, _) = keys(&cb);
        base_prios.push(mix(ex ^ seed));
    });
    base_prios.sort_unstable();
    let base_cut = base_prios[want_base - 1];
    drop(base_prios);

    let tmp_mix = format!("{out_dir}/buckets.tmp");
    let mut bw = BucketWriter::new(&tmp_mix);
    let mut kept_base = 0usize;
    let mut base_ties = Vec::new();
    read_bf_stream(base_bf, |cb| {
        let (ex, ca) = keys(&cb);
        let h = mix(ex ^ seed);
        if h < base_cut {
            bw.push_board(&cb, ca);
            kept_base += 1;
        } else if h == base_cut {
            base_ties.push((cb, ca));
        }
    });
    for (cb, ca) in base_ties {
        if kept_base >= want_base {
            break;
        }
        bw.push_board(&cb, ca);
        kept_base += 1;
    }
    assert_eq!(kept_base, want_base);

    let mut kept_pool = 0usize;
    let mut tag_kept = [0usize; 5];
    let mut pool_ties = Vec::new();
    for b in 0..BUCKETS {
        let p = format!("{pool_dir}/{b:03}");
        let v = load_pool_recs(&p);
        for x in v {
            let h = mix(x.exact ^ seed.wrapping_add(11));
            if h < pool_cut {
                let (_, ca) = keys(&x.board);
                assert!(!is_excl(excl, ca));
                bw.push_board(&x.board, ca);
                kept_pool += 1;
                tag_kept[usize::from(x.tag)] += 1;
            } else if h == pool_cut {
                pool_ties.push(x);
            }
        }
    }
    for x in pool_ties {
        if kept_pool >= want_pool {
            break;
        }
        let (_, ca) = keys(&x.board);
        assert!(!is_excl(excl, ca));
        bw.push_board(&x.board, ca);
        kept_pool += 1;
        tag_kept[usize::from(x.tag)] += 1;
    }
    assert_eq!(kept_pool, want_pool);
    let total_out = bw.finish_shuffle(&format!("{out_dir}/train.bf"), seed);
    assert_eq!(total_out, r);
    std::fs::remove_dir_all(pool_dir).unwrap();

    let report = format!(
        "label={label}\ntotal_records={total_out}\nkept_base={kept_base}\nkept_pool={kept_pool}\npool_dedup_available={total_dedup}\nfraction={:.6}\ntag_kept_mate={}\ntag_kept_cap={}\ntag_kept_check={}\ntag_kept_promo={}\ntag_avail_mate={}\ntag_avail_cap={}\ntag_avail_check={}\ntag_avail_promo={}\n",
        kept_pool as f64 / total_out as f64,
        tag_kept[1], tag_kept[2], tag_kept[3], tag_kept[4],
        tag_counts_all[1], tag_counts_all[2], tag_counts_all[3], tag_counts_all[4],
    );
    std::fs::write(format!("{out_dir}/mix-report.txt"), &report).unwrap();
    print!("{report}");
}

fn build_tm_tu(a: &[String]) {
    let (base_bf, excl_path, work_tmp, out_tm, out_tu) = (&a[0], &a[1], &a[2], &a[3], &a[4]);
    let threads: usize = a[5].parse().unwrap();
    let seed: u64 = a[6].parse().unwrap();
    let r = (std::fs::metadata(base_bf).unwrap().len() / 32) as usize;
    let excl = load_excl(excl_path);
    let tm_pool = format!("{work_tmp}/tm_pool");
    let tu_pool = format!("{work_tmp}/tu_pool");
    std::fs::create_dir_all(&tm_pool).unwrap();
    std::fs::create_dir_all(&tu_pool).unwrap();
    let tm_files: Vec<_> = (0..BUCKETS).map(|i| Mutex::new(BufWriter::with_capacity(1 << 16, File::create(format!("{tm_pool}/{i:03}")).unwrap()))).collect();
    let tu_files: Vec<_> = (0..BUCKETS).map(|i| Mutex::new(BufWriter::with_capacity(1 << 16, File::create(format!("{tu_pool}/{i:03}")).unwrap()))).collect();

    let mut paths = a[7..].to_vec();
    paths.sort_by_key(|p| p.rsplit('/').next().unwrap().to_string());
    let todo = Mutex::new(paths.iter().enumerate().rev().collect::<Vec<_>>());
    let edges = Mutex::new(BTreeMap::new());
    std::thread::scope(|sc| {
        for _ in 0..threads {
            sc.spawn(|| {
                while let Some((i, f)) = {
                    let x = todo.lock().unwrap().pop();
                    x
                } {
                    let (h, t) = scan_for_pools(f, &excl, &tm_files, &tu_files);
                    edges.lock().unwrap().insert(i, (h, t));
                    eprintln!("scanned {}", f.rsplit('/').next().unwrap());
                }
            });
        }
    });
    let mut chain: Vec<Group> = Vec::new();
    for g in edges.into_inner().unwrap().into_values().flat_map(|(h, t)| [h, t]) {
        match chain.last_mut() {
            Some(l) if l.fen == g.fen => l.join(g),
            _ => chain.push(g),
        }
    }
    let mut tm_e = vec![Vec::new(); BUCKETS];
    let mut tu_e = vec![Vec::new(); BUCKETS];
    for g in &chain {
        emit_pool(g, &excl, &mut tm_e, &mut tu_e);
    }
    tm_e.iter().zip(&tm_files).for_each(|(v, f)| f.lock().unwrap().write_all(as_bytes(v)).unwrap());
    tu_e.iter().zip(&tu_files).for_each(|(v, f)| f.lock().unwrap().write_all(as_bytes(v)).unwrap());
    tm_files.iter().for_each(|f| f.lock().unwrap().flush().unwrap());
    tu_files.iter().for_each(|f| f.lock().unwrap().flush().unwrap());
    drop(tm_files);
    drop(tu_files);

    let want_m = ((r as u128 * FM_NUM + FM_DEN / 2) / FM_DEN) as usize;
    let want_u = ((r as u128 * FU_NUM + FU_DEN / 2) / FU_DEN) as usize;
    eprintln!("pools extracted; mixing TM (want_m={want_m}) and TU (want_u={want_u}) for R={r}");
    finalize_mix("TM", &tm_pool, base_bf, r, want_m, &excl, out_tm, seed);
    finalize_mix("TU", &tu_pool, base_bf, r, want_u, &excl, out_tu, seed);
}

fn verify_bf(a: &[String]) {
    let (target_bf, excl_path, want_r) = (&a[0], &a[1], a[2].parse::<usize>().unwrap());
    let excl = load_excl(excl_path);
    let mut n = 0usize;
    let mut hits = 0usize;
    let mut le7 = 0usize;
    let mut score_gt3200 = 0usize;
    read_bf_stream(target_bf, |cb| {
        n += 1;
        let (_, ca) = keys(&cb);
        if is_excl(&excl, ca) {
            hits += 1;
        }
        if le7_class(&board_to_pos(&cb)).is_some() {
            le7 += 1;
        }
        if i32::from(cb.score).abs() >= 3200 {
            score_gt3200 += 1;
        }
    });
    println!("verify-bf {target_bf}: records={n} want={want_r} excl_hits={hits} le7={le7} ({:.4}%) |cp|>=3200={score_gt3200} ({:.4}%)",
        100.0 * le7 as f64 / n as f64, 100.0 * score_gt3200 as f64 / n as f64);
    assert!(n == want_r && hits == 0);
}

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    match a.first().map(String::as_str) {
        Some("build-base") => build_base(&a[1..]),
        Some("permute") => permute(&a[1..]),
        Some("build-te") => build_te(&a[1..]),
        Some("build-tm-tu") => build_tm_tu(&a[1..]),
        Some("verify-bf") => verify_bf(&a[1..]),
        _ => panic!("usage: build-base | permute | build-te | build-tm-tu | verify-bf"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn mate_mapping_bounds() {
        assert_eq!(mate_to_white_cp(1), 4000);
        assert_eq!(mate_to_white_cp(5), 3840);
        assert_eq!(mate_to_white_cp(21), 3200);
        assert_eq!(mate_to_white_cp(50), 3200);
        assert_eq!(mate_to_white_cp(-1), -4000);
        assert_eq!(mate_to_white_cp(-5), -3840);
        assert_eq!(mate_to_white_cp(-30), -3200);
    }

    #[test]
    fn le7_disjoint_classes() {
        assert_eq!(le7_class(&parse_fen("8/8/8/4k3/8/8/4P3/4K3 w - - 0 1").unwrap()), Some("KPK"));
        assert_eq!(le7_class(&parse_fen("8/8/8/4k3/8/8/3PP3/4K3 w - - 0 1").unwrap()), Some("KPPK"));
        assert_eq!(le7_class(&parse_fen("8/8/4p3/4k3/8/8/3PP3/4K3 w - - 0 1").unwrap()), Some("pawn_2plus_le7"));
        assert_eq!(le7_class(&parse_fen("8/8/4n3/4k3/8/8/3P4/4KB2 w - - 0 1").unwrap()), Some("minor_only_le7"));
        assert_eq!(le7_class(&parse_fen("8/8/4k3/8/8/8/4PP2/4KB2 w - - 0 1").unwrap()), Some("minor_only_le7"));
        assert_eq!(le7_class(&parse_fen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1").unwrap()), None);
    }

    #[test]
    fn te_quota_solver_no_overshoot_and_kqk_cap() {
        let r = 100_000_000usize;
        let mut tr = BTreeMap::new();
        tr.insert("KQK".to_string(), 100);
        tr.insert("KPK".to_string(), 24_000);
        tr.insert("minor_only_le7".to_string(), 1_000_000);
        tr.insert("other_6_7".to_string(), 2_000_000);
        let (p_base, extras) = solve_te_quotas(r, &tr);
        let sum_e: usize = extras.values().sum();
        assert!((p_base - (r - sum_e) as f64 / r as f64).abs() < 1e-6);
        let kqk_tot = (p_base * 100.0).round() as usize + *extras.get("KQK").unwrap_or(&0);
        assert!(kqk_tot <= 100 * KQK_REPEAT_CAP + 1, "kqk_tot={kqk_tot}");
        let kpk_tot = (p_base * 24_000.0).round() as usize + *extras.get("KPK").unwrap_or(&0);
        assert!((kpk_tot as i64 - 208_000).abs() <= 2, "kpk_tot={kpk_tot}");
    }
}

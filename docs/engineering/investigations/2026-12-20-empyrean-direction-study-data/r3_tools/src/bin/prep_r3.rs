//! Deterministic R3 dataset & validation helper for the Empyrean direction study.
//! Reuses vexnet read-only. Never modifies Empyrean I or R2 files.
//!
//! Subcommands:
//!   index-bf-canon BF_PATH OUT_U64
//!   merge-u64 OUT_U64 INPUT_U64...
//!   extract-puzzles-r3 OUT_TSV PARQUET...
//!   build-r3-mixes BASE_BF EXCL_U64 WORK_TMP OUT_ROOT THREADS SEED PARQUET...
//!   verify-bf TARGET_BF EXCL_U64 EXPECTED_RECORDS
//!   union-le7-canon OUT_U64 BF_PATH...

use arrow_array::{
    Array, Int8Array, Int16Array, Int32Array, Int64Array, ListArray, RecordBatch, StringArray,
    UInt8Array, UInt16Array, UInt32Array, cast::AsArray,
};
use bulletformat::ChessBoard;
use parquet::arrow::arrow_reader::ParquetRecordBatchReaderBuilder;
use rand::{SeedableRng, seq::SliceRandom};
use rand_chacha::ChaCha8Rng;
use std::{
    collections::{BTreeMap, HashSet},
    fs::File,
    io::{BufReader, BufWriter, Read, Write},
    sync::Mutex,
};
use vexnet::{Best, classify, in_check, keys, material, mix, parse_fen, record};

const BUCKETS: usize = 256;
const MAX_CP: i64 = 10_000;
const SOFT_MATE_CP: i16 = 1600;
const FM_HARD_NUM: u128 = 32_530_327;
const FM_HARD_DEN: u128 = 256_894_897 + 32_530_327; // 11.2396% (matches R2 TM)
const CAP22_WANT: usize = 56_970_396; // matches R2 TU's exact capture_seq count (22.4475%)

#[repr(C)]
#[derive(Clone, Copy)]
struct PoolRec {
    board: ChessBoard,
    exact: u64,
    depth: u32,
    knodes: u32,
    tag: u8, // 1=mate_only, 2=capture_seq
    _pad: [u8; 7],
}

fn as_bytes<T: Copy>(v: &[T]) -> &[u8] {
    unsafe { std::slice::from_raw_parts(v.as_ptr().cast(), std::mem::size_of_val(v)) }
}

fn load_sorted_u64(path: &str) -> Vec<u64> {
    let mut f = File::open(path).unwrap();
    let len = f.metadata().unwrap().len() as usize;
    assert_eq!(len % 8, 0, "{path}: len not multiple of 8");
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
    assert!(out.windows(2).all(|w| w[0] <= w[1]), "{path}: not sorted");
    out
}

fn write_sorted_u64(path: &str, v: &mut Vec<u64>) {
    v.sort_unstable();
    v.dedup();
    let mut w = BufWriter::with_capacity(1 << 22, File::create(path).unwrap());
    for chunk in v.chunks(65536) {
        let mut buf = Vec::with_capacity(chunk.len() * 8);
        for &x in chunk {
            buf.extend_from_slice(&x.to_le_bytes());
        }
        w.write_all(&buf).unwrap();
    }
    w.flush().unwrap();
}

fn contains_u64(sorted: &[u64], key: u64) -> bool {
    sorted.binary_search(&key).is_ok()
}

fn mate_to_white_cp_hard(white_mate: i64) -> i16 {
    if white_mate == 0 {
        return 0;
    }
    let mag = (4000 - 40 * (white_mate.abs() - 1).min(20)).max(3200);
    (if white_mate > 0 { mag } else { -mag }) as i16
}

/// Converts a mover-relative hard mate ChessBoard score into flat +/- SOFT_MATE_CP preserving sign.
fn soften_mate_board(mut b: ChessBoard) -> ChessBoard {
    assert_ne!(b.score, 0, "mate board cannot have 0 score");
    b.score = if b.score > 0 { SOFT_MATE_CP } else { -SOFT_MATE_CP };
    b
}

fn read_bf_stream(path: &str, mut f: impl FnMut(ChessBoard)) {
    let len = std::fs::metadata(path).unwrap().len() as usize;
    assert_eq!(len % 32, 0, "{path}: not multiple of 32");
    let mut r = BufReader::with_capacity(1 << 23, File::open(path).unwrap());
    let mut buf = vec![0u8; 32 * 4096];
    loop {
        let k = r.read(&mut buf).unwrap();
        if k == 0 {
            break;
        }
        assert_eq!(k % 32, 0);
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
    assert_eq!(len % sz, 0, "{path}: partial PoolRec");
    let n = len / sz;
    let mut v: Vec<PoolRec> = Vec::with_capacity(n);
    unsafe {
        f.read_exact(std::slice::from_raw_parts_mut(v.as_mut_ptr().cast(), n * sz)).unwrap();
        v.set_len(n);
    }
    v
}

fn index_bf_canon(a: &[String]) {
    let (bf_path, out_u64) = (&a[0], &a[1]);
    let mut v = Vec::new();
    read_bf_stream(bf_path, |cb| v.push(keys(&cb).1));
    let n = v.len();
    write_sorted_u64(out_u64, &mut v);
    println!("index-bf-canon {bf_path}: rows={n} unique_canon={}", v.len());
}

fn merge_u64(a: &[String]) {
    let out_u64 = &a[0];
    let mut all = Vec::new();
    for p in &a[1..] {
        let mut f = File::open(p).unwrap();
        let len = f.metadata().unwrap().len() as usize;
        assert_eq!(len % 8, 0, "{p}: not multiple of 8");
        let mut buf = vec![0u8; 8 * 65536];
        loop {
            let k = f.read(&mut buf).unwrap();
            if k == 0 {
                break;
            }
            for c in buf[..k].chunks_exact(8) {
                all.push(u64::from_le_bytes(c.try_into().unwrap()));
            }
        }
    }
    let raw = all.len();
    write_sorted_u64(out_u64, &mut all);
    println!("merge-u64 {out_u64}: inputs={} raw={raw} unique={}", a.len() - 1, all.len());
}

fn union_le7_canon(a: &[String]) {
    let out_u64 = &a[0];
    let mut all = Vec::new();
    for p in &a[1..] {
        let mut cnt = 0usize;
        read_bf_stream(p, |cb| {
            if cb.occ.count_ones() <= 7 {
                all.push(keys(&cb).1);
                cnt += 1;
            }
        });
        eprintln!("union-le7-canon scanned {p}: le7_rows={cnt}");
    }
    write_sorted_u64(out_u64, &mut all);
    println!("union-le7-canon {out_u64}: unique_le7_canon={}", all.len());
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

/// Extract Lichess/chess-puzzles candidates from buckets 2 (V3-mates), 3 (V3-defence tac),
/// and 4 (V3-general non-mate pre-blunder FENs). Uses exact same FNV-1a + vexnet::mix % 20 as R2.
fn extract_puzzles_r3(a: &[String]) {
    let out_tsv = &a[0];
    let mut w = BufWriter::with_capacity(1 << 20, File::create(out_tsv).unwrap());
    writeln!(w, "bucket\tpuzzle_id\tgame_id\tfen\tmoves\trating\tthemes").unwrap();
    let fnv_bucket = |gid: &str| -> u8 {
        let h = gid
            .bytes()
            .fold(0xcbf2_9ce4_8422_2325u64, |acc, b| (acc ^ u64::from(b)).wrapping_mul(0x0100_0000_01b3));
        (mix(h) % 20) as u8
    };
    let tac_themes = ["advantage", "crushing", "hangingPiece", "fork", "pin", "skewer", "trappedPiece", "sacrifice"];
    let mut total_rows = 0u64;
    let mut b2_kept = [0usize; 6];
    let mut b3_kept = 0usize;
    let mut b4_kept = 0usize;
    let mut b2_seen = HashSet::<String>::new();
    let mut b3_seen = HashSet::<String>::new();
    let mut b4_seen = HashSet::<String>::new();

    for path in &a[1..] {
        let reader = ParquetRecordBatchReaderBuilder::try_new(File::open(path).unwrap())
            .unwrap()
            .with_batch_size(65536)
            .build()
            .unwrap();
        for batch in reader {
            let b: RecordBatch = batch.unwrap();
            let c = |n: &str| b.column_by_name(n).unwrap().as_ref();
            let (pid, gid, fen, moves, rating, themes) =
                (c("PuzzleId"), c("GameId"), c("FEN"), c("Moves"), c("Rating"), c("Themes"));
            let th_list = themes.as_any().downcast_ref::<ListArray>().expect("Themes ListArray");
            let th_vals = th_list.values();
            let offsets = th_list.value_offsets();
            for i in 0..b.num_rows() {
                total_rows += 1;
                let g_raw = text_col(gid, i).unwrap_or("");
                let g = g_raw.split('#').next().unwrap_or(g_raw).split('/').next().unwrap_or(g_raw);
                let bk = fnv_bucket(g);
                if bk < 2 || bk > 5 {
                    continue;
                }
                let s0 = offsets[i] as usize;
                let s1 = offsets[i + 1] as usize;
                let mut ths = Vec::with_capacity(s1 - s0);
                let mut is_mate = false;
                let mut mate_d = 0usize;
                let mut is_tac = false;
                for j in s0..s1 {
                    let t = text_col(th_vals.as_ref(), j).unwrap_or("");
                    if t.starts_with("mate") {
                        is_mate = true;
                        match t {
                            "mateIn2" => mate_d = 2,
                            "mateIn3" => mate_d = 3,
                            "mateIn4" => mate_d = 4,
                            "mateIn5" => mate_d = 5,
                            _ => {}
                        }
                    }
                    if tac_themes.contains(&t) {
                        is_tac = true;
                    }
                    ths.push(t);
                }
                let mv = text_col(moves, i).unwrap_or("");
                let fn_s = text_col(fen, i).unwrap_or("");
                let rt = int_col(rating, i).unwrap_or(0);
                let id_s = text_col(pid, i).unwrap_or("");
                if (bk == 2 && (2..=5).contains(&mate_d)) || (bk == 5 && mate_d == 5) {
                    if b2_kept[mate_d] < 4000 && b2_seen.insert(g.to_string()) {
                        writeln!(w, "{bk}\t{id_s}\t{g}\t{fn_s}\t{mv}\t{rt}\t{}", ths.join(",")).unwrap();
                        b2_kept[mate_d] += 1;
                    }
                } else if bk == 3 && !is_mate && is_tac {
                    if b3_kept < 10_000 && b3_seen.insert(g.to_string()) {
                        writeln!(w, "3\t{id_s}\t{g}\t{fn_s}\t{mv}\t{rt}\t{}", ths.join(",")).unwrap();
                        b3_kept += 1;
                    }
                } else if bk == 4 && !is_mate {
                    if b4_kept < 25_000 && b4_seen.insert(g.to_string()) {
                        writeln!(w, "4\t{id_s}\t{g}\t{fn_s}\t{mv}\t{rt}\t{}", ths.join(",")).unwrap();
                        b4_kept += 1;
                    }
                }
            }
        }
        eprintln!("extract-puzzles-r3 scanned {path}: rows={total_rows} b2={b2_kept:?} b3={b3_kept} b4={b4_kept}");
    }
    w.flush().unwrap();
    println!("extract-puzzles-r3 DONE: rows={total_rows} b2={b2_kept:?} b3={b3_kept} b4={b4_kept}");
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

fn emit_pool(g: &Group, excl: &[u64], mate_out: &mut [Vec<PoolRec>], cap_out: &mut [Vec<PoolRec>]) {
    let Some(p) = parse_fen(&g.fen) else { return };
    let side = usize::from(p.black);
    if in_check(&p, 1 - side) {
        return;
    }
    let checked = in_check(&p, side);
    let best_cls = classify(&p, g.line.split(' ').next().unwrap_or(""));
    let is_mate = g.mate.is_some();
    let is_cp_ok = g.cp.is_some_and(|x| x.abs() <= MAX_CP);

    // Pure mate_only: mate set, cp none, not in check, quiet best move
    if is_mate && g.cp.is_none() && !checked && best_cls == Best::Quiet {
        let wcp = mate_to_white_cp_hard(g.mate.unwrap());
        let board = record(&p, wcp);
        let (exact, canon) = keys(&board);
        if !contains_u64(excl, canon) {
            mate_out[(canon >> 56) as usize].push(PoolRec {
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

    // Pure capture_seq: non-mate cp within MAX_CP, not in check, best move is capture (NO in_check, NO promo)
    if !is_mate && is_cp_ok && !checked && best_cls == Best::Capture {
        let board = record(&p, g.cp.unwrap() as i16);
        let (exact, canon) = keys(&board);
        if !contains_u64(excl, canon) {
            cap_out[(canon >> 56) as usize].push(PoolRec {
                board,
                exact,
                depth: g.depth.max(0) as u32,
                knodes: g.knodes.clamp(0, u32::MAX.into()) as u32,
                tag: 2,
                _pad: [0; 7],
            });
        }
    }
}

fn scan_for_pools(
    path: &str,
    excl: &[u64],
    mate_files: &[Mutex<BufWriter<File>>],
    cap_files: &[Mutex<BufWriter<File>>],
) -> (Group, Group) {
    let reader = ParquetRecordBatchReaderBuilder::try_new(File::open(path).unwrap())
        .unwrap()
        .with_batch_size(65536)
        .build()
        .unwrap();
    let mut mate_out: Vec<Vec<PoolRec>> = vec![Vec::new(); BUCKETS];
    let mut cap_out: Vec<Vec<PoolRec>> = vec![Vec::new(); BUCKETS];
    let (mut g, mut head) = (Group::default(), None);
    for batch in reader {
        let b: RecordBatch = batch.unwrap();
        let c = |n: &str| b.column_by_name(n).unwrap().as_ref();
        let (fen, line, depth, knodes, cp, mate) =
            (c("fen"), c("line"), c("depth"), c("knodes"), c("cp"), c("mate"));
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
                        emit_pool(&g, excl, &mut mate_out, &mut cap_out);
                    }
                }
                g = Group { fen: f.to_string(), depth: -1, ..Default::default() };
            }
            if (d, k) > (g.depth, g.knodes) {
                g = Group { fen: std::mem::take(&mut g.fen), line: ln.to_string(), depth: d, knodes: k, cp: cpi, mate: mi };
            }
        }
        for (v, f) in mate_out.iter_mut().zip(mate_files) {
            if v.len() > 2048 {
                f.lock().unwrap().write_all(as_bytes(v)).unwrap();
                v.clear();
            }
        }
        for (v, f) in cap_out.iter_mut().zip(cap_files) {
            if v.len() > 4096 {
                f.lock().unwrap().write_all(as_bytes(v)).unwrap();
                v.clear();
            }
        }
    }
    mate_out.iter().zip(mate_files).for_each(|(v, f)| f.lock().unwrap().write_all(as_bytes(v)).unwrap());
    cap_out.iter().zip(cap_files).for_each(|(v, f)| f.lock().unwrap().write_all(as_bytes(v)).unwrap());
    (head.unwrap(), g)
}

/// Dedup pool buckets internally on `exact` key AND remove any record whose `exact` key exists in `base_exact_sorted`.
/// Also counts canonical collisions against `base_canon_sorted` for disclosure.
fn dedup_pool_against_base(pool_dir: &str, base_exact: &[u64], base_canon: &[u64]) -> (usize, usize, usize) {
    let mut avail = 0usize;
    let mut dropped_exact = 0usize;
    let mut hit_canon_not_exact = 0usize;
    for b in 0..BUCKETS {
        let p = format!("{pool_dir}/{b:03}");
        let mut v = load_pool_recs(&p);
        v.sort_unstable_by_key(|x| (x.exact, u32::MAX - x.depth, u32::MAX - x.knodes, x.board.score, x.board.occ));
        v.dedup_by_key(|x| x.exact);
        let mut keep = Vec::with_capacity(v.len());
        for x in v {
            if contains_u64(base_exact, x.exact) {
                dropped_exact += 1;
                continue;
            }
            if contains_u64(base_canon, keys(&x.board).1) {
                hit_canon_not_exact += 1;
            }
            keep.push(x);
        }
        avail += keep.len();
        std::fs::write(&p, as_bytes(&keep)).unwrap();
    }
    (avail, dropped_exact, hit_canon_not_exact)
}

fn finalize_one_mix(
    label: &str,
    pool_dir: &str,
    base_bf: &str,
    r: usize,
    want_pool: usize,
    excl: &[u64],
    soft_mate: bool,
    out_dir: &str,
    seed: u64,
    dropped_exact_vs_base: usize,
    canon_twin_vs_base: usize,
) {
    std::fs::create_dir_all(out_dir).unwrap();
    let mut pool_prios = Vec::new();
    let mut total_avail = 0usize;
    for b in 0..BUCKETS {
        let p = format!("{pool_dir}/{b:03}");
        for x in load_pool_recs(&p) {
            pool_prios.push(mix(x.exact ^ seed.wrapping_add(11)));
            total_avail += 1;
        }
    }
    assert!(total_avail >= want_pool, "{label}: avail {total_avail} < want {want_pool}");
    pool_prios.sort_unstable();
    let pool_cut = pool_prios[want_pool - 1];
    drop(pool_prios);

    let want_base = r - want_pool;
    let mut base_prios = Vec::with_capacity(r);
    read_bf_stream(base_bf, |cb| base_prios.push(mix(keys(&cb).0 ^ seed)));
    base_prios.sort_unstable();
    let base_cut = base_prios[want_base - 1];
    drop(base_prios);

    let tmp_mix = format!("{out_dir}/buckets.tmp");
    let mut bw = BucketWriter::new(&tmp_mix);
    let mut kept_base = 0usize;
    let mut base_ties = Vec::new();
    let mut le7_base = 0usize;
    let mut ge3200_base = 0usize;
    let mut abs_mat_sum = 0f64;
    read_bf_stream(base_bf, |cb| {
        let (ex, ca) = keys(&cb);
        let h = mix(ex ^ seed);
        if h < base_cut {
            bw.push_board(&cb, ca);
            kept_base += 1;
            if cb.occ.count_ones() <= 7 { le7_base += 1; }
            if i32::from(cb.score).abs() >= 3200 { ge3200_base += 1; }
            abs_mat_sum += f64::from(material(&cb).abs());
        } else if h == base_cut {
            base_ties.push((cb, ca));
        }
    });
    for (cb, ca) in base_ties {
        if kept_base >= want_base { break; }
        bw.push_board(&cb, ca);
        kept_base += 1;
        if cb.occ.count_ones() <= 7 { le7_base += 1; }
        if i32::from(cb.score).abs() >= 3200 { ge3200_base += 1; }
        abs_mat_sum += f64::from(material(&cb).abs());
    }
    assert_eq!(kept_base, want_base);

    let mut kept_pool = 0usize;
    let mut pool_ties = Vec::new();
    let mut le7_pool = 0usize;
    let mut ge3200_pool = 0usize;
    for b in 0..BUCKETS {
        let p = format!("{pool_dir}/{b:03}");
        for x in load_pool_recs(&p) {
            let h = mix(x.exact ^ seed.wrapping_add(11));
            if h < pool_cut {
                let b_out = if soft_mate { soften_mate_board(x.board) } else { x.board };
                let (_, ca) = keys(&b_out);
                assert!(!contains_u64(excl, ca));
                bw.push_board(&b_out, ca);
                kept_pool += 1;
                if b_out.occ.count_ones() <= 7 { le7_pool += 1; }
                if i32::from(b_out.score).abs() >= 3200 { ge3200_pool += 1; }
                abs_mat_sum += f64::from(material(&b_out).abs());
            } else if h == pool_cut {
                pool_ties.push(x);
            }
        }
    }
    for x in pool_ties {
        if kept_pool >= want_pool { break; }
        let b_out = if soft_mate { soften_mate_board(x.board) } else { x.board };
        let (_, ca) = keys(&b_out);
        assert!(!contains_u64(excl, ca));
        bw.push_board(&b_out, ca);
        kept_pool += 1;
        if b_out.occ.count_ones() <= 7 { le7_pool += 1; }
        if i32::from(b_out.score).abs() >= 3200 { ge3200_pool += 1; }
        abs_mat_sum += f64::from(material(&b_out).abs());
    }
    assert_eq!(kept_pool, want_pool);
    let total_out = bw.finish_shuffle(&format!("{out_dir}/train.bf"), seed);
    assert_eq!(total_out, r);

    let report = format!(
        "label={label}\ntotal_records={total_out}\nkept_base={kept_base}\nkept_pool={kept_pool}\npool_dedup_avail_clean={total_avail}\ndropped_exact_vs_base={dropped_exact_vs_base}\ncanon_twin_vs_base_kept={canon_twin_vs_base}\nfraction={:.6}\nsoft_mate={soft_mate}\nle7_count={} ({:.4}%)\nge3200_count={} ({:.4}%)\nmean_abs_material={:.4}\n",
        kept_pool as f64 / total_out as f64,
        le7_base + le7_pool, 100.0 * (le7_base + le7_pool) as f64 / total_out as f64,
        ge3200_base + ge3200_pool, 100.0 * (ge3200_base + ge3200_pool) as f64 / total_out as f64,
        abs_mat_sum / total_out as f64,
    );
    std::fs::write(format!("{out_dir}/mix-report.txt"), &report).unwrap();
    print!("{report}");
}

fn build_r3_mixes(a: &[String]) {
    let (base_bf, excl_path, work_tmp, out_root) = (&a[0], &a[1], &a[2], &a[3]);
    let threads: usize = a[4].parse().unwrap();
    let seed: u64 = a[5].parse().unwrap();
    let r = (std::fs::metadata(base_bf).unwrap().len() / 32) as usize;
    let excl = load_sorted_u64(excl_path);

    let mate_pool = format!("{work_tmp}/mate_only_pool");
    let cap_pool = format!("{work_tmp}/capture_only_pool");
    std::fs::create_dir_all(&mate_pool).unwrap();
    std::fs::create_dir_all(&cap_pool).unwrap();
    let mate_files: Vec<_> = (0..BUCKETS).map(|i| Mutex::new(BufWriter::with_capacity(1 << 16, File::create(format!("{mate_pool}/{i:03}")).unwrap()))).collect();
    let cap_files: Vec<_> = (0..BUCKETS).map(|i| Mutex::new(BufWriter::with_capacity(1 << 16, File::create(format!("{cap_pool}/{i:03}")).unwrap()))).collect();

    let mut paths = a[6..].to_vec();
    paths.sort_by_key(|p| p.rsplit('/').next().unwrap().to_string());
    let todo = Mutex::new(paths.iter().enumerate().rev().collect::<Vec<_>>());
    let edges = Mutex::new(BTreeMap::new());
    std::thread::scope(|sc| {
        for _ in 0..threads {
            sc.spawn(|| {
                while let Some((i, f)) = { let x = todo.lock().unwrap().pop(); x } {
                    let (h, t) = scan_for_pools(f, &excl, &mate_files, &cap_files);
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
    let mut me = vec![Vec::new(); BUCKETS];
    let mut ce = vec![Vec::new(); BUCKETS];
    for g in &chain { emit_pool(g, &excl, &mut me, &mut ce); }
    me.iter().zip(&mate_files).for_each(|(v, f)| f.lock().unwrap().write_all(as_bytes(v)).unwrap());
    ce.iter().zip(&cap_files).for_each(|(v, f)| f.lock().unwrap().write_all(as_bytes(v)).unwrap());
    mate_files.iter().for_each(|f| f.lock().unwrap().flush().unwrap());
    cap_files.iter().for_each(|f| f.lock().unwrap().flush().unwrap());
    drop(mate_files);
    drop(cap_files);

    // Index base exact & canon keys once, then drop immediately after pool dedup to stay well inside 11 GiB RAM.
    eprintln!("indexing base_bf exact and canon keys for pool deduplication (M8)...");
    let mut base_exact = Vec::with_capacity(r);
    let mut base_canon = Vec::with_capacity(r);
    read_bf_stream(base_bf, |cb| {
        let (ex, ca) = keys(&cb);
        base_exact.push(ex);
        base_canon.push(ca);
    });
    base_exact.sort_unstable();
    base_exact.dedup();
    base_canon.sort_unstable();
    base_canon.dedup();

    let (m_avail, m_drop_ex, m_canon_tw) = dedup_pool_against_base(&mate_pool, &base_exact, &base_canon);
    eprintln!("mate_only dedup vs base: avail={m_avail} dropped_exact={m_drop_ex} canon_twin_not_exact={m_canon_tw}");
    let (c_avail, c_drop_ex, c_canon_tw) = dedup_pool_against_base(&cap_pool, &base_exact, &base_canon);
    eprintln!("capture_only dedup vs base: avail={c_avail} dropped_exact={c_drop_ex} canon_twin_not_exact={c_canon_tw}");
    drop(base_exact);
    drop(base_canon);

    let want_m1 = (r + 50) / 100; // exact 1.00%
    let want_m11 = ((r as u128 * FM_HARD_NUM + FM_HARD_DEN / 2) / FM_HARD_DEN) as usize;
    let want_cap5 = (r * 5 + 50) / 100; // exact 5.00%

    finalize_one_mix("TM1", &mate_pool, base_bf, r, want_m1, &excl, false, &format!("{out_root}/tm1"), seed, m_drop_ex, m_canon_tw);
    finalize_one_mix("TM11_SOFT", &mate_pool, base_bf, r, want_m11, &excl, true, &format!("{out_root}/tm11_soft"), seed, m_drop_ex, m_canon_tw);
    std::fs::remove_dir_all(&mate_pool).unwrap();

    finalize_one_mix("CAP5", &cap_pool, base_bf, r, want_cap5, &excl, false, &format!("{out_root}/cap5"), seed, c_drop_ex, c_canon_tw);
    finalize_one_mix("CAP22", &cap_pool, base_bf, r, CAP22_WANT, &excl, false, &format!("{out_root}/cap22"), seed, c_drop_ex, c_canon_tw);
    std::fs::remove_dir_all(&cap_pool).unwrap();
}

fn verify_bf(a: &[String]) {
    let (target_bf, excl_path, want_r) = (&a[0], &a[1], a[2].parse::<usize>().unwrap());
    let excl = load_sorted_u64(excl_path);
    let mut n = 0usize;
    let mut hits = 0usize;
    let mut le7 = 0usize;
    let mut score_ge3200 = 0usize;
    let mut abs_mat_sum = 0f64;
    let mut eq_1600 = 0usize;
    read_bf_stream(target_bf, |cb| {
        n += 1;
        let (_, ca) = keys(&cb);
        if contains_u64(&excl, ca) { hits += 1; }
        if cb.occ.count_ones() <= 7 { le7 += 1; }
        let sc = i32::from(cb.score).abs();
        if sc >= 3200 { score_ge3200 += 1; }
        if sc == 1600 { eq_1600 += 1; }
        abs_mat_sum += f64::from(material(&cb).abs());
    });
    println!(
        "verify-bf {target_bf}: records={n} want={want_r} excl_hits={hits} le7={le7} ({:.4}%) |cp|>=3200={score_ge3200} ({:.4}%) |cp|==1600={eq_1600} ({:.4}%) mean|mat|={:.4}",
        100.0 * le7 as f64 / n as f64,
        100.0 * score_ge3200 as f64 / n as f64,
        100.0 * eq_1600 as f64 / n as f64,
        abs_mat_sum / n as f64,
    );
    assert!(n == want_r && hits == 0);
}

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    match a.first().map(String::as_str) {
        Some("index-bf-canon") => index_bf_canon(&a[1..]),
        Some("merge-u64") => merge_u64(&a[1..]),
        Some("extract-puzzles-r3") => extract_puzzles_r3(&a[1..]),
        Some("build-r3-mixes") => build_r3_mixes(&a[1..]),
        Some("verify-bf") => verify_bf(&a[1..]),
        Some("union-le7-canon") => union_le7_canon(&a[1..]),
        _ => panic!("usage: index-bf-canon | merge-u64 | extract-puzzles-r3 | build-r3-mixes | verify-bf | union-le7-canon"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn soft_mate_preserves_sign_and_sets_1600() {
        let p = parse_fen("4k3/8/8/8/8/8/4Q3/4K3 w - - 0 1").unwrap();
        let b_pos = record(&p, mate_to_white_cp_hard(3));
        let b_neg = record(&p, mate_to_white_cp_hard(-7));
        assert_eq!(soften_mate_board(b_pos).score, 1600);
        assert_eq!(soften_mate_board(b_neg).score, -1600);
    }

    #[test]
    fn emit_pool_purity_mate_only_and_capture_only() {
        let excl: Vec<u64> = vec![];
        let mut mate_out = vec![Vec::new(); BUCKETS];
        let mut cap_out = vec![Vec::new(); BUCKETS];
        // Quiet mate -> mate_only only
        let g_mate = Group { fen: "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1".into(), line: "e1e7".into(), depth: 40, knodes: 100, cp: None, mate: Some(3) };
        emit_pool(&g_mate, &excl, &mut mate_out, &mut cap_out);
        let m_cnt: usize = mate_out.iter().map(Vec::len).sum();
        let c_cnt: usize = cap_out.iter().map(Vec::len).sum();
        assert_eq!((m_cnt, c_cnt), (1, 0));

        // Capture cp (not in check) -> capture_only only
        let g_cap = Group { fen: "6k1/5ppp/8/4r3/8/8/5PPP/4R1K1 w - - 0 1".into(), line: "e1e5".into(), depth: 30, knodes: 50, cp: Some(500), mate: None };
        emit_pool(&g_cap, &excl, &mut mate_out, &mut cap_out);
        assert_eq!(mate_out.iter().map(Vec::len).sum::<usize>(), 1);
        assert_eq!(cap_out.iter().map(Vec::len).sum::<usize>(), 1);

        // In-check cp (king on e1 checked by rook on e2, capture e1e2) -> NEITHER
        let g_chk = Group { fen: "6k1/5ppp/8/8/8/8/4rPPP/4K3 w - - 0 1".into(), line: "e1e2".into(), depth: 30, knodes: 50, cp: Some(-500), mate: None };
        emit_pool(&g_chk, &excl, &mut mate_out, &mut cap_out);
        assert_eq!(cap_out.iter().map(Vec::len).sum::<usize>(), 1);

        // Promotion cp -> NEITHER
        let g_pro = Group { fen: "7k/P7/8/8/8/8/8/K7 w - - 0 1".into(), line: "a7a8q".into(), depth: 30, knodes: 50, cp: Some(900), mate: None };
        emit_pool(&g_pro, &excl, &mut mate_out, &mut cap_out);
        assert_eq!(cap_out.iter().map(Vec::len).sum::<usize>(), 1);
    }

    #[test]
    fn dedup_against_base_removes_exact_duplicates() {
        let dir = "/tmp/r3_tools_unit_test_dedup";
        let _ = std::fs::remove_dir_all(dir);
        std::fs::create_dir_all(dir).unwrap();
        let p1 = parse_fen("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1").unwrap();
        let p2 = parse_fen("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1").unwrap();
        let b1 = record(&p1, 100);
        let b2 = record(&p2, 200);
        let (ex1, ca1) = keys(&b1);
        let (ex2, _ca2) = keys(&b2);
        for b in 0..BUCKETS {
            std::fs::write(format!("{dir}/{b:03}"), b"").unwrap();
        }
        let recs = vec![
            PoolRec { board: b1, exact: ex1, depth: 20, knodes: 1, tag: 2, _pad: [0; 7] },
            PoolRec { board: b2, exact: ex2, depth: 20, knodes: 1, tag: 2, _pad: [0; 7] },
        ];
        std::fs::write(format!("{dir}/000"), as_bytes(&recs)).unwrap();
        let (avail, drop_ex, _) = dedup_pool_against_base(dir, &[ex1], &[ca1]);
        assert_eq!((avail, drop_ex), (1, 1));
        std::fs::remove_dir_all(dir).unwrap();
    }
}

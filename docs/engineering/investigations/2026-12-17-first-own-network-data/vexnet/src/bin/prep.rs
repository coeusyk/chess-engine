//! Lichess evaluation parquet files -> shuffled bulletformat training and holdout files. Deterministic: no thread order, clock or path enters the output.
//!   prep bucket WORK_DIR YARDSTICK_FENS THREADS FILE.parquet...   select one label per position, filter, exclude, spread into 256 buckets by key
//!   prep finish WORK_DIR HOLDOUT_POSITIONS                        deduplicate, split by canonical key, shuffle, write train.bf and holdout.bf
//!   prep dump WORK_DIR/x.bf N                                     first N records as FEN, mover-relative score
//!   prep check WORK_DIR YARDSTICK_FENS                            recompute every key from the final files and prove that they share no position
//! Label: the evaluation with the highest depth (then the most knodes), first variation listed, chosen over the whole export before any filter.
//! Rows of one position are one run, which may cross a file boundary (FILES must be given in any order, they are sorted by name). `finish` proves
//! from a hash of every run's FEN that no position has a second run, so the choice and the deduplication cover all files.
use arrow_array::{Array, Int8Array, Int16Array, Int32Array, Int64Array, UInt8Array, UInt16Array, UInt32Array, StringArray, RecordBatch, cast::AsArray};
use bulletformat::ChessBoard;
use parquet::arrow::arrow_reader::ParquetRecordBatchReaderBuilder;
use rand::{SeedableRng, seq::SliceRandom};
use rand_chacha::ChaCha8Rng;
use std::{collections::{BTreeMap, HashSet}, fs::File, io::{BufRead, BufReader, BufWriter, Read, Write}, sync::Mutex};
use vexnet::*;

const BUCKETS: usize = 256;
const MAX_CP: i64 = 10_000;
const SEED: u64 = 20261217;

#[repr(C)]
#[derive(Clone, Copy)]
struct Rec {
    board: ChessBoard,
    exact: u64,
    depth: u32,
    knodes: u32,
}

fn bytes<T: Copy>(v: &[T]) -> &[u8] {
    unsafe { std::slice::from_raw_parts(v.as_ptr().cast(), std::mem::size_of_val(v)) }
}

fn load(path: &str) -> Vec<Rec> {
    let mut f = File::open(path).unwrap();
    let len = f.metadata().unwrap().len() as usize;
    assert!(len % std::mem::size_of::<Rec>() == 0, "{path}: partial record");
    let n = len / std::mem::size_of::<Rec>();
    let mut v: Vec<Rec> = Vec::with_capacity(n);
    unsafe {
        f.read_exact(std::slice::from_raw_parts_mut(v.as_mut_ptr().cast(), n * std::mem::size_of::<Rec>())).unwrap();
        v.set_len(n);
    }
    v
}

#[derive(Default)]
struct Stats(BTreeMap<String, f64>);
impl Stats {
    fn add(&mut self, k: impl Into<String>, v: f64) {
        *self.0.entry(k.into()).or_default() += v;
    }
    fn merge(&mut self, o: Stats) {
        o.0.into_iter().for_each(|(k, v)| self.add(k, v));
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
    /// Best mover-relative score seen among the variations of the chosen evaluation, to check that the first listed one is the best.
    rival: Option<i64>,
    pvs: u32,
}

impl Group {
    /// Join the rest of the same position, which comes later in the export.
    fn join(&mut self, o: Group) {
        match (o.depth, o.knodes).cmp(&(self.depth, self.knodes)) {
            std::cmp::Ordering::Greater => *self = o,
            std::cmp::Ordering::Equal => {
                let first = o.cp.map(|x| if o.fen.contains(" b ") { -x } else { x });
                self.rival = self.rival.max(o.rival).max(first);
                self.pvs += o.pvs;
            }
            std::cmp::Ordering::Less => {}
        }
    }
}

fn fen_hash(fen: &str) -> u64 {
    mix(fen.bytes().fold(0xcbf2_9ce4_8422_2325, |h, b| (h ^ u64::from(b)).wrapping_mul(0x0100_0000_01b3)))
}

fn int(col: &dyn Array, i: usize) -> Option<i64> {
    macro_rules! read {
        ($($t:ty),*) => { $(if let Some(x) = col.as_any().downcast_ref::<$t>() { return (!x.is_null(i)).then(|| i64::from(x.value(i))); })* };
    }
    read!(Int8Array, Int16Array, Int32Array, Int64Array, UInt8Array, UInt16Array, UInt32Array);
    panic!("unexpected column type {:?}", col.data_type());
}

fn text(col: &dyn Array, i: usize) -> Option<&str> {
    if col.is_null(i) {
        return None;
    }
    let t = col.as_any().downcast_ref::<StringArray>().map(|x| x.value(i)).or_else(|| col.as_string_view_opt().map(|x| x.value(i))).or_else(|| col.as_string_opt::<i64>().map(|x| x.value(i)));
    assert!(t.is_some(), "unexpected column type {:?}", col.data_type());
    t
}

fn emit(g: &Group, yard: &HashSet<u64>, s: &mut Stats, out: &mut [Vec<Rec>], runs: &mut Vec<u64>) {
    s.add("positions", 1.0);
    runs.push(fen_hash(&g.fen));
    let Some(p) = parse_fen(&g.fen) else { return s.add("drop invalid position", 1.0) };
    let side = usize::from(p.black);
    if in_check(&p, 1 - side) {
        return s.add("drop invalid position", 1.0);
    }
    if g.mate.is_some() {
        return s.add("drop mate", 1.0);
    }
    let Some(cp) = g.cp else { return s.add("drop no score", 1.0) };
    if g.pvs > 1 {
        s.add("multi-variation evaluations", 1.0);
        s.add("multi-variation, first is best", f64::from(u8::from(g.rival.is_none_or(|r| r <= if p.black { -cp } else { cp }))));
    }
    if cp.abs() > MAX_CP {
        return s.add("drop score beyond limit", 1.0);
    }
    if in_check(&p, side) {
        return s.add("drop in check", 1.0);
    }
    match classify(&p, g.line.split(' ').next().unwrap_or("")) {
        Best::Bad => return s.add("drop missing or illegal best move", 1.0),
        Best::Capture => return s.add("drop best move captures", 1.0),
        Best::Promotion => return s.add("drop best move promotes", 1.0),
        Best::Quiet => {}
    }
    let board = record(&p, cp as i16);
    let (exact, canon) = keys(&board);
    if yard.contains(&canon) {
        return s.add("drop yardstick position", 1.0);
    }
    s.add("kept before deduplication", 1.0);
    let colour = if p.black { "black" } else { "white" };
    let (m, y) = (f64::from(material(&board)), f64::from(board.score.clamp(-1500, 1500)));
    for (k, v) in [("n", 1.0), ("m", m), ("y", y), ("mm", m * m), ("yy", y * y), ("my", m * y)] {
        s.add(format!("corr {colour} {k}"), v);
    }
    if m.abs() >= 2.0 && y.abs() >= 100.0 {
        s.add(format!("sign {colour} n"), 1.0);
        s.add(format!("sign {colour} agree"), f64::from(u8::from(m * y > 0.0)));
    }
    s.add(format!("depth {:02}", (g.depth / 5 * 5).min(95)), 1.0);
    s.add(format!("pieces {:02}", board.occ.count_ones() / 4 * 4), 1.0);
    s.add(format!("score {:05}", [0, 50, 100, 200, 400, 800, 1600, 3200].iter().rev().find(|l| i64::from(board.score).abs() >= **l).unwrap()), 1.0);
    s.add(format!("imbalance {}", (material(&board).abs()).min(9)), 1.0);
    out[(canon >> 56) as usize].push(Rec { board, exact, depth: g.depth as u32, knodes: g.knodes.clamp(0, u32::MAX.into()) as u32 });
}

/// Everything in one file except its first and last position, which are returned because they may continue in the neighbouring files.
fn scan(path: &str, yard: &HashSet<u64>, files: &[Mutex<BufWriter<File>>], runs: &Mutex<Vec<u64>>) -> (Stats, Group, Group) {
    let schema = ParquetRecordBatchReaderBuilder::try_new(File::open(path).unwrap()).unwrap();
    eprintln!("{}", schema.schema().fields().iter().map(|f| format!("{} {:?}", f.name(), f.data_type())).collect::<Vec<_>>().join(", "));
    let reader = ParquetRecordBatchReaderBuilder::try_new(File::open(path).unwrap()).unwrap().with_batch_size(65536).build().unwrap();
    let mut s = Stats::default();
    let mut out: Vec<Vec<Rec>> = vec![Vec::new(); BUCKETS];
    let (mut g, mut head, mut mine) = (Group::default(), None, Vec::new());
    for batch in reader {
        let b: RecordBatch = batch.unwrap();
        let c = |n: &str| b.column_by_name(n).unwrap().as_ref();
        let (fen, line, depth, knodes, cp, mate) = (c("fen"), c("line"), c("depth"), c("knodes"), c("cp"), c("mate"));
        for i in 0..b.num_rows() {
            s.add("rows", 1.0);
            let f = text(fen, i).unwrap();
            let (d, k) = (int(depth, i).unwrap_or(0), int(knodes, i).unwrap_or(0));
            let (cpi, mi) = (int(cp, i), int(mate, i));
            let mover = cpi.map(|x| if f.contains(" b ") { -x } else { x });
            if f != g.fen {
                if !g.fen.is_empty() {
                    if head.is_none() { head = Some(g.clone()) } else { emit(&g, yard, &mut s, &mut out, &mut mine) }
                }
                g = Group { fen: f.to_string(), depth: -1, ..Default::default() };
            }
            if (d, k) > (g.depth, g.knodes) {
                g = Group { fen: std::mem::take(&mut g.fen), line: text(line, i).unwrap_or("").to_string(), depth: d, knodes: k, cp: cpi, mate: mi, rival: None, pvs: 1 };
            } else if (d, k) == (g.depth, g.knodes) {
                g.pvs += 1;
                g.rival = g.rival.max(mover);
            }
        }
        for (v, f) in out.iter_mut().zip(files) {
            if v.len() > 4096 {
                f.lock().unwrap().write_all(bytes(v)).unwrap();
                v.clear();
            }
        }
    }
    out.iter().zip(files).for_each(|(v, f)| f.lock().unwrap().write_all(bytes(v)).unwrap());
    runs.lock().unwrap().extend(mine);
    (s, head.expect("a file holds at least two positions"), g)
}

fn bucket(a: &[String]) {
    let yard: HashSet<u64> = BufReader::new(File::open(&a[1]).unwrap()).lines().map(|l| keys(&record(&parse_fen(&l.unwrap()).unwrap(), 0)).1).collect();
    println!("yardstick canonical keys {}", yard.len());
    std::fs::create_dir_all(format!("{}/buckets", a[0])).unwrap();
    let files: Vec<_> = (0..BUCKETS).map(|i| Mutex::new(BufWriter::new(File::create(format!("{}/buckets/{i:03}", a[0])).unwrap()))).collect();
    let mut paths = a[3..].to_vec();
    paths.sort_by_key(|p| p.rsplit('/').next().unwrap().to_string());
    let (todo, total, runs) = (Mutex::new(paths.iter().enumerate().rev().collect::<Vec<_>>()), Mutex::new(Stats::default()), Mutex::new(Vec::with_capacity(1 << 29)));
    let edges = Mutex::new(BTreeMap::new());
    std::thread::scope(|sc| {
        for _ in 0..a[2].parse::<usize>().unwrap() {
            sc.spawn(|| while let Some((i, f)) = { let x = todo.lock().unwrap().pop(); x } {
                let (s, head, tail) = scan(f, &yard, &files, &runs);
                edges.lock().unwrap().insert(i, (head, tail));
                eprintln!("{} positions {} kept {}", f.rsplit('/').next().unwrap(), s.0["positions"], s.0["kept before deduplication"]);
                total.lock().unwrap().merge(s);
            });
        }
    });
    let mut chain: Vec<Group> = Vec::new();
    let mut crossing = 0;
    for g in edges.into_inner().unwrap().into_values().flat_map(|(h, t)| [h, t]) {
        match chain.last_mut() {
            Some(l) if l.fen == g.fen => { l.join(g); crossing += 1 }
            _ => chain.push(g),
        }
    }
    let (mut out, mut runs, mut s) = (vec![Vec::new(); BUCKETS], runs.into_inner().unwrap(), Stats::default());
    chain.iter().for_each(|g| emit(g, &yard, &mut s, &mut out, &mut runs));
    out.iter().zip(&files).for_each(|(v, f)| f.lock().unwrap().write_all(bytes(v)).unwrap());
    total.lock().unwrap().merge(s);
    println!("positions crossing a file boundary\t{crossing}");
    let n = runs.len();
    runs.sort_unstable();
    runs.dedup();
    println!("positions with more than one run of rows\t{}", n - runs.len());
    files.iter().for_each(|f| f.lock().unwrap().flush().unwrap());
    let t = total.into_inner().unwrap().0;
    let written: u64 = (0..BUCKETS).map(|i| std::fs::metadata(format!("{}/buckets/{i:03}", a[0])).unwrap().len() / 48).sum();
    assert_eq!(written as f64, t["kept before deduplication"], "bucket files are incomplete");
    for (k, v) in &t {
        if !k.starts_with("corr") {
            println!("{k}\t{v}");
        }
    }
    for c in ["white", "black"] {
        let g = |k: &str| t[&format!("corr {c} {k}")];
        let n = g("n");
        println!("material against label, {c} to move\t{:.4}", (g("my") / n - g("m") * g("y") / n / n) / ((g("mm") / n - (g("m") / n).powi(2)) * (g("yy") / n - (g("y") / n).powi(2))).sqrt());
    }
}

fn finish(a: &[String]) {
    let want: usize = a[1].parse().unwrap();
    let mut train = BufWriter::with_capacity(1 << 24, File::create(format!("{}/train.bf", a[0])).unwrap());
    let (mut kept, mut dup, mut disagree, mut gap) = (0usize, 0usize, 0usize, 0f64);
    let mut hold: Vec<(u64, ChessBoard)> = Vec::new();
    let total: u64 = (0..BUCKETS).map(|b| std::fs::metadata(format!("{}/buckets/{b:03}", a[0])).unwrap().len() / 48).sum();
    // Holdout: every canonical key below a limit that takes slightly more than the wanted share. Mirrors and duplicates go with it.
    let limit = ((want as f64 * 1.15 / total as f64).min(1.0) * 2f64.powi(56)) as u64;
    for b in 0..BUCKETS {
        let mut v = load(&format!("{}/buckets/{b:03}", a[0]));
        // A total order, so the order in which threads wrote the bucket does not matter.
        v.sort_unstable_by_key(|r| (r.exact, u32::MAX - r.depth, u32::MAX - r.knodes, r.board.score, r.board.occ));
        let before = v.len();
        v.dedup_by(|x, first| x.exact == first.exact && { let d = (f64::from(x.board.score) - f64::from(first.board.score)).abs(); gap += d; disagree += usize::from(d > 100.0); true });
        dup += before - v.len();
        let mut rng = ChaCha8Rng::seed_from_u64(SEED + b as u64);
        v.shuffle(&mut rng);
        let mut out = Vec::with_capacity(v.len());
        for r in &v {
            let c = keys(&r.board).1;
            if c & ((1 << 56) - 1) < limit { hold.push((mix(c ^ r.exact), r.board)) } else { out.push(r.board) }
        }
        kept += out.len();
        train.write_all(bytes(&out)).unwrap();
    }
    train.flush().unwrap();
    hold.sort_unstable_by_key(|x| x.0);
    let over = hold.len().saturating_sub(want);
    hold.truncate(want);
    std::fs::write(format!("{}/holdout.bf", a[0]), bytes(&hold.iter().map(|x| x.1).collect::<Vec<_>>())).unwrap();
    assert_eq!(std::fs::metadata(format!("{}/train.bf", a[0])).unwrap().len(), kept as u64 * 32, "train.bf is incomplete");
    assert_eq!((kept + dup + over + hold.len()) as u64, total, "positions lost");
    println!("training positions\t{kept}\nholdout positions\t{}\nheld back and unused\t{over}\nduplicates removed\t{dup}\nduplicates differing by over 100 cp\t{disagree}\nmean difference of duplicates\t{:.1}", hold.len(), gap / dup.max(1) as f64);
}

fn check(a: &[String]) {
    let each = |name: &str, f: &mut dyn FnMut((u64, u64))| {
        let mut r = BufReader::with_capacity(1 << 20, File::open(format!("{}/{name}", a[0])).unwrap());
        let mut c = [0u8; 32];
        for _ in 0..std::fs::metadata(format!("{}/{name}", a[0])).unwrap().len() / 32 {
            r.read_exact(&mut c).unwrap();
            f(keys(&unsafe { std::mem::transmute::<[u8; 32], ChessBoard>(c) }));
        }
    };
    let yard: HashSet<u64> = BufReader::new(File::open(&a[1]).unwrap()).lines().map(|l| keys(&record(&parse_fen(&l.unwrap()).unwrap(), 0)).1).collect();
    let (mut held, mut x, mut a1, mut a2, mut a3) = (HashSet::new(), Vec::with_capacity(1 << 29), 0, 0, 0);
    each("holdout.bf", &mut |k| { held.insert(k.1); x.push(k.0); a3 += usize::from(yard.contains(&k.1)) });
    each("train.bf", &mut |k| { x.push(k.0); a1 += usize::from(held.contains(&k.1)); a2 += usize::from(yard.contains(&k.1)) });
    let n = x.len();
    x.sort_unstable();
    x.dedup();
    println!("final files\t{n}\ntraining in holdout\t{a1}\ntraining in yardstick\t{a2}\nholdout in yardstick\t{a3}\nrepeated inputs\t{}", n - x.len());
    assert!(a1 + a2 + a3 == 0 && n == x.len());
}

fn dump(a: &[String]) {
    let mut f = File::open(&a[0]).unwrap();
    for _ in 0..a[1].parse::<usize>().unwrap() {
        let mut r = [0u8; 32];
        if f.read_exact(&mut r).is_err() { break }
        let b: ChessBoard = unsafe { std::mem::transmute(r) };
        let mut sq = [b'.'; 64];
        b.into_iter().for_each(|(pc, s)| sq[usize::from(s)] = b"PNBRQK..pnbrqk.."[usize::from(pc)]);
        let rows: Vec<String> = (0..8).rev().map(|r| { let (mut o, mut n) = (String::new(), 0); for c in &sq[r * 8..r * 8 + 8] { if *c == b'.' { n += 1 } else { if n > 0 { o += &n.to_string() } n = 0; o.push(*c as char) } } if n > 0 { o += &n.to_string() } o }).collect();
        println!("{} w - - 0 1\t{}\t{}", rows.join("/"), b.score, b.result);
    }
}

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    match a[0].as_str() { "bucket" => bucket(&a[1..]), "finish" => finish(&a[1..]), "check" => check(&a[1..]), "dump" => dump(&a[1..]), _ => panic!("see the header") }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn joining_parts_of_one_position() {
        let g = |depth, knodes, cp, line: &str| Group { fen: "x b -".into(), line: line.into(), depth, knodes, cp: Some(cp), pvs: 1, ..Default::default() };
        let part = |v: &[Group]| { let mut a = v[0].clone(); v[1..].iter().for_each(|x| a.join(x.clone())); (a.depth, a.cp, a.line.clone(), a.pvs, a.rival) };
        let (shallow, deep, second) = (g(20, 9, 5, "shallow"), g(30, 1, 7, "deep"), g(30, 1, 40, "second"));
        assert_eq!(part(&[shallow.clone(), deep.clone()]), (30, Some(7), "deep".into(), 1, None));
        assert_eq!(part(&[deep.clone(), shallow]), (30, Some(7), "deep".into(), 1, None));
        assert_eq!(part(&[deep, second]), (30, Some(7), "deep".into(), 2, Some(-40))); // the first variation stays, the second is worse for black
    }
}

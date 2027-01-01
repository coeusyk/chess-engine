//! Dump sorted canonical u64 keys of <=7-man positions from the union of given bulletformat files.
//! Usage: le7_keys OUT_U64 FILE1.bf FILE2.bf...
use bulletformat::ChessBoard;
use std::{fs::File, io::{BufReader, BufWriter, Read, Write}};
use vexnet::keys;

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let out_path = &a[0];
    let mut ks: Vec<u64> = Vec::new();
    for path in &a[1..] {
        let len = std::fs::metadata(path).unwrap().len() as usize;
        assert!(len % 32 == 0);
        let mut r = BufReader::with_capacity(1 << 23, File::open(path).unwrap());
        let mut buf = vec![0u8; 32 * 4096];
        let mut cnt = 0usize;
        loop {
            let k = r.read(&mut buf).unwrap();
            if k == 0 { break; }
            for c in buf[..k].chunks_exact(32) {
                let arr: [u8; 32] = c.try_into().unwrap();
                let b: ChessBoard = unsafe { std::mem::transmute(arr) };
                if b.occ.count_ones() <= 7 {
                    ks.push(keys(&b).1);
                    cnt += 1;
                }
            }
        }
        eprintln!("{path}: le7={cnt}");
    }
    ks.sort_unstable();
    ks.dedup();
    let mut w = BufWriter::with_capacity(1 << 22, File::create(out_path).unwrap());
    for x in &ks {
        w.write_all(&x.to_le_bytes()).unwrap();
    }
    w.flush().unwrap();
    eprintln!("wrote {out_path}: {} unique le7 canon keys", ks.len());
}

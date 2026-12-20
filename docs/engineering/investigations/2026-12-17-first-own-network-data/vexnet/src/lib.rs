//! Position parsing, filter tests and keys shared by the data tools. Squares are a1 = 0. No engine code is used.
use bulletformat::ChessBoard;

#[derive(Clone, Copy, Default, Debug)]
pub struct Pos {
    pub bbs: [u64; 8], // white, black, pawn, knight, bishop, rook, queen, king
    pub black: bool,
    pub castling: [bool; 2], // any right left, white and black
}

pub fn parse_fen(fen: &str) -> Option<Pos> {
    let mut it = fen.split_ascii_whitespace();
    let (board, stm) = (it.next()?, it.next()?);
    let mut p = Pos { black: stm == "b", ..Default::default() };
    for c in it.next().unwrap_or("-").bytes().filter(u8::is_ascii_alphabetic) {
        p.castling[usize::from(c.is_ascii_lowercase())] = true;
    }
    if stm != "w" && stm != "b" {
        return None;
    }
    let mut rows = 0;
    for (i, row) in board.split('/').enumerate() {
        let mut file = 0;
        for c in row.bytes() {
            if c.is_ascii_digit() {
                file += (c - b'0') as usize;
                continue;
            }
            let t = b"pnbrqk".iter().position(|x| *x == c.to_ascii_lowercase())?;
            if i > 7 || file > 7 {
                return None;
            }
            let bit = 1u64 << ((7 - i) * 8 + file);
            p.bbs[usize::from(c.is_ascii_lowercase())] |= bit;
            p.bbs[2 + t] |= bit;
            file += 1;
        }
        if file != 8 {
            return None;
        }
        rows += 1;
    }
    let kings = |c: usize| (p.bbs[c] & p.bbs[7]).count_ones();
    let pawns = p.bbs[2] & 0xff00_0000_0000_00ff;
    // Material that a game can reach: at most 8 pawns, and every extra piece is a promoted pawn.
    let reachable = |c: usize| {
        let n = |t: usize| (p.bbs[c] & p.bbs[t]).count_ones();
        n(2) + n(3).saturating_sub(2) + n(4).saturating_sub(2) + n(5).saturating_sub(2) + n(6).saturating_sub(1) <= 8
    };
    (rows == 8 && kings(0) == 1 && kings(1) == 1 && pawns == 0 && reachable(0) && reachable(1)).then_some(p)
}

/// Is the king of `side` (0 white, 1 black) attacked?
pub fn in_check(p: &Pos, side: usize) -> bool {
    let king = (p.bbs[side] & p.bbs[7]).trailing_zeros() as i32;
    let (kf, kr) = (king % 8, king / 8);
    let (them, occ) = (p.bbs[1 - side], p.bbs[0] | p.bbs[1]);
    let at = |f: i32, r: i32| if (0..8).contains(&f) && (0..8).contains(&r) { 1u64 << (r * 8 + f) } else { 0 };
    let up = if side == 0 { 1 } else { -1 };
    if them & p.bbs[2] & (at(kf - 1, kr + up) | at(kf + 1, kr + up)) != 0 {
        return true;
    }
    for (a, b) in [(1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1)] {
        if them & p.bbs[3] & at(kf + a, kr + b) != 0 {
            return true;
        }
    }
    for (df, dr) in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)] {
        let sliders = them & (p.bbs[6] | if df == 0 || dr == 0 { p.bbs[5] } else { p.bbs[4] });
        for n in 1..8 {
            let b = at(kf + n * df, kr + n * dr);
            if b == 0 {
                break;
            }
            if b & occ != 0 {
                if b & sliders != 0 || (n == 1 && b & them & p.bbs[7] != 0) {
                    return true;
                }
                break;
            }
        }
    }
    false
}

#[derive(PartialEq, Eq, Debug)]
pub enum Best {
    Quiet,
    Capture,
    Promotion,
    Bad,
}

/// Squares strictly between two squares on one line, None when they share no line.
fn between(a: i32, b: i32) -> Option<u64> {
    let (df, dr) = (b % 8 - a % 8, b / 8 - a / 8);
    if a == b || !(df == 0 || dr == 0 || df.abs() == dr.abs()) {
        return None;
    }
    let step = dr.signum() * 8 + df.signum();
    Some((1..df.abs().max(dr.abs())).fold(0, |m, n| m | 1u64 << (a + n * step)))
}

/// Class of the best move, Bad when it is not legal. Castling may be written king to square or king takes own rook: both are quiet.
pub fn classify(p: &Pos, uci: &str) -> Best {
    let b = uci.as_bytes();
    if b.len() < 4 || !b[..4].iter().enumerate().all(|(i, c)| if i % 2 == 0 { (b'a'..=b'h').contains(c) } else { (b'1'..=b'8').contains(c) }) {
        return Best::Bad;
    }
    let sq = |i: usize| i32::from((b[i + 1] - b'1') * 8 + (b[i] - b'a'));
    let (f, t) = (sq(0), sq(2));
    let (from, to, side) = (1u64 << f, 1u64 << t, usize::from(p.black));
    let (us, them) = (p.bbs[side], p.bbs[1 - side]);
    let Some(piece) = (2..8).find(|i| us & p.bbs[*i] & from != 0) else { return Best::Bad };
    let (df, dr) = ((t % 8 - f % 8).abs(), (t / 8 - f / 8).abs());
    let clear = || between(f, t).is_some_and(|m| m & (us | them) == 0);
    if piece == 7 && dr == 0 && (us & p.bbs[5] & to != 0 || df == 2) {
        // Castling: a right is left, not in check, king on its first rank, nothing between king and rook or king and target.
        let home = f / 8 == if p.black { 7 } else { 0 };
        return if p.castling[side] && home && clear() && !in_check(p, side) { Best::Quiet } else { Best::Bad };
    }
    let forward = (t / 8 - f / 8) * if p.black { -1 } else { 1 };
    let ok = us & to == 0 && match piece {
        2 if df == 1 => forward == 1, // onto an empty square this is en passant, a capture either way
        2 => df == 0 && them & to == 0 && clear() && (forward == 1 || (forward == 2 && f / 8 == if p.black { 6 } else { 1 })),
        3 => df * dr == 2,
        4 => df == dr && clear(),
        5 => (df == 0 || dr == 0) && clear(),
        6 => clear(),
        _ => df.max(dr) == 1,
    };
    if !ok {
        return Best::Bad;
    }
    let mut after = *p;
    after.bbs.iter_mut().for_each(|x| *x &= !(from | to));
    after.bbs[side] |= to;
    after.bbs[piece] |= to;
    let capture = them & to != 0 || (piece == 2 && df == 1);
    if capture || !in_check(&after, side) {
        return if b.len() > 4 { Best::Promotion } else if capture { Best::Capture } else { Best::Quiet };
    }
    Best::Bad
}

/// Mover-relative record. `white_cp` is White-relative, the result field is a constant draw and must not be used in training.
pub fn record(p: &Pos, white_cp: i16) -> ChessBoard {
    ChessBoard::from_raw(p.bbs, usize::from(p.black), white_cp, 0.5).unwrap()
}

pub fn mix(mut z: u64) -> u64 {
    z = z.wrapping_add(0x9e37_79b9_7f4a_7c15);
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
    z ^ (z >> 31)
}

/// (exact, canonical). Exact identifies the network input (mover-relative, so a colour-flipped twin has the same key). Canonical also joins the file mirror.
pub fn keys(b: &ChessBoard) -> (u64, u64) {
    let (mut a, mut m) = (0u64, 0u64);
    for (pc, sq) in b.into_iter() {
        a ^= mix(u64::from(pc) * 64 + u64::from(sq));
        m ^= mix(u64::from(pc) * 64 + u64::from(sq ^ 7));
    }
    (a, mix(a.min(m)))
}

/// Mover-relative material in pawns (1, 3, 3, 5, 9).
pub fn material(b: &ChessBoard) -> i32 {
    b.into_iter().map(|(pc, _)| [1, 3, 3, 5, 9, 0][usize::from(pc & 7)] * if pc & 8 == 0 { 1 } else { -1 }).sum()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn check_detection() {
        for (fen, want) in [
            ("rnb1kbnr/pppp1ppp/8/4p3/5PPq/8/PPPPP2P/RNBQKBNR w KQkq -", true),
            ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -", false),
            ("4k3/8/8/8/8/3n4/8/4K3 w - -", true),
            ("4k3/8/8/8/8/8/3p4/4K3 w - -", true),
            ("4k3/3P4/8/8/8/8/8/4K3 b - -", true),
            ("4k3/8/8/8/8/8/5P2/4K3 b - -", false),
            ("4k3/8/8/8/7b/8/5P2/4K3 w - -", false),
            ("4r2k/8/8/8/8/8/8/4K3 w - -", true),
            ("4r2k/8/8/8/4p3/8/8/4K3 w - -", false),
        ] {
            let p = parse_fen(fen).unwrap();
            assert_eq!(in_check(&p, usize::from(p.black)), want, "{fen}");
        }
    }

    #[test]
    fn best_moves() {
        let p = parse_fen("r3k2r/8/8/3pP3/8/8/8/R3K2R w KQkq d6").unwrap();
        for (m, want) in [("e5d6", Best::Capture), ("e5e6", Best::Quiet), ("e1h1", Best::Quiet), ("e1g1", Best::Quiet), ("a1a8", Best::Capture), ("a2a3", Best::Bad), ("", Best::Bad)] {
            assert_eq!(classify(&p, m), want, "{m}");
        }
        for (fen, m) in [
            ("4k3/8/8/8/8/8/8/4KB1R w K -", "f1h1"), // bishop onto its own rook
            ("4k3/8/8/8/8/8/8/R3K2R w - -", "e1g1"), // no right left
            ("4k3/8/8/8/8/8/8/4KB1R w K -", "e1g1"), // bishop in the way
            ("4k3/8/8/8/8/8/P7/4K2R w - -", "h1f3"),
            ("4k3/8/8/8/8/p7/P7/4K3 w - -", "a2a4"),
            ("4r1k1/8/8/8/8/8/4N3/4K3 w - -", "e2c3"), // pinned
        ] {
            assert_eq!(classify(&parse_fen(fen).unwrap(), m), Best::Bad, "{fen} {m}");
        }
        for (fen, m) in [("4k3/8/8/8/8/8/P7/4K3 w - -", "a2a4"), ("rk6/8/8/8/8/8/8/K7 b a -", "b8a8"), ("4k3/8/8/8/8/8/8/Q3K3 w - -", "a1h8"), ("4k3/7p/8/8/8/8/8/4K3 b - -", "h7h5")] {
            assert_eq!(classify(&parse_fen(fen).unwrap(), m), Best::Quiet, "{fen} {m}");
        }
        assert!(parse_fen("4k3/8/8/8/8/8/PPPPPPPP/QQ2K3 w - -").is_none()); // nine pawns' worth
        assert_eq!(classify(&parse_fen("7k/P7/8/8/8/8/8/K7 w - -").unwrap(), "a7a8q"), Best::Promotion);
    }

    #[test]
    fn orientation_and_keys() {
        // The same position with colours swapped, score White-relative +300 and -300: one network input, one mover-relative score.
        let w = record(&parse_fen("4k3/8/8/8/8/8/1P6/R3K3 w - -").unwrap(), 300);
        let b = record(&parse_fen("r3k3/1p6/8/8/8/8/8/4K3 b - -").unwrap(), -300);
        let f = record(&parse_fen("3k4/8/8/8/8/8/6P1/3K3R w - -").unwrap(), 300);
        assert_eq!(w, b);
        assert_eq!((w.score, material(&w)), (300, 6));
        assert_eq!(keys(&w), keys(&b));
        assert_ne!(keys(&w).0, keys(&f).0);
        assert_eq!(keys(&w).1, keys(&f).1);
        // Must equal the crate's own text conversion, which takes White-relative scores.
        let t: ChessBoard = "r3k3/1p6/8/8/8/8/8/4K3 b - - 0 1 | -300 | 0.5".parse().unwrap();
        assert_eq!(b, t);
    }
}

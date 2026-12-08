"""Position identity: an en passant square counts only when a legal capture can use it (tools/position_identity.py)."""
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import position_identity as pi  # noqa: E402


class EnPassantIdentity(unittest.TestCase):
    def test_a_capturable_square_is_kept(self):
        for fen4 in ("4k3/8/8/pP6/8/8/8/4K3 w - a6",          # white b5 takes a5 en passant
                     "4k3/8/8/8/1pP5/8/8/4K3 b - c3",         # black b4 takes c4 en passant
                     "4k3/8/8/1pP5/8/8/8/4K3 w - b6"):        # white c5 takes b5
            self.assertTrue(pi.ep_capturable(fen4), fen4)
            self.assertEqual(fen4, pi.normalise_ep(fen4))

    def test_an_uncapturable_square_is_dropped(self):
        fen4 = "1B4k1/4b1pp/1p6/p7/r3p3/6P1/1P3P1P/4R1K1 w - a6"     # a row of the 2026-12-02 corpus: no white pawn on b5
        self.assertFalse(pi.ep_capturable(fen4))
        self.assertEqual("1B4k1/4b1pp/1p6/p7/r3p3/6P1/1P3P1P/4R1K1 w - -", pi.normalise_ep(fen4))
        self.assertEqual("4k3/8/8/8/8/8/4P3/4K3 w - -", pi.normalise_ep("4k3/8/8/8/8/8/4P3/4K3 w - e6"))
        # the target square must be on the right rank, and the pushed pawn must stand in front of it
        self.assertFalse(pi.ep_capturable("4k3/8/8/pP6/8/8/8/4K3 w - a3"))
        self.assertFalse(pi.ep_capturable("4k3/8/8/1P6/8/8/8/4K3 w - a6"))

    def test_a_rank_pin_makes_the_capture_illegal(self):
        # white Ka5, Pb5, black pawn pushed c7-c5 and black Rh5: bxc6 would clear the rank and leave the king in check
        fen4 = "4k3/8/8/KPp4r/8/8/8/8 w - c6"
        self.assertFalse(pi.ep_capturable(fen4))
        self.assertEqual("4k3/8/8/KPp4r/8/8/8/8 w - -", pi.normalise_ep(fen4))
        # the same position without the rook is an ordinary capture
        self.assertTrue(pi.ep_capturable("4k3/8/8/KPp5/8/8/8/8 w - c6"))

    def test_a_diagonal_pin_only_matters_when_the_capture_leaves_the_line(self):
        # white Ka4, Pb5 pinned by Bd7 on the a4-d7 diagonal: bxc6 stays on that diagonal and blocks it, so it is legal
        self.assertTrue(pi.ep_capturable("4k3/3b4/8/1Pp5/K7/8/8/8 w - c6"))
        # white Kf1, Pf5 pinned on the f-file by Rf8: fxe6 leaves the file and exposes the king
        self.assertFalse(pi.ep_capturable("5r1k/8/8/4pP2/8/8/8/5K2 w - e6"))

    def test_an_en_passant_capture_must_answer_a_check(self):
        # the pushed pawn gives the check and the capture removes it
        self.assertTrue(pi.ep_capturable("4k3/8/8/4pP2/3K4/8/8/8 w - e6"))
        # a rook check on the file that the capture does not answer
        self.assertFalse(pi.ep_capturable("r3k3/8/8/1Pp5/8/8/8/K7 w - c6"))

    def test_black_to_move_pins_are_handled_the_same_way(self):
        # mirror image of the rank pin: black Ka4, Pb4, white pawn pushed c2-c4, white Rh4
        fen4 = "8/8/8/8/kpP4R/8/8/4K3 b - c3"
        self.assertFalse(pi.ep_capturable(fen4))
        self.assertEqual(pi.ep_capturable(fen4), pi.ep_capturable(pi.mirror_fen4(fen4)))

    def test_the_rule_is_mirror_invariant(self):
        for fen4 in ("4k3/8/8/KPp4r/8/8/8/8 w - c6", "4k3/8/8/pP6/8/8/8/4K3 w - a6", "4k3/8/8/4pP2/3K4/8/8/8 w - e6",
                     "1B4k1/4b1pp/1p6/p7/r3p3/6P1/1P3P1P/4R1K1 w - a6"):
            self.assertEqual(pi.ep_capturable(fen4), pi.ep_capturable(pi.mirror_fen4(fen4)), fen4)

    def test_transposed_positions_share_a_key(self):
        # the same position reached by a double push (square written) and by two single steps (no square)
        pushed = "4k3/8/8/8/8/8/4P3/4K3 w - e6"
        stepped = "4k3/8/8/8/8/8/4P3/4K3 w - -"
        self.assertEqual(pi.canonical_key(stepped), pi.canonical_key(pushed))
        self.assertEqual(pi.canonical_key(pushed), pi.canonical_key(pi.mirror_fen4(stepped)))
        # a capturable square is part of the position: it does not collapse into the plain one
        live, plain = "4k3/8/8/pP6/8/8/8/4K3 w - a6", "4k3/8/8/pP6/8/8/8/4K3 w - -"
        self.assertNotEqual(pi.canonical_key(live), pi.canonical_key(plain))
        self.assertEqual(pi.canonical_key(live), pi.canonical_key(pi.mirror_fen4(live)))

    def test_normalise_is_idempotent_and_keeps_the_other_fields(self):
        fen4 = "r3k2r/8/8/3pP3/8/8/8/R3K2R w Kq d6"
        self.assertEqual(fen4, pi.normalise_ep(fen4))
        dropped = pi.normalise_ep("r3k2r/8/8/8/8/8/4P3/R3K2R w Kq e6")
        self.assertEqual("r3k2r/8/8/8/8/8/4P3/R3K2R w Kq -", dropped)
        self.assertEqual(dropped, pi.normalise_ep(dropped))


if __name__ == "__main__":
    unittest.main()

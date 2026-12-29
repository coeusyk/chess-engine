"""Exact outcome of a move under the fifty-move rule, from the legal moves and, for up to four men, from Syzygy WDL.

A move "wins" when the side that played it still forces mate under the rule, and "draws" when it does not. Positions
with more than four men are decided only when the draw follows from the legal moves alone.
"""
import chess


def men(board):
    return chess.popcount(board.occupied)


def rule_draws(board):
    """After a move: every reply is quiet, reaches the 100th half move and does not mate."""
    if board.is_checkmate() or not any(board.legal_moves):
        return False
    for reply in list(board.legal_moves):
        if board.is_zeroing(reply):
            return False
        board.push(reply)
        drawn = board.halfmove_clock >= 100 and not board.is_checkmate()
        board.pop()
        if not drawn:
            return False
    return True


def mover_wins(board, tables):
    """The side to move forces mate. Exact: the tables are asked only right after a capture or pawn move."""
    if board.is_checkmate() or board.is_stalemate() or board.is_insufficient_material() or board.halfmove_clock >= 100:
        return False
    if board.halfmove_clock == 0:
        return tables.probe_wdl(board) == 2
    for move in list(board.legal_moves):
        board.push(move)
        won = keeps_win(board, tables)
        board.pop()
        if won:
            return True
    return False


def keeps_win(board, tables):
    """The side that has just moved forces mate."""
    if board.is_checkmate():
        return True
    if board.is_stalemate() or board.is_insufficient_material():
        return False
    if board.halfmove_clock == 0:
        return tables.probe_wdl(board) == -2
    if board.halfmove_clock >= 100:
        return False
    for reply in list(board.legal_moves):
        board.push(reply)
        won = mover_wins(board, tables)
        board.pop()
        if not won:
            return False
    return True


def outcome(board, uci, tables):
    """'wins', 'draws' or 'undecided' for the side that plays uci."""
    after = board.copy()
    after.push_uci(uci)
    if after.is_checkmate():
        return "wins"
    if rule_draws(after):
        return "draws"
    if men(after) > 4:
        return "undecided"
    return "wins" if keeps_win(after, tables) else "draws"

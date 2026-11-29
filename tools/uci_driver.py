"""Shared pure-stdlib deterministic UCI engine driver.

Extracted from `trainer/scripts/stockfish_label.py` so both `trainer/` and
`tools/` share one tested UCI labeling and probing subprocess wrapper without
introducing `numpy` or third-party chess dependencies into `tools/`.
"""
# No `from __future__ import annotations`: loaded dynamically via spec_from_file_location.

import hashlib
import queue
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence, Tuple

_UCI_STARTUP_TIMEOUT_SECONDS = 10.0


class EngineTimeoutError(Exception):
    """Raised when a UCI subprocess does not respond within the configured timeout."""


class EngineProtocolError(Exception):
    """Raised when a UCI subprocess produces invalid or missing score output."""


@dataclass(frozen=True)
class StockfishLabelConfig:
    """Reproducibility contract for deterministic fixed-budget UCI search."""

    engine_path: Path
    nodes: Optional[int] = None
    depth: Optional[int] = None
    timeout_seconds: float = 30.0
    options: Tuple[Tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if (self.nodes is None) == (self.depth is None):
            raise ValueError("StockfishLabelConfig requires exactly one of nodes or depth, not both or neither")
        if self.nodes is not None and self.nodes <= 0:
            raise ValueError(f"nodes must be positive, got {self.nodes}")
        if self.depth is not None and self.depth <= 0:
            raise ValueError(f"depth must be positive, got {self.depth}")
        if self.timeout_seconds <= 0:
            raise ValueError(f"timeout_seconds must be positive, got {self.timeout_seconds}")
        for name, value in self.options:
            if name.lower() == "threads" and str(value) != "1":
                raise ValueError(f"deterministic Threads=1 cannot be overridden (got Threads={value!r})")

    def go_command(self) -> str:
        if self.nodes is not None:
            return f"go nodes {self.nodes}"
        return f"go depth {self.depth}"

    def effective_options(self) -> Tuple[Tuple[str, str], ...]:
        filtered = tuple((k, str(v)) for k, v in self.options if k.lower() != "threads")
        return (("Threads", "1"),) + filtered


@dataclass(frozen=True)
class LabelResult:
    eval_cp: Optional[int]
    eval_mate: Optional[int]
    search_depth: Optional[int]
    search_nodes: Optional[int]
    bestmove: Optional[str] = None
    pv: Tuple[str, ...] = ()


def _resolve_engine_path(path: Path) -> Path:
    if path.is_file():
        return path.resolve()
    if len(path.parts) == 1:
        found = shutil.which(str(path))
        if found:
            return Path(found)
    raise FileNotFoundError(f"UCI engine not found: {path} (not a file, and not on PATH)")


class UciEngine:
    """Drives one persistent single-command-in-flight UCI subprocess."""

    def __init__(self, engine_path: Path, options: Tuple[Tuple[str, str], ...] = ()) -> None:
        self._engine_path = engine_path
        self._options = tuple((str(k), str(v)) for k, v in options)
        for name, val in self._options:
            if name.lower() == "threads" and val != "1":
                raise ValueError(f"deterministic Threads=1 cannot be overridden (got Threads={val!r})")
        self._process: Optional[subprocess.Popen] = None
        self._lines: "queue.Queue[str]" = queue.Queue()
        self._reader_thread: Optional[threading.Thread] = None
        self.uci_id_name: Optional[str] = None
        self.engine_binary_sha256: Optional[str] = None

    def __enter__(self) -> "UciEngine":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def effective_options(self) -> Tuple[Tuple[str, str], ...]:
        extra = tuple((k, v) for k, v in self._options if k.lower() != "threads")
        return (("Threads", "1"),) + extra

    def start(self, startup_timeout_seconds: float = _UCI_STARTUP_TIMEOUT_SECONDS) -> None:
        engine_path = _resolve_engine_path(self._engine_path)
        self.engine_binary_sha256 = hashlib.sha256(engine_path.read_bytes()).hexdigest()
        command = ([sys.executable, str(engine_path)] if engine_path.suffix == ".py"
                   else [str(engine_path)])
        try:
            self._process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
            self._reader_thread = threading.Thread(target=self._read_loop, daemon=True)
            self._reader_thread.start()

            self._send("uci")
            self.uci_id_name = self._await(
                predicate=lambda line: line == "uciok",
                capture=lambda line: line[len("id name "):] if line.startswith("id name ") else None,
                timeout_seconds=startup_timeout_seconds,
            )
            for name, val in self.effective_options():
                self._send(f"setoption name {name} value {val}")
            self._send("isready")
            self._await(predicate=lambda line: line == "readyok", capture=lambda line: None,
                        timeout_seconds=startup_timeout_seconds)
        except BaseException:
            self.close()
            raise

    def evaluate(
        self,
        fen: str,
        config: StockfishLabelConfig,
        moves: Sequence[str] = (),
        new_game: bool = True,
    ) -> LabelResult:
        if new_game:
            self._send("ucinewgame")
            self._send("isready")
            self._await(predicate=lambda line: line == "readyok", capture=lambda line: None,
                        timeout_seconds=config.timeout_seconds)
        if moves:
            self._send(f"position fen {fen} moves {' '.join(moves)}")
        else:
            self._send(f"position fen {fen}")
        self._send(config.go_command())

        last_score_cp: Optional[int] = None
        last_score_mate: Optional[int] = None
        last_depth: Optional[int] = None
        last_nodes: Optional[int] = None
        last_pv: Tuple[str, ...] = ()
        bestmove: Optional[str] = None

        def capture_info(line: str) -> None:
            nonlocal last_score_cp, last_score_mate, last_depth, last_nodes, last_pv, bestmove
            tokens = line.split()
            if not tokens:
                return
            if tokens[0] == "bestmove" and len(tokens) >= 2:
                bestmove = tokens[1]
                return
            if tokens[0] != "info":
                return
            if "lowerbound" in tokens or "upperbound" in tokens:
                return
            i = 1
            while i < len(tokens):
                tok = tokens[i]
                if tok == "score" and i + 2 < len(tokens):
                    if tokens[i + 1] == "cp":
                        last_score_cp, last_score_mate = int(tokens[i + 2]), None
                        i += 3
                        continue
                    elif tokens[i + 1] == "mate":
                        last_score_mate, last_score_cp = int(tokens[i + 2]), None
                        i += 3
                        continue
                elif tok == "depth" and i + 1 < len(tokens):
                    last_depth = int(tokens[i + 1])
                    i += 2
                    continue
                elif tok == "nodes" and i + 1 < len(tokens):
                    last_nodes = int(tokens[i + 1])
                    i += 2
                    continue
                elif tok == "pv":
                    last_pv = tuple(tokens[i + 1:])
                    break
                i += 1

        def on_line(line: str) -> Optional[bool]:
            capture_info(line)
            return True if line.startswith("bestmove") else None

        self._await(predicate=lambda line: line.startswith("bestmove"), capture=on_line,
                    timeout_seconds=config.timeout_seconds)

        if last_score_cp is None and last_score_mate is None:
            raise EngineProtocolError(f"no parseable score line before bestmove for fen={fen!r}")

        return LabelResult(
            eval_cp=last_score_cp,
            eval_mate=last_score_mate,
            search_depth=last_depth,
            search_nodes=last_nodes,
            bestmove=bestmove,
            pv=last_pv,
        )

    def close(self) -> None:
        if self._process is None:
            return
        try:
            self._send("quit")
            self._process.wait(timeout=5.0)
        except Exception:
            self._process.kill()
            try:
                self._process.wait(timeout=2.0)
            except Exception:
                pass
        finally:
            for stream in (self._process.stdin, self._process.stdout):
                if stream is not None:
                    try:
                        stream.close()
                    except Exception:
                        pass
            self._process = None

    def _send(self, command: str) -> None:
        assert self._process is not None and self._process.stdin is not None
        self._process.stdin.write(command + "\n")
        self._process.stdin.flush()

    def _read_loop(self) -> None:
        assert self._process is not None and self._process.stdout is not None
        for line in self._process.stdout:
            self._lines.put(line.rstrip("\n"))

    def _await(self, predicate, capture, timeout_seconds: float):
        deadline = time.monotonic() + timeout_seconds
        result = None
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise EngineTimeoutError(
                    f"no response within {timeout_seconds}s from {self._engine_path}"
                )
            try:
                line = self._lines.get(timeout=remaining)
            except queue.Empty:
                raise EngineTimeoutError(
                    f"no response within {timeout_seconds}s from {self._engine_path}"
                )
            captured = capture(line)
            if captured is not None:
                result = captured
            if predicate(line):
                return result

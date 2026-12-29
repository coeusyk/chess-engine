// JNI bridge: Stockfish 19's own evaluation for the Vex harness (class LabSfNet). One thread.
#include <jni.h>

#include <memory>

#include "attacks.h"
#include "evaluate.h"
#include "nnue/network.h"
#include "nnue/nnue_accumulator.h"
#include "position.h"

using namespace Stockfish;

namespace {
std::unique_ptr<Eval::NNUE::Network>           net;
std::unique_ptr<Eval::NNUE::AccumulatorStack>  accumulators;
std::unique_ptr<Eval::NNUE::AccumulatorCaches> caches;
Position                                       pos;
StateInfo                                      st;
}

extern "C" JNIEXPORT jint JNICALL
Java_coeusyk_game_chess_core_search_LabSfNet_init(JNIEnv*, jclass, jstring) {
    Attacks::init();
    Position::init();
    net = std::make_unique<Eval::NNUE::Network>();
    Eval::NNUE::EvalFile file{std::nullopt, ""};
    net->load(std::filesystem::path{}, std::filesystem::path{}, file);
    accumulators = std::make_unique<Eval::NNUE::AccumulatorStack>();
    caches       = std::make_unique<Eval::NNUE::AccumulatorCaches>(*net);
    return file.current.has_value() ? 0 : 1;
}

extern "C" JNIEXPORT jint JNICALL Java_coeusyk_game_chess_core_search_LabSfNet_eval(
  JNIEnv* env, jclass, jlongArray pieces, jint whiteToMove, jint rule50) {
    jlong bb[12];
    env->GetLongArrayRegion(pieces, 0, 12, bb);
    char board[64] = {};
    for (int p = 0; p < 12; ++p)
        for (uint64_t b = uint64_t(bb[p]); b; b &= b - 1)
            board[__builtin_ctzll(b)] = "PNBRQKpnbrqk"[p];
    char  fen[100];
    char* f = fen;
    for (int r = 7; r >= 0; --r)
    {
        int empty = 0;
        for (int c = 0; c < 8; ++c)
        {
            char x = board[r * 8 + c];
            if (!x)
            {
                ++empty;
                continue;
            }
            if (empty)
                *f++ = char('0' + empty), empty = 0;
            *f++ = x;
        }
        if (empty)
            *f++ = char('0' + empty);
        if (r)
            *f++ = '/';
    }
    std::string s(fen, f);
    s += whiteToMove ? " w - - " : " b - - ";
    s += std::to_string(rule50);
    s += " 1";
    if (pos.set(s, false, &st).has_value())
        return 0;
    accumulators->reset();
    return Eval::evaluate(*net, pos, *accumulators, *caches, 0);
}

# Manifest

SHA-256 of the committed files, of the two jars, of the published release jar and of the two parameter files that stay in the untracked run directory. The three `verify/` files for the same corpus are byte for byte equal, which is the comparison of the v0.7.0, develop and branch evaluators.

## Builds

- develop 9007e11 jar (`vex-develop.jar` of the gate): 55de2be9595fd54be8e8c2d4d516561af6815e1a86d67e3d8109e3d1009f6291
- branch `feat/pawn-structure-params` jar (`vex-pawn.jar` of the gate): 93489a6eddfa6645735486666739c68e42d874d152e8f6ff81d925434da78f13
- published `engine-uci-0.7.0.jar`: 6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e

## Corpora (read only, not committed)

- `data/quiet-labeled.epd` primary SHA-256 (`verify/v070-quiet.txt`): a61d0a021af79e4079c3a25ed06ed3c49f178037e73128790ea79b59dd98aeed
- 2026-12-02 self-play `train.epd` primary SHA-256 (`verify/v070-train.txt`): 3ef178286eb4201586ea01c74912e4b4dbfe6682782ffc4460f91c9020673250

## Parameter files of the rerun (not committed)

- tuned_params.txt (checkpoint-25, K = 1.128359): 86a250d06d326a15b470687e97332f6e53fdd296c4e91498da57b47fc1bf55a4
- final_iterate_params.txt (iteration 400): a7477260711e4181ac0409880b3c587ed8d858da37207babdd1e2fd3f743551b

## Files

- ResidualProbe.java: cbe5fca9b5ffc424a3104a580289d82b7bb257e5bb6a5988ed1dd91e3bff915b
- equivalence/develop-bench.txt: 7c283896206bf1ce238b6839d09d918ab7bec2c814031c886ab8eba738d1d768
- equivalence/develop-signature.err: 8b048892028af8aa4b15bc32bceb0a186c86358ec96e4984f4702e429cd57afc
- equivalence/develop-signature.tsv: a0158ae9f1172c047539b552affa71369e0fc116509eecaeebe40b9e9a137469
- equivalence/module-tests-summary.txt: b81c4b42807d445cb2199539bcc63064f70748a25d8e6490b19d9d8d771d7b15
- equivalence/pawn-params-bench.txt: 87a4704fe530f49ff66f357400b78883abaf05efd906c3fe16308115a6905152
- equivalence/pawn-params-signature.err: 5948ac0a69f785a40459b349597c2f529f1ccf07de5a8a095b94ba05362d3a8f
- equivalence/pawn-params-signature.tsv: ca9faf385300f65e1d8a296aa9950db8f3182ea83b107ac9ad427775ad4989d5
- equivalence/uci-reply.txt (the develop and the branch replies have this one hash): 1510c00b72e96002299fd2d79fe0cbd91d359848217385131c873e510321def9
- gate/bench-gate-verdict.json: 76e7c3522a24fa38ab0bfdfc6bfbda24ff8b60b1fb87e4ddfe2fa95ba426805a
- gate/gate.ps1: 29b1e920e636080462c5894eb3f0f91b9362e0fc277e279b89d196b4815ca6fc
- gate/jar-sha256.json: 6ca1059107b2747274c44e6624a1ba4a700d36b6c13968b27a3d2713b1fa3870
- gate/preflight.json: 9fa718b31a4c598cb4c94671b8052005fb7e3b467b7cc6a4bb8c46f405a63b00
- gate/runs.json: 6657a7bde22dcdf288c032d179863cd8208fa8e30890d78c248e801fdc1ba3d1
- gate/summary.json: 9ed4c1e648db16e8a90d9aa86f7bb1f1233a4b2c42e6e261b76099de05c5f9a8
- gate/variants.json: b2b07ba18e57c1092fabb0aa8054a991961b95db83331999ad572145dbe63065
- parity/mop-up-parity.txt: f86d4d50b0e6935f712fc73b174e8203743f0c8789e98a17f1cf2c1e5fcf96f5
- rerun/monitor-summary.json: 0c782ac9cd7523517c2694a8043e9f95404bb74c9440f1d1b453fcdaece058ac
- rerun/preflight.json: 5cf6a7a75308a4e50ca52119955322315a7f0b61abced9bff9b741ef07bc0418
- rerun/selection-manifest.txt: 0b90f205a5f6f1c97eb8d5ffc04f2c0b70d3f6c7b44b0885327931b50183f83a
- rerun/selection-parity.txt: 928e8503fcbf1bb069dd65c74911fed99368d586d84a04e43d1b531f269ea26a
- rerun/selection-report.txt: cba3600c1f197b7856482ab7db518171981406698c06afe60cb059a89e0ff5c4
- rerun/validation-corpus.txt: 5f40d3ea697a74ef0e1ff33615f0a939167dce39b05f0d5b40dc815cd2b06582
- rerun/validator-report.txt: 67bdeeb8c5bd82531abcf993640743778b2f64361c4597f4637f1d3cf1dd50d9
- residual/residual-probe-output.txt: d700f665690dfcda928aab9bab4b589a2f887eb9e8074fb01a0695dcc687faab
- verify/v070-train.txt, verify/develop-train.txt, verify/pawn-train.txt: c9dcc93dcd86f8b3d5fb47c567422b726e8f69fc7e3b56e41c9cdabf07d38617
- verify/v070-quiet.txt, verify/develop-quiet.txt, verify/pawn-quiet.txt: 9602f80d0af3da18ad5297dd6973eb6b3414c11ec583a500b6ce8888cb03ee9b

Not committed: the raw run text of the gate (it names local paths), the run provenance, the override scratch files and the run logs.

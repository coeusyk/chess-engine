# Amendment 1 to plan.md, written while the logging run ran, before any simulation or aggregate of the logs

Seen before this amendment: the clock use table (q1.txt) and one trace record of the pilot (to check the output format). No simulation, no share statistic and no decision count existed.

The plan set the node clock k "so that the mean time of the simulated current rule equals the mean PGN time". That cannot work: the simulated time is used calls divided by k, and used calls grow almost in proportion to k, so the mean time barely depends on k.

Replacement: k (calls per ms, one per evaluator) is set on the fit half so that the mean reported depth of the simulated current rule equals the mean PGN depth of the same moves. Reported depth is the last completed depth, or the next one when the simulated hard limit adopts a partial root result, which is what the UCI info lines show. The simulated ratio of total used time to total soft limit is then a check of the simulator against the matches (measured 1.28 Classical, 1.30 NNUE).

Everything else stays as written.

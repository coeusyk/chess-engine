from verify import prove
import chess
cases=[
('3r1q2/4P3/7q/k7/8/8/1K4BR/3q4 b - - 98 80','h6d2','h6h2',4),
('8/6R1/bk6/q7/8/1K1Q3Q/R7/8 w - - 98 80','h3e6','d3a6',4),
('6N1/8/r2k4/1p4QB/2B5/8/2P5/1K2Q3 w - - 98 80','e1e7','g5b5',4),
('4B3/8/2nB4/8/K1k2N2/5r2/1r6/7r b - - 98 80','b2a2','b2b4',3),
('1N3R2/1k6/b7/5Q2/8/4Q2K/r7/8 w - - 98 80','f5c8','b8a6',4),
('1K6/8/5k2/5q2/2P2Q2/Q7/8/8 w - - 98 80','a3f8','f4f5',8),
('5b2/4Q3/5n1k/8/5K2/1p1qQ3/4q2r/8 b - - 98 80','f6h5','d3e3',4),
('3rR3/N4p1K/4q3/1r1N4/k7/8/7N/8 b - - 98 80','e6g6','d8e8',4),
('q7/1k6/2N5/1K5b/2p5/3N4/2n5/8 b - - 98 80','a8a6','c4d3',7),
('3q1q2/3P2p1/3r4/8/1N2K1Q1/5r2/7k/8 b - - 98 80','d8e7','f3e3',4),
('2Q4n/4P2k/8/1Q6/P7/p2K4/8/2Q5 w - - 98 80','b5h5','c1h6',3),
('3K4/2p3P1/6P1/q4Q2/8/8/k7/7Q w - - 98 80','h1b1','g7g8q',3),
('K1k1q1q1/3b4/8/6R1/3r4/4q3/6B1/8 b - - 98 80','g8a2','g8g5',3),
('R5Q1/r7/7Q/2R5/1N6/3K4/8/1kB5 w - - 98 80','g8b3','g8a2',3),
]
q=[]
for fen,bad,good,n in cases:
    q.append(('move',fen,'',good,str(n))); q.append(('move',fen,'',bad,'6'))
ans=prove(q,20_000_000)
for i,(fen,bad,good,n) in enumerate(cases):
    print(fen,'| good',good,'mate proved in',ans[2*i][0],'| dev move',bad,'mate proved',ans[2*i+1][0],'refuted to',ans[2*i+1][1], flush=True)

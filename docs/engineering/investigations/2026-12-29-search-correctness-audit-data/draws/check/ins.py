import chess, random, subprocess, collections
rng=random.Random(99); boards=[]
while len(boards)<40000:
    b=chess.Board(None)
    n=rng.randint(0,5)
    sq=rng.sample(range(64),2+n)
    b.set_piece_at(sq[0],chess.Piece(chess.KING,True)); b.set_piece_at(sq[1],chess.Piece(chess.KING,False))
    for s in sq[2:]:
        t=rng.choices([chess.BISHOP,chess.KNIGHT,chess.PAWN,chess.ROOK],[8,3,0.4,0.4])[0]
        if t==chess.PAWN and chess.square_rank(s) in (0,7): t=chess.KNIGHT
        b.set_piece_at(s,chess.Piece(t,rng.random()<.5))
    b.turn=rng.random()<.5
    if b.is_valid(): boards.append(b)
inp="".join(b.fen()+"\n" for b in boards)
for name,cp in [("develop","h2:@SHARED@/jars/develop-7b347c2b.jar"),("fixed","h2:wt/engine-core/target/classes:~/.m2/repository/org/slf4j/slf4j-api/2.0.13/slf4j-api-2.0.13.jar")]:
    p=subprocess.run(["java","-cp",cp,"Ins"],input=inp,capture_output=True,text=True)
    r=[int(x) for x in p.stdout.split()]
    assert len(r)==len(boards),p.stderr[-500:]
    fp=sum(1 for b,x in zip(boards,r) if x and not b.is_insufficient_material())
    fn=[b.fen() for b,x in zip(boards,r) if not x and b.is_insufficient_material()]
    print(name,"positions",len(boards),"dead by python-chess",sum(b.is_insufficient_material() for b in boards),"false positives",fp,"misses",len(fn),fn[:2])

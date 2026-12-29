import uci, sys
e=uci.Eng('Classical',hash_mb=16)
for go in ['go depth 8']:
    l=e.go('position fen '+sys.argv[1],go); print(l[-1]); print(uci.parse(l)[-1]['line'])
e.close()

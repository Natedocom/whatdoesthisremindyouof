import sys,time
sys.path.insert(0,'pipeline');import wiki
for c in sys.stdin.read().strip().split('\n'):
    print(c,'|',wiki.catinfo(c.strip()));time.sleep(0.3)

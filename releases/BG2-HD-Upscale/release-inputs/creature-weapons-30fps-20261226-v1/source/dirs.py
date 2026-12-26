import geste3d as g,pickle,time
from concurrent.futures import ProcessPoolExecutor
def un(a): return a,g.dirs1(*a)
def main():
    t=time.time(); J=[(z,w,a) for a in('G1','OG1','A1','A3','A5','A7','A8','A9','OA7','OA8','OA9','A2','A4','A6') for w in('S3','S2') for z in 'SMNL' if (a in('A2','A4','A6','G1') if w=='S2' else a not in('A2','A4','A6'))]
    with ProcessPoolExecutor(12) as e: R=dict(e.map(un,J))
    g.dirs1=lambda *a:R[a]
    for z,w,a in J: pickle.dump(g.dirs_calc(z,w,a),open(g.G.B/f"{z}{2 if w in g.TWO else 1}{a}.d3",'wb'))
    print(len(J),'directions',round(time.time()-t),'s')
if __name__=='__main__': main()

"""Taux d adoption des non-porteurs selon l exposition sociale (aucun appel LLM).
    python3 exposition_sociale.py explo_03_llm3b_g100 explo_06_llm3b_g101 explo_04_llm7b_g101
"""
import json,collections,re,random,math,sys
def charger(run):
    P={};D={};prof={}
    for l in open(f'runs/{run}.jsonl'):
        e=json.loads(l)
        if e['schema']=='population.v1': prof={a['id']:a['profil'] for a in e['agents']}
        if e['schema']=='perception.v1': P[(e['agent'],e['t_sim'])]=e
        if e['schema']=='decision.v1': D[(e['agent'],e['t_sim'])]=e
    lignes=[]
    for k,p in P.items():
        d=D.get(k)
        if not d: continue
        v=p['vue']; n=int(re.match(r'(\d+)',v['campus']).group(1))
        lignes.append(dict(agent=k[0],jour=k[1]//1440+1,profil=prof[k[0]],avant=v['porte'],
            apres=d['porte'],valide=d['valide'],g=len(v['porteurs_groupe']),pg=max(1,v['pairs_groupe']),c=n,
            tend=v['campus'].split(',')[-1].strip()))
    return lignes
def logit_fit(X,y,it=50):
    k=len(X[0]); b=[0.0]*k
    for _ in range(it):
        g=[0]*k; H=[[0]*k for _ in range(k)]
        for xi,yi in zip(X,y):
            z=sum(a*c for a,c in zip(b,xi)); p=1/(1+math.exp(-max(-30,min(30,z))))
            for i in range(k):
                g[i]+=(yi-p)*xi[i]
                for j in range(k): H[i][j]+=p*(1-p)*xi[i]*xi[j]
        for i in range(k): H[i][i]+=1e-6
        # solve H d = g
        A=[r[:]+[gi] for r,gi in zip(H,g)]
        for i in range(k):
            piv=max(range(i,k),key=lambda r:abs(A[r][i])); A[i],A[piv]=A[piv],A[i]
            for r in range(k):
                if r!=i:
                    f=A[r][i]/A[i][i]; A[r]=[a-f*c for a,c in zip(A[r],A[i])]
        b=[bi+A[i][k]/A[i][i] for i,bi in enumerate(b)]
    ll=0
    for xi,yi in zip(X,y):
        z=sum(a*c for a,c in zip(b,xi)); p=1/(1+math.exp(-max(-30,min(30,z)))); ll+=math.log(p if yi else 1-p)
    return b,ll
for run in sys.argv[1:]:
    L=[l for l in charger(run) if l['valide']]
    risque=[l for l in L if not l['avant']]; porteurs=[l for l in L if l['avant']]
    print(f"\n=== {run}: {len(risque)} décisions de non-porteurs, adoptions {sum(l['apres'] for l in risque)} ({sum(l['apres'] for l in risque)/len(risque):.0%}); porteurs {len(porteurs)}, abandons {sum(not l['apres'] for l in porteurs)} ({sum(not l['apres'] for l in porteurs)/len(porteurs):.1%})")
    # par part du groupe
    def bins(key,f):
        b=collections.defaultdict(lambda:[0,0])
        for l in risque: b[f(l)][0]+=1; b[f(l)][1]+=l['apres']
        print('  ',key,'  '.join(f"{k}: {a}/{n}={a/n:.0%}" for k,(n,a) in sorted(b.items())))
    bins('porteurs du groupe (part)',lambda l:'0' if l['g']==0 else ('<1/2' if l['g']/l['pg']<.5 else '>=1/2'))
    bins('campus N/20',lambda l:f"{(l['c']//5)*5:02d}-{(l['c']//5)*5+4:02d}")
    bins('profil',lambda l:l['profil'])
    bins('tendance affichée',lambda l:l['tend'])
    # within-day permutation test of group exposure
    def stat(rs): return sum(l['apres']*l['g']/l['pg'] for l in rs)
    obs=stat(risque); parjour=collections.defaultdict(list)
    for l in risque: parjour[l['jour']].append(l)
    rng=random.Random(0); cnt=0; N=5000
    for _ in range(N):
        s=0
        for j,ls in parjour.items():
            ys=[l['apres'] for l in ls]; rng.shuffle(ys); s+=sum(y*l['g']/l['pg'] for y,l in zip(ys,ls))
        cnt+= s>=obs
    print(f"   permutation intra-jour (part du groupe -> adoption), p unilatéral = {cnt/N:.3f}")
    # same, within day AND profile
    pj=collections.defaultdict(list)
    for l in risque: pj[(l['jour'],l['profil'])].append(l)
    cnt=0
    for _ in range(N):
        s=0
        for j,ls in pj.items():
            ys=[l['apres'] for l in ls]; rng.shuffle(ys); s+=sum(y*l['g']/l['pg'] for y,l in zip(ys,ls))
        cnt+= s>=obs
    print(f"   permutation intra-jour et intra-profil, p unilatéral = {cnt/N:.3f}")
    # logistic: constant vs campus, vs campus+group, with profil dummies
    profs=sorted({l['profil'] for l in risque})
    y=[l['apres'] for l in risque]
    def X(l,with_c,with_g):
        x=[1]+[1.0*(l['profil']==p) for p in profs[1:]]
        if with_c: x.append(l['c']/20)
        if with_g: x.append(l['g']/l['pg'])
        return x
    _,ll0=logit_fit([X(l,0,0) for l in risque],y)
    bc,llc=logit_fit([X(l,1,0) for l in risque],y)
    bg,llg=logit_fit([X(l,1,1) for l in risque],y)
    print(f"   logit (profil en effets fixes): +campus LR={2*(llc-ll0):.2f} (coef {bc[-1]:+.2f}); +groupe LR={2*(llg-llc):.2f} (coef {bg[-1]:+.2f})   [chi2 1 ddl: 3.84]")
    # taux par jour
    pjour=collections.defaultdict(lambda:[0,0,0])
    for l in L:
        if not l['avant']: pjour[l['jour']][0]+=1; pjour[l['jour']][1]+=l['apres']
        pjour[l['jour']][2]=l['c']
    print('   jour: adoptions/à risque [campus]  '+' '.join(f"J{j:02d}:{a}/{n}[{c}]" for j,(n,a,c) in sorted(pjour.items())))
    # modèle sans influence: taux constant h par profil, abandon a ; simulate porteurs curve
    h={p:(sum(l['apres'] for l in risque if l['profil']==p)/max(1,sum(1 for l in risque if l['profil']==p))) for p in profs}
    a=sum(not l['apres'] for l in porteurs)/len(porteurs)
    print('   taux d\'adoption par profil :',{p:round(v,2) for p,v in h.items()},' abandon',round(a,3))

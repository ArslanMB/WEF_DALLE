import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pandas as pd
from collections import defaultdict, deque

RANK_COSTS = [0,1,2,3,4,5]
DEFAULT_COST = 6
OVERFLOW_PENALTY = 1000  # pénalité si on dépasse un quota (garantit une assignation mais décourage le dépassement)

class MinCostMaxFlow:
    def __init__(self,N):
        self.N=N
        self.adj=[[] for _ in range(N)]
    def add_edge(self,u,v,cap,cost):
        self.adj[u].append([v,cap,cost,None])
        self.adj[v].append([u,0,-cost,None])
        self.adj[u][-1][3]=self.adj[v][-1]
        self.adj[v][-1][3]=self.adj[u][-1]
    def min_cost_flow(self,s,t,maxf=10**9):
        flow=0; cost=0
        potential=[0]*self.N
        INF=10**18
        while flow<maxf:
            dist=[INF]*self.N
            inq=[False]*self.N
            prev=[(-1,None)]*self.N
            dist[s]=0
            dq=deque([s]); inq[s]=True
            while dq:
                u=dq.popleft(); inq[u]=False
                for e in self.adj[u]:
                    v,cap,c,rev=e
                    if cap>0:
                        rc=c+potential[u]-potential[v]
                        if dist[u]+rc<dist[v]:
                            dist[v]=dist[u]+rc
                            prev[v]=(u,e)
                            if not inq[v]:
                                dq.append(v); inq[v]=True
            if dist[t]==INF:
                break
            for i in range(self.N):
                if dist[i]<INF:
                    potential[i]+=dist[i]
            addf=maxf-flow
            v=t
            while v!=s:
                u,e=prev[v]
                addf=min(addf,e[1])
                v=u
            v=t
            while v!=s:
                u,e=prev[v]
                e[1]-=addf
                e[3][1]+=addf
                cost+=addf*e[2]
                v=u
            flow+=addf
        return flow,cost

def read_preferences(path):
    df=pd.read_csv(path)
    name_col=None
    for cand in ["name","Name","nom","Nom"]:
        if cand in df.columns:
            name_col=cand; break
    if name_col is None:
        raise ValueError("Colonne 'name' ou 'Nom' manquante.")
    pref_cols=[c for c in df.columns if c.lower().startswith("pref")]
    if not pref_cols:
        pref_cols=[c for c in df.columns if c!=name_col]
    names=df[name_col].astype(str).tolist()
    prefs=[]
    for _,row in df.iterrows():
        l=[]
        for c in pref_cols:
            v=row[c]
            if pd.notna(v):
                s=str(v).strip()
                if s:
                    l.append(s)
        prefs.append(l)
    return names,prefs

def infer_roles(prefs):
    s=set()
    for pl in prefs:
        for r in pl:
            s.add(r)
    return sorted(s)

def balanced_capacities(roles,n):
    if not roles:
        return {}
    base=n//len(roles)
    rem=n%len(roles)
    caps={r:base for r in roles}
    for i in range(rem):
        caps[roles[i]]+=1
    return caps

def read_capacities(path):
    if not os.path.exists(path):
        return {}
    df=pd.read_csv(path)
    role_col=None; cap_col=None
    for c in df.columns:
        cl=c.lower()
        if cl.startswith("role"):
            role_col=c
        if cl.startswith("cap"):
            cap_col=c
    if role_col is None or cap_col is None:
        return {}
    caps={}
    for _,row in df.iterrows():
        role=str(row[role_col]).strip()
        if not role:
            continue
        try:
            cap=int(row[cap_col])
        except:
            continue
        caps[role]=cap
    return caps

def solve_assignment_soft(names,prefs,capacities):
    roles=list(capacities.keys())
    if not roles:
        raise ValueError("Aucun rôle trouvé.")
    S=0; P0=1; R0=P0+len(names); T=R0+len(roles)
    m=MinCostMaxFlow(T+1)
    for i in range(len(names)):
        m.add_edge(S,P0+i,1,0)
    for i,plist in enumerate(prefs):
        cmap=defaultdict(lambda:DEFAULT_COST)
        for k,r in enumerate(plist):
            cmap[r]=RANK_COSTS[k] if k<len(RANK_COSTS) else RANK_COSTS[-1]
        for j,r in enumerate(roles):
            m.add_edge(P0+i,R0+j,1,int(cmap[r]))
    for j,r in enumerate(roles):
        cap=int(capacities.get(r,0))
        m.add_edge(R0+j,T,cap,0)
        m.add_edge(R0+j,T,10**6,OVERFLOW_PENALTY)
    m.min_cost_flow(S,T,maxf=len(names))
    assign={}
    for i,name in enumerate(names):
        chosen=None
        for e in m.adj[P0+i]:
            v,cap,c,rev=e
            if R0<=v<R0+len(roles) and rev and rev[1]>0:
                chosen=roles[v-R0]; break
        assign[name]=chosen if chosen is not None else roles[0]
    return assign

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Répartition optimale")
        self.geometry("820x600")
        self.minsize(780,560)
        self.pref_path=tk.StringVar(value="")
        self.assignments=None
        self.summary=None
        self.create_widgets()
    def create_widgets(self):
        frm=ttk.Frame(self,padding=12); frm.pack(fill="both",expand=True)
        row1=ttk.Frame(frm); row1.pack(fill="x",pady=(0,8))
        ttk.Label(row1,text="Fichier de préférences (CSV):",width=34).pack(side="left")
        ttk.Entry(row1,textvariable=self.pref_path).pack(side="left",fill="x",expand=True,padx=6)
        ttk.Button(row1,text="Choisir...",command=self.pick_pref).pack(side="left")
        actions=ttk.Frame(frm); actions.pack(fill="x",pady=(8,8))
        ttk.Button(actions,text="Calculer et enregistrer",command=self.run_solver).pack(side="left")
        self.tree=ttk.Treeview(frm,columns=("name","assigned_role"),show="headings",height=18)
        self.tree.heading("name",text="Nom")
        self.tree.heading("assigned_role",text="Affectation")
        self.tree.column("name",width=240,anchor="w")
        self.tree.column("assigned_role",width=180,anchor="w")
        self.tree.pack(fill="both",expand=True,pady=(8,6))
        self.status=ttk.Label(frm,text="Prêt.",anchor="w"); self.status.pack(fill="x")
    def pick_pref(self):
        p=filedialog.askopenfilename(title="Choisir le CSV de préférences",filetypes=[("CSV files","*.csv"),("All files","*.*")])
        if p: self.pref_path.set(p)
    def run_solver(self):
        try:
            if not self.pref_path.get():
                messagebox.showwarning("Données manquantes","Choisissez un fichier de préférences.")
                return
            pref_path=self.pref_path.get()
            folder=os.path.dirname(pref_path) if os.path.dirname(pref_path) else os.getcwd()
            names,prefs=read_preferences(pref_path)
            roles=infer_roles(prefs)
            if not roles:
                messagebox.showerror("Erreur","Aucun rôle détecté.")
                return
            cap_path=os.path.join(folder,"rolecapa.csv")
            capacities=read_capacities(cap_path)
            if not capacities:
                capacities=balanced_capacities(roles,len(names))
            a=solve_assignment_soft(names,prefs,capacities)
            self.assignments=pd.DataFrame([{"name":n,"assigned_role":a[n]} for n in names])
            self.summary=self.assignments["assigned_role"].value_counts().rename_axis("role").reset_index(name="count")
            for it in self.tree.get_children(): self.tree.delete(it)
            for _,row in self.assignments.iterrows():
                self.tree.insert("", "end", values=(row["name"], row["assigned_role"]))
            out_assign=os.path.join(folder,"assignments.csv")
            out_sum=os.path.join(folder,"summary_by_role.csv")
            self.assignments.to_csv(out_assign,index=False)
            self.summary.to_csv(out_sum,index=False)
            self.status.config(text=f"Affectation calculée. Fichiers enregistrés dans: {folder}")
            messagebox.showinfo("Terminé", f"Affectations: {out_assign}\nRésumé: {out_sum}")
        except Exception as e:
            messagebox.showerror("Erreur",str(e))

if __name__=="__main__":
    App().mainloop()

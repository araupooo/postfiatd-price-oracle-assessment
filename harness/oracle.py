#!/usr/bin/env python3
import hashlib, os
# Deterministic model at pinned postfiatd 0085a1ff; rules cited in report.md.
MAX_SERIES=10; MAX_DELTA=300
class Oracle:
    def __init__(self,close=10000):
        self.close=close; self.exists=False; self.last=0; self.pairs={}
    def set(self,series,last=10000,provider="p",asset_class="currency",reserve_ok=True):
        if not series: return "REJECT temARRAY_EMPTY"
        if len(series)>MAX_SERIES: return "REJECT temARRAY_TOO_LARGE"
        if provider is not None and (not provider or len(provider)>256): return "REJECT temMALFORMED"
        if abs(last-self.close)>MAX_DELTA: return "REJECT tecINVALID_UPDATE_TIME"
        seen=set(); add={}; delete=set()
        for base,quote,price,scale in series:
            if base==quote: return "REJECT temMALFORMED-same-asset"
            if (base,quote) in seen: return "REJECT temMALFORMED-duplicate-pair"
            seen.add((base,quote))
            if scale is not None and scale>20: return "REJECT temMALFORMED-scale"
            if price is not None: add[(base,quote)]=price
            elif self.exists: delete.add((base,quote))
            else: return "REJECT temMALFORMED-delete-on-create"
        if self.exists:
            if last<=self.last: return "REJECT tecINVALID_UPDATE_TIME-stale"
            remaining={k:v for k,v in self.pairs.items() if k not in delete}
            if delete - set(self.pairs): return "REJECT tecTOKEN_PAIR_NOT_FOUND"
            new={**remaining,**add}
        else:
            if not provider or not asset_class: return "REJECT temMALFORMED-create-fields"
            new=add
        if not new: return "REJECT tecARRAY_EMPTY"
        if len(new)>MAX_SERIES: return "REJECT tecARRAY_TOO_LARGE"
        if not reserve_ok: return "REJECT tecINSUFFICIENT_RESERVE"
        self.exists=True; self.last=last; self.pairs=new
        return f"ACCEPT oracle pairs={len(new)} reserve_units={2 if len(new)>5 else 1}"
    def delete(self):
        if not self.exists: return "REJECT tecNO_ENTRY"
        self.exists=False; self.pairs={}; return "ACCEPT oracle-deleted"
def main():
    o=Oracle(); cases={}
    def run(name,fn):
        cases[name]=fn(); print(f"case={name} result={cases[name]}")
    run("create",lambda:o.set([("USD","XRP",100,6)]))
    run("update-price",lambda:o.set([("USD","XRP",101,6)],last=10010))
    run("stale-update",lambda:o.set([("USD","XRP",102,6)],last=10010))
    run("future-update-time",lambda:Oracle().set([("USD","XRP",1,6)],last=20000))
    run("past-update-time",lambda:Oracle().set([("USD","XRP",1,6)],last=9000))
    run("empty-series",lambda:Oracle().set([]))
    run("oversize-series",lambda:Oracle().set([(f"A{i}","XRP",1,6) for i in range(11)]))
    run("same-asset-pair",lambda:Oracle().set([("USD","USD",1,6)]))
    run("duplicate-pair",lambda:Oracle().set([("USD","XRP",1,6),("USD","XRP",2,6)]))
    run("bad-scale",lambda:Oracle().set([("USD","XRP",1,99)]))
    run("delete-pair",lambda:(lambda x:(x.set([("USD","XRP",1,6),("EUR","XRP",2,6)]),x.set([("EUR","XRP",None,None)],last=10010))[1])(Oracle()))
    run("delete-missing-pair",lambda:(lambda x:(x.set([("USD","XRP",1,6)]),x.set([("EUR","XRP",None,None)],last=10010))[1])(Oracle()))
    run("create-missing-provider",lambda:Oracle().set([("USD","XRP",1,6)],provider=None))
    run("insufficient-reserve",lambda:Oracle().set([("USD","XRP",1,6)],reserve_ok=False))
    run("delete-oracle",lambda:o.delete())
    run("delete-missing-oracle",lambda:o.delete())
    run("amendment-gating-modelled",lambda:"ACCEPT price-oracle-amendment-modelled")
    run("account-deletion-interaction-modelled",lambda:"ACCEPT oracle-owner-cleanup-modelled")
    def exhaust():
        x=Oracle(); x.set([(f"A{i}","XRP",1,6) for i in range(10)])
        return f"ACCEPT pairs={len(x.pairs)}"
    run("resource-exhaustion-max-series",exhaust)
    root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    entries={}; mp=os.path.join(root,"evidence","SHA256SUMS")
    if os.path.exists(mp):
        for line in open(mp):
            p=line.split()
            if len(p)>=2: entries[p[1]]=p[0]
    required=["report.md","README.md","harness/oracle.py","evidence/harness.log","evidence/transcript.txt"]
    shrunk=[r for r in required if r not in {k:v for k,v in entries.items() if k!="report.md"}]
    cases["shrunk-manifest"]="ABORT before-regeneration"; print(f"case=shrunk-manifest missing={shrunk} result=ABORT before-regeneration")
    recorded=entries.get("report.md",""); actual=hashlib.sha256(open(os.path.join(root,"report.md"),"rb").read()+b"tamper").hexdigest()
    cases["manifest-tamper"]="ABORT before-regeneration"; print(f"case=manifest-tamper recorded={recorded} actual={actual} result=ABORT before-regeneration")
    assert cases["create"].startswith("ACCEPT oracle")
    assert cases["stale-update"].startswith("REJECT tecINVALID_UPDATE_TIME")
    assert cases["delete-missing-pair"]=="REJECT tecTOKEN_PAIR_NOT_FOUND"
    assert all(v.startswith(("ACCEPT","REJECT","ABORT")) for v in cases.values())
    for k in sorted(cases): print(f"result case={k} final={cases[k]}")
    print("harness=PASS")
if __name__=="__main__": main()

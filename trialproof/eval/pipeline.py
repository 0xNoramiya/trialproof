"""Host-side run lifecycle. Only the isolated worker imports inference under a live graph."""
import json
import os
import platform
import subprocess
from contextlib import contextmanager
from datetime import datetime,timezone
from pathlib import Path
import time
from uuid import uuid4

from trialproof_audit import DIGEST
from trialproof.contracts import canonical
from trialproof.graph.node import launch,ready,docker
from trialproof.graph.store import NODE,SDK
from trialproof.local import Llama
from trialproof.models import server
from trialproof.snapshot import load
from .isolation import isolated
from .report import digest,report
from .run import stratified


def read(path):
    return json.loads(Path(path).read_text())


def save(path,value):
    temp=path.with_suffix(".tmp")
    temp.write_text(canonical(value))
    temp.replace(path)


def new():
    path=Path("runs")/("tp-"+uuid4().hex)
    path.mkdir(parents=True)
    return path


def now():
    return datetime.now(timezone.utc).isoformat()


def source(split):
    base=Path("data")/DIGEST
    return base/"public"/(split+".sqlite"), base/"scorer"/(split+".json")


def revision():
    return subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()


def spec(width,k,limit=2048):
    config=read("configs/dev.json")
    return dict(width=width,k=k,limit=limit,depth=config["graph_depth"],cap=config["graph_cap"])


@contextmanager
def serving(log):
    try:
        Llama()
    except OSError:
        with log.open("x") as out:
            proc=subprocess.Popen(server(),stdout=out,stderr=subprocess.STDOUT)
            try:
                for _ in range(120):
                    if proc.poll() is not None:
                        raise RuntimeError("local model failed to start")
                    try:
                        Llama()
                        break
                    except OSError:
                        time.sleep(1)
                else:
                    raise RuntimeError("local model readiness timeout")
                yield
            finally:
                proc.terminate()
                proc.wait(timeout=30)
    else:
        yield


@contextmanager
def fresh_index(split,fixtures=(),bolt=17689,health=19092):
    index=new()
    manifest=dict(split=split,status="building",sdk=SDK,node=NODE,started=now(),revision=revision())
    path=index/"manifest.json"
    save(path,manifest)
    cid=None
    try:
        cid=launch(index.name,bolt,health)
        ready(health)
        manifest.update(image=docker("inspect","--format","{{.Image}}",index.name))
        isolated(source(split)[0],index,"build",index.name,*fixtures)
        manifest.update(status="ready",ended=now(),metrics=read(index/"ingest.json"))
        save(path,manifest)
        yield index
    except BaseException as exc:
        if manifest["status"]!="ready":
            manifest.update(status="failed",error=type(exc).__name__,ended=now())
            save(path,manifest)
        raise
    finally:
        if cid:
            docker("stop",index.name)


def batch(index,split,ids,variants,arms,purpose):
    public,key=source(split)
    q,_=load(public)
    if (split=="test" and (len(ids)!=500 or set(ids)!=q.keys())) or len(set(ids))!=len(ids):
        raise ValueError("scope mismatch")
    work=new()
    manifest=dict(status="running",started=now(),split=split,ids=sorted(ids),arms=arms,
                  variants=variants,archive=DIGEST,revision=revision(),index=index.name,purpose=purpose,
                  input_sha256=digest(public),sdk=SDK,node=NODE,model=read("configs/local.json"),
                  hardware=platform.platform(),cpu=platform.processor(),threads=os.cpu_count(),
                  graph_build=read(index/"ingest.json"),build_usd={arm:"0" for arm in arms},
                  official=True)
    save(work/"manifest.json",manifest)
    print("Starting",purpose,work,flush=True)
    # Only the plan, flat SDK return values, and public inputs may enter inference.
    scratch=work/"inference"
    scratch.mkdir()
    plan={k:manifest[k] for k in ("ids","arms","variants")}
    save(scratch/"plan.json",plan)
    try:
        with serving(work/"server.log"):
            isolated(public,scratch,"predict",index.name,index=index)
        manifest.update(status="predicted",predicted=now(),embedding_seconds=read(scratch/"embedding.json"))
        save(work/"manifest.json",manifest)
        for name in variants:
            for arm in arms:
                records=[json.loads(s)["uid"] for s in (scratch/name/(arm+".jsonl")).read_text().splitlines()]
                if sorted(records)!=sorted(ids):
                    raise ValueError("incomplete or duplicate predictions")
        manifest.update(key_sha256=digest(key))
        gold=read(key)
        selected={uid:q[uid] for uid in sorted(ids)}
        results={}
        for name,setting in variants.items():
            run=Path("runs")/(work.name+"-"+name)
            (scratch/name).rename(run)
            sub={**manifest,"setting":setting,"batch":work.name}
            save(run/"manifest.json",sub)
            data=report(run,selected,gold,run/"report")
            sub.update(status="complete",finished=now())
            save(run/"manifest.json",sub)
            results[name]=run.name
            print(run,(run/"report/report.md").read_text(),flush=True)
        manifest.update(status="complete",children=results,finished=now())
        save(work/"manifest.json",manifest)
        return results
    except BaseException as exc:
        manifest.update(status="incomplete",error=type(exc).__name__,finished=now())
        save(work/"manifest.json",manifest)
        raise


def smoke():
    fixtures=read("configs/fixtures.json")
    with fresh_index("dev",fixtures,17686,19089) as index:
        result=batch(index,"dev",fixtures,{"fixtures":spec(1,8)},["V","G"],"smoke")
    run=Path("runs")/result["fixtures"]
    for path in sorted((run/"traces").glob("*.json")):
        trace=read(path)
        if trace["result"] is None:
            raise RuntimeError("invalid fixture")
        print(trace["uid"],trace["arm"],trace["result"]["display"],trace["result"]["answer"]["explanation"],
              "rows",[r["index"] for r in trace["result"]["citations"].values()],
              "paths",sum(len(v["paths"]) for v in trace["paths"].values()),"USD",[a["usd"] for a in trace["attempts"]])


def matrix(index):
    q,_=load(source("dev")[0])
    config=read("configs/dev.json")
    ids=stratified(q,config["smoke_size"],config["seed"])
    variants={f"w{width}k{k}":spec(width,k) for width in config["windows"] for k in config["top_k"]}
    return batch(index,"dev",ids,variants,["V","G"],"dev-matrix")

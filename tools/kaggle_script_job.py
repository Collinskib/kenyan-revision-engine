#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import shutil
import time
from pathlib import Path

import requests

ROOT=Path(__file__).resolve().parents[1]
TEMPLATE=ROOT/"kaggle"/"script_worker"


class KernelFailedError(RuntimeError):
    pass


def load_api():
    token=os.environ.get("KAGGLE_API_TOKEN")
    token_file=Path.home()/".kaggle"/"access_token"
    if token:
        os.environ["KAGGLE_API_TOKEN"]=token.strip()
    elif token_file.exists():
        os.environ["KAGGLE_API_TOKEN"]=token_file.read_text().strip()
    if not os.environ.get("KAGGLE_API_TOKEN"):
        raise RuntimeError("KAGGLE_API_TOKEN is not set and ~/.kaggle/access_token is missing")
    try:
        from kaggle.api.kaggle_api_extended import KaggleApi
    except ModuleNotFoundError as exc:
        raise RuntimeError("install kaggle and six before using this tool") from exc
    api=KaggleApi()
    api.authenticate()
    return api


def prepare(topic:str,dest:Path) -> Path:
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(TEMPLATE,dest)
    script=dest/"character_play_script.py"
    text=script.read_text()
    if "__TOPIC__" not in text:
        raise RuntimeError("kernel template topic placeholder missing")
    script.write_text(text.replace("__TOPIC__",topic.replace('"','')),"utf-8")
    return dest


def kernel_slug(folder:Path) -> str:
    meta=json.loads((folder/"kernel-metadata.json").read_text())
    return meta["id"]


def push(topic:str,work:Path) -> str:
    folder=prepare(topic,work/"kernel")
    api=load_api()
    api.kernels_push(str(folder))
    slug=kernel_slug(folder)
    print(json.dumps({"pushed":slug,"topic":topic},indent=2))
    return slug


def wait(slug:str,timeout_minutes:int,poll_seconds:int) -> str:
    api=load_api()
    deadline=time.time()+timeout_minutes*60
    transport_errors=0
    while time.time()<deadline:
        try:
            response=api.kernels_status(slug)
            transport_errors=0
        except (requests.exceptions.ConnectionError,requests.exceptions.Timeout) as exc:
            transport_errors+=1
            print(f"status polling network error {transport_errors}/6: {exc}",flush=True)
            if transport_errors>=6:
                raise RuntimeError(f"could not poll Kaggle status reliably: {exc}") from exc
            time.sleep(min(30,5*transport_errors))
            continue
        status=str(response.status).split(".")[-1].upper()
        failure=(getattr(response,"failure_message","") or getattr(response,"failureMessage","") or "")
        print(f"{slug}: {status}",flush=True)
        if status=="COMPLETE":
            return status
        if status in {"ERROR","CANCEL_REQUESTED","CANCEL_ACKNOWLEDGED"}:
            raise KernelFailedError(f"Kaggle kernel failed with {status}: {failure}")
        time.sleep(poll_seconds)
    raise TimeoutError(f"Kaggle kernel did not complete within {timeout_minutes} minutes")


def download(slug:str,out_dir:Path) -> list[str]:
    api=load_api()
    out_dir.mkdir(parents=True,exist_ok=True)
    last=None
    for attempt in range(1,4):
        try:
            files,status=api.kernels_output(slug,str(out_dir),force=True,quiet=False)
            print(json.dumps({"downloaded":files,"status":status},indent=2))
            return files
        except Exception as exc:
            last=exc
            print(f"output download attempt {attempt} failed: {exc}",flush=True)
            time.sleep(5*attempt)
    raise RuntimeError(f"could not download Kaggle output after retries: {last}")


def main():
    ap=argparse.ArgumentParser()
    sub=ap.add_subparsers(dest="command",required=True)
    p=sub.add_parser("push")
    p.add_argument("--topic",default="soil erosion")
    p.add_argument("--work",default="data/kaggle-script-worker")
    w=sub.add_parser("wait")
    w.add_argument("slug")
    w.add_argument("--timeout-minutes",type=int,default=45)
    w.add_argument("--poll-seconds",type=int,default=45)
    d=sub.add_parser("download")
    d.add_argument("slug")
    d.add_argument("--out",default="data/kaggle-script-output")
    r=sub.add_parser("run")
    r.add_argument("--topic",default="soil erosion")
    r.add_argument("--work",default="data/kaggle-script-worker")
    r.add_argument("--out",default="data/kaggle-script-output")
    r.add_argument("--timeout-minutes",type=int,default=45)
    args=ap.parse_args()
    if args.command=="push":
        push(args.topic,Path(args.work))
    elif args.command=="wait":
        wait(args.slug,args.timeout_minutes,args.poll_seconds)
    elif args.command=="download":
        download(args.slug,Path(args.out))
    elif args.command=="run":
        slug=push(args.topic,Path(args.work))
        try:
            wait(slug,args.timeout_minutes,45)
        except KernelFailedError:
            try:
                download(slug,Path(args.out))
            except Exception as download_error:
                print(f"debug output download also failed: {download_error}",flush=True)
            raise
        download(slug,Path(args.out))
        candidate=Path(args.out)/"episode.json"
        nested=Path(args.out)/"output"/"episode.json"
        if not candidate.exists() and nested.exists():
            shutil.copy2(nested,candidate)
        if not candidate.exists():
            raise RuntimeError("Kaggle output did not contain episode.json")
        print(json.dumps({"episode":str(candidate)},indent=2))


if __name__=="__main__":
    main()

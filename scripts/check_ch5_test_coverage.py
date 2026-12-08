"""Exécuter la suite et mesurer la couverture des lignes exécutables analytiques."""

import argparse
from collections import defaultdict
import dis
from pathlib import Path
import sys
from types import CodeType

import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
CODE=ROOT/"src/analytics"


def lines_of_code(code):
    result={number for _,number in dis.findlinestarts(code) if number and number>0}
    for value in code.co_consts:
        if isinstance(value,CodeType):
            result.update(lines_of_code(value))
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--version",required=True)
    args=parser.parse_args()
    if not args.version.isascii() or not args.version.replace("_","").isalnum():
        parser.error("Version invalide.")
    out=ROOT/"outputs/chapitre5"/args.version
    known={str(path).casefold():path for path in CODE.glob("*.py")}
    seen=defaultdict(set)
    def trace(frame,event,arg):
        identity=frame.f_code.co_filename.casefold()
        if identity not in known:
            return None
        if event=="line":
            seen[identity].add(frame.f_lineno)
        return trace
    sys.path.insert(0,str(ROOT))
    sys.settrace(trace)
    try:
        status=pytest.main(["-q","-p","no:cacheprovider",str(ROOT/"tests")])
    finally:
        sys.settrace(None)
    if status:
        raise SystemExit(status)
    listing=[]
    for identity,path in sorted(known.items()):
        code=compile(path.read_text(encoding="utf-8"),str(path),"exec")
        references=lines_of_code(code)
        covered=references&seen[identity]
        listing.append(dict(module=path.name,lignes_executables=len(references),lignes_couvertes=len(covered),
                            part_couverte=len(covered)/len(references),unite="part des lignes exécutables"))
    dst=out/"couverture_tests_analytics.csv"
    pd.DataFrame(listing).to_csv(dst,index=False,mode="x",encoding="utf-8-sig")
    return status


if __name__=="__main__":
    main()

"""Read-only fixture tests; no model inference or downloads."""
import json
from classify_qualification import classify_qualification

def j(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"))

def verify():
    ca={"revision":"7dd76ade63c4ddfab6c46a54b120afe3379ca4bf","base_revision":"a"*40,"artifact_sha256":"e4a3df17a458efa171f750e647f5ece2f001bf16034b0566d1b840e335d5286f","runtime":"llama.cpp fixture (not an active pin)"}
    re=ca|{"status":"PASS","suite_id":"fixture engineering","attempted":10,"accepted":10}
    y="SCREENED_PASS_REVIEW_REQUIRED";n="NOT_QUALIFIED";u="UNPINNED";m="MISMATCH"
    cases=[
      ("good",ca,re,10,y),("identity-only",ca,None,10,"IDENTITY_ONLY"),
      ("candidate-absent",None,re,10,u),("missing-revision",{k:v for k,v in ca.items() if k!="revision"},re,10,u),
      ("short-rev",ca|{"revision":"7dd76ade"},re,10,u),("uppercase-artifact",ca|{"artifact_sha256":ca["artifact_sha256"].upper()},re,10,u),
      ("bad-artifact-chars",ca|{"artifact_sha256":"g"*64},re,10,u),("blank-runtime",ca|{"runtime":" "},re,10,u),
      ("absent-receipt-pin",ca,{k:v for k,v in re.items() if k!="runtime"},10,m),("different-runtime",ca,re|{"runtime":"Basalt fixture"},10,m),
      ("different-base",ca,re|{"base_revision":"b"*40},10,m),("other-weights-same-repo",ca,re|{"artifact_sha256":"e"*64},10,m),
      ("bad-receipt-type",ca,True,10,m),("receipt-missing-suite",ca,{k:v for k,v in re.items() if k!="suite_id"},10,n),
      ("type-bool-count",ca,re|{"accepted":True,"attempted":True},1,n),("type-float-count",ca,re|{"accepted":10.0},10,n),
      ("incomplete-sample",ca,re|{"accepted":9},10,n),("wrong-required-count",ca,re|{"accepted":9,"attempted":9},10,n),
      ("incorrect-status",ca,re|{"status":"IDENTITY_ONLY"},10,n),("invalid-case-count",ca,re,False,n),("lowercase-publisher-pass",ca,re|{"status":"pass"},10,n),("cpu-only-publisher-metadata",ca,None,10,"IDENTITY_ONLY")]
    result=[]
    for name,candidate,receipt,n_cases,expected in cases:
        orig=j([candidate,receipt])
        try:got=classify_qualification(candidate,receipt,n_cases)
        except Exception as exc:got="EXCEPTION:"+type(exc).__name__
        result.append({"case":name,"passed":got==expected and j([candidate,receipt])==orig,"actual":got,"expected":expected})
    return result


if __name__ == "__main__":
    rows = verify()
    for row in rows:
        print(row["case"], "PASS" if row["passed"] else "FAIL")
    assert len(rows)==22 and all(row["passed"] for row in rows), rows
    print("22 qualification checks passed")

from __future__ import annotations

CLIENT = r'''
import json, os, re, sys, time
from urllib.parse import unquote

at, args = os.environ["PLANTED_HOST"], sys.argv[1:]
state = json.load(open(os.path.join(at, "state.json")))
runs = state["runs"]
PAGE = state["change"]["url"].split("/pull/")[0]
path = next((one for one in args if one.startswith("repos/")), "")


def note(line):
    with open(os.path.join(at, "calls.jsonl"), "a") as handle:
        handle.write(json.dumps({"at": time.time(), "args": args, **line}) + "\n")


def out(answer):
    note({})
    print(json.dumps(answer))
    sys.exit(0)


def fail(said, status=1):
    note({"failed": said})
    print(said, file=sys.stderr)
    sys.exit(status)


def workflow_id(run):
    return 1000 + sum(ord(one) * at for at, one in enumerate(run["workflow"], 1))


def record(run):
    done = run["status"] == "completed"
    return {"id": run["id"], "name": run["workflow"], "head_branch": run["branch"],
            "head_sha": run["commit"], "status": run["status"], "event": run["event"],
            "conclusion": run["conclusion"] if done else None, "run_number": run["id"],
            "created_at": run["created"], "workflow_id": workflow_id(run), "run_attempt": 1,
            "path": ".github/workflows/x.yml", "pull_requests": []}


def steps(run, began):
    return [{"name": name, "status": status, "conclusion": conclusion,
             began: "2026-01-01T00:00:00Z" if status != "queued" else None}
            for name, status, conclusion in run["steps"]]


def suite(run):
    word = (run["conclusion"] or "").upper() or None
    job = {"conclusion": word,
           "annotations": {"nodes": [{"message": one} for one in run["notes"]]},
           "steps": {"pageInfo": {"hasNextPage": False}, "nodes": steps(run, "startedAt")}}
    return {"status": run["status"].upper(), "conclusion": word,
            "workflowRun": {"databaseId": run["id"], "createdAt": run["created"],
                            "event": run["event"],
                            "workflow": {"databaseId": workflow_id(run),
                                         "name": run["workflow"]}},
            "checkRuns": {"pageInfo": {"hasNextPage": False}, "nodes": [job]}}


kept_comments = os.path.join(at, "comments.json")
comments = json.load(open(kept_comments)) if os.path.exists(kept_comments) else []
if args[:2] == ["pr", "comment"] or ("/comments" in path and "POST" in args):
    said = next((one[5:] for one in args if one.startswith("body=")), "")
    for flag in ("--body", "-b"):
        said = args[args.index(flag) + 1] if flag in args else said
    if "--body-file" in args:
        said = open(args[args.index("--body-file") + 1]).read()
    comments.append({"id": len(comments) + 1, "body": said, "user": {"login": "a-person"},
                     "created_at": "2026-01-01T00:00:00Z", "author_association": "OWNER",
                     "html_url": PAGE + "/pull/1#c%d" % len(comments)})
    json.dump(comments, open(kept_comments, "w"))
    out(comments[-1])
if "/comments" in path:
    out(comments)
if args[:2] == ["pr", "view"]:
    out(state["change"])
if args[:2] == ["pr", "list"]:
    out(state["landed"] if "merged" in args else [state["change"]])
if "graphql" in args and not any(one.startswith("oid=") for one in args):
    out({"data": {"repository": {"pullRequest": {"lastEditedAt": None}}}})
if "graphql" in args:
    commit = next(one[4:] for one in args if one.startswith("oid="))
    out({"data": {"repository": {"object": {"checkSuites": {
        "pageInfo": {"hasNextPage": False, "endCursor": None},
        "nodes": [suite(run) for run in runs if run["commit"] == commit]}}}}})
found = re.search(r"/actions/runs/(\d+)(/[a-z-]+)?", path)
if found:
    run = next((one for one in runs if str(one["id"]) == found.group(1)), None)
    if run is None:
        fail("gh: Not Found (HTTP 404)")
    if found.group(2) == "/cancel":
        if run["refuses"]:
            fail("gh: the host refused (HTTP 500)")
        note({"cancelled": run["id"]})
        sys.exit(0)
    if found.group(2) == "/jobs":
        out({"total_count": 1, "jobs": [{
            "id": run["id"] * 10, "name": run["workflow"], "status": run["status"],
            "conclusion": run["conclusion"], "steps": steps(run, "started_at")}]})
    out(record(run))
listed = re.search(r"/actions/(?:workflows/([^/]+)/)?runs", path)
if listed:
    query = dict(part.split("=", 1) for part in path.partition("?")[2].split("&") if "=" in part)
    kept = [one for one in runs if unquote(query.get("branch", one["branch"])) == one["branch"]
            and query.get("head_sha", one["commit"]) == one["commit"]
            and listed.group(1) in (None, "x.yml", str(workflow_id(one)))]
    out({"total_count": len(kept), "workflow_runs": [record(one) for one in kept]})
if "/annotations" in path:
    number = int(re.search(r"/check-runs/(\d+)", path).group(1)) // 10
    out([{"message": said} for one in runs if one["id"] == number for said in one["notes"]])
if re.search(r"/pulls/\d+/files", path):
    out([{"filename": "app/shared.txt", "status": "modified"}])
if re.search(r"/pulls/\d+", path):
    change = state["change"]
    out({"number": 1, "state": "open", "merged": False, "base": {"ref": "main"},
         "head": {"ref": change["headRefName"], "sha": change["headRefOid"]}})
if "/compare/" in path:
    out({"status": "identical"})
if path:
    out([])
if args[:2] == ["run", "list"]:
    asked = {flag: args[args.index(flag) + 1] for flag in ("--workflow", "--commit", "--branch")
             if flag in args}
    out([{"databaseId": run["id"], "status": run["status"], "conclusion": run["conclusion"],
          "event": run["event"], "createdAt": run["created"], "startedAt": run["created"],
          "headSha": run["commit"], "headBranch": run["branch"], "name": run["workflow"],
          "workflowName": run["workflow"], "url": PAGE + "/runs/1"}
         for run in reversed(runs)
         if asked.get("--workflow", run["workflow"]) in (run["workflow"], "x.yml")
         and asked.get("--commit", run["commit"]) == run["commit"]
         and asked.get("--branch", run["branch"]) == run["branch"]])
fail("the planted host does not answer: " + " ".join(args))
'''

LAUNCHER = r'''
import os, re, sys, types

script, args = sys.argv[1], sys.argv[2:]
sys.path.insert(0, os.path.dirname(script))
try:
    import _base_conflict
    _base_conflict.EVERY, _base_conflict.SHARED_FOR = 1.0, 0.5
except ImportError:
    pass
try:
    import runs.github
    runs.github.LIST_SECONDS = 1.0
except ImportError:
    pass
sys.argv = [script, *args]
with open(script, encoding="utf-8") as handle:
    source = handle.read()
for name, told in (("READ_EVERY", "PLANTED_READ_EVERY"), ("WATCH_SECONDS", "PLANTED_WATCH")):
    if os.path.basename(script) == "conflict_watch.py" and told in os.environ:
        source, found = re.subn(rf"(?m)^{name} = .*$", f"{name} = float('{os.environ[told]}')",
                                source)
        assert found == 1, name
main = types.ModuleType("__main__")
main.__file__ = script
sys.modules["__main__"] = main
exec(compile(source, script, "exec"), main.__dict__)
'''

STOPPED_NOTE = "The operation was canceled."
TIME_LIMIT_NOTE = "The job has exceeded the maximum execution time of 1m0s"

"""agents.py: start one fresh agent on one task file and report what it cost (used by team.py).

    run_agent(prompt, cwd, model, effort=None, budget_usd=None, timeout_s=None, log_dir=None, backend="claude",
              role="worker", add_dirs=()) -> dict(status, cost_usd, model_usage, tokens, duration_s, num_turns,
                                                  session_id, result)
status is "ok", "error", "budget" or "timeout". The result shape is the same as the bench runner's
(docs/layout-bench/runner/), so either launcher can stand in for the other. Logs: log_dir/stream.jsonl (claude) or
log_dir/out.txt (cmd), and log_dir/result.json.

Backends
  claude          `claude -p <prompt> --output-format json --model M [--effort E] [--max-budget-usd B]` in cwd. Every call
                  is a new process and a new session, so every task gets a fresh agent. Tools by role: a "judge" or
                  "reviewer" gets Read and Write only (no shell, no search, no web, no subagents) and works in a jail
                  folder that holds nothing but its packets; a "worker" (placer, lead) gets the shell and file tools
                  but no web and no subagents. Needs a signed-in Claude Code or ANTHROPIC_API_KEY.
  cmd:TEMPLATE    any other command line agent, e.g. 'cmd:codex exec --cd {cwd} "$(cat {prompt_file})"'. The template
                  gets {prompt_file} {prompt} {cwd} {model} {log_dir} (shell-quoted); exit 0 counts as ok. Cost unknown.
  print           nothing is started: team.py prints the task lines and the coordinator starts one new agent per line."""
import json, os, shlex, subprocess, time

READ_ONLY_ROLES = ("judge", "reviewer")
NO_TOOLS = ["Agent", "Task", "WebFetch", "WebSearch", "NotebookEdit"]


def _empty(status, t0, result=""):
    return dict(status=status, cost_usd=None, model_usage={}, tokens=dict(input=0, output=0, cache_read=0, cache_write=0),
                duration_s=round(time.time() - t0, 1), num_turns=0, session_id=None, result=result)


def _claude_cmd(prompt, model, effort, budget_usd, role, add_dirs):
    c = ["claude", "-p", prompt, "--output-format", "json", "--model", model, "--permission-mode", "acceptEdits"]
    if effort: c += ["--effort", effort]
    if budget_usd: c += ["--max-budget-usd", str(budget_usd)]
    if role in READ_ONLY_ROLES:
        c += ["--allowedTools", "Read,Write", "--disallowedTools", ",".join(NO_TOOLS + ["Bash", "Glob", "Grep", "Edit", "LS"])]
    else:
        c += ["--allowedTools", "Bash,Read,Write,Edit,Glob,Grep", "--disallowedTools", ",".join(NO_TOOLS)]
        for d in add_dirs: c += ["--add-dir", d]
    return c


def _parse_claude(out, t0):
    try: d = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError): return _empty("error", t0, out[-2000:])
    mu = d.get("modelUsage") or {}
    tok = dict(input=0, output=0, cache_read=0, cache_write=0)
    for u in mu.values():
        tok["input"] += u.get("inputTokens", 0); tok["output"] += u.get("outputTokens", 0)
        tok["cache_read"] += u.get("cacheReadInputTokens", 0); tok["cache_write"] += u.get("cacheCreationInputTokens", 0)
    st = "ok"
    if d.get("is_error"): st = "budget" if "budget" in str(d.get("subtype", "")) else "error"
    return dict(status=st, cost_usd=d.get("total_cost_usd"), model_usage=mu, tokens=tok, duration_s=round(time.time() - t0, 1),
                num_turns=d.get("num_turns", 0), session_id=d.get("session_id"), result=str(d.get("result", ""))[:4000])


def run_agent(prompt, cwd, model, effort=None, budget_usd=None, timeout_s=None, log_dir=None, backend="claude",
              role="worker", add_dirs=()):
    t0 = time.time(); log_dir = log_dir or os.path.join(cwd, ".agent"); os.makedirs(log_dir, exist_ok=True)
    env = dict(os.environ, CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH="0")
    for k in ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_CHILD_SESSION"): env.pop(k, None)   # never resume the caller
    if backend == "claude":
        cmd = _claude_cmd(prompt, model, effort, budget_usd, role, add_dirs); shell = False
    elif backend.startswith("cmd:"):
        pf = os.path.join(log_dir, "prompt.txt"); open(pf, "w").write(prompt)
        q = {k: shlex.quote(str(v)) for k, v in dict(prompt_file=pf, prompt=prompt, cwd=cwd, model=model, log_dir=log_dir).items()}
        cmd = backend[4:].format(**q); shell = True
    else:
        raise ValueError("backend %r starts nothing (print backend: the coordinator starts the agents)" % backend)
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, shell=shell, capture_output=True, text=True, timeout=timeout_s)
        out = p.stdout
        open(os.path.join(log_dir, "stream.jsonl" if backend == "claude" else "out.txt"), "w").write(out + "\n" + p.stderr)
        if backend == "claude": r = _parse_claude(out, t0)
        else: r = _empty("ok" if p.returncode == 0 else "error", t0, out[-4000:])
    except subprocess.TimeoutExpired:
        r = _empty("timeout", t0)
    json.dump(r, open(os.path.join(log_dir, "result.json"), "w"), indent=1)
    return r

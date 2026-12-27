"""bench.py: paired, repeated, cost-logged layout bench runs on one pinned kit commit.

  bench.py plan <study> --kit <git ref> --arms <name>=<backend>:<model>[:<effort>][@<git ref>],... [--boards b1,...]
           [--reps 3] [--prompt <template>] [--budget-usd 60] [--wave-size 6] [--seed 1]
      Resolves each git ref to a full commit (an arm's own @ref, else --kit) and makes one leak-free checkout per run (make_checkout.sh at that
      commit) in <study>/<arm>-r<rep>/<board>/, each with its prompt.txt (the template with @D@ folder, @B@ board,
      @P@ run prefix filled in; nothing else differs between arms). Writes <study>/manifest.json: kit commit,
      prompt sha256, arms, runs, and waves. A wave holds whole pairs (every arm on the same board and repeat), so
      both sides of a comparison share the machine at the same time; wave order is shuffled with --seed.
      Backends: "cli" = this script starts `claude -p` (real cost, hard budget cap); "agent" = the lead starts
      each run with its Agent tool and records the usage block with `record` (no cost: the Agent tool does not
      report spend).
  bench.py show <study> [--wave N]          the runs of a wave: id, backend, model, prompt file, state
  bench.py launch <study> --wave N          cli backend: start every cli run of wave N at once, each pinned to its
                                            own cores (taskset), wait, write <run dir>/agent/result.json
  bench.py record <study> <run id> [--start now] [--tokens N] [--tool-uses N] [--duration-ms N] [--status ok|error]
           [--final-run NAME]               agent backend: mark a run started (--start now, just before the lead
                                            starts it) and store the Agent tool's usage block when it ends. That block
                                            has no cost: cost is measured only by the cli backend.
  bench.py grade <study> [--wave N] [--jobs 2]
                                            the lead's regrade of every finished run (suite/lead_grade.sh, with the
                                            full repository kit), final run = the newest run folder with clean.kicad_pcb
                                            unless the run's agent/final_run.txt names one
  bench.py collect <study>                  <study>/runs.tsv (one row per run: arm, board, rep, gate, margins, pct,
                                            minutes, tokens, cost_usd) and the stats.py report in
                                            <study>/STATS.md

Standard library only. Logs: <run dir>/agent/{prompt.txt,stream.jsonl,result.json,usage.json}."""
import hashlib, json, os, random, shlex, subprocess, sys, time, datetime, csv, math

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
SUITE = os.path.join(HERE, '..', 'suite')
BOARDS = ['pdtap', 'hbridge', 'sensor', 'usbdev', 'hvboost']


def now(): return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def sh(cmd, **kw): return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, **kw)


def opts(argv, flags):
    o, pos, i = {}, [], 0
    while i < len(argv):
        if argv[i] in flags: o[argv[i]] = argv[i + 1]; i += 2
        else: pos.append(argv[i]); i += 1
    return o, pos


def load(study): return json.load(open(os.path.join(study, 'manifest.json')))


def save(study, m):
    p = os.path.join(study, 'manifest.json'); json.dump(m, open(p + '.tmp', 'w'), indent=1); os.replace(p + '.tmp', p)


def run_dir(study, r): return os.path.join(study, '%s-r%d' % (r['arm'], r['rep']), r['board'])


def state(study, r):
    a = os.path.join(run_dir(study, r), 'agent')
    if os.path.exists(os.path.join(run_dir(study, r), 'lead_grade', 'gate.json')): return 'graded'
    if os.path.exists(os.path.join(a, 'result.json')): return 'done'
    u = J(os.path.join(a, 'usage.json'))
    if u and (u.get('end_utc') or u.get('status')): return 'done'
    if u or os.path.exists(os.path.join(a, 'started')): return 'running'
    return 'planned'


def make_checkout(d, kit, board):
    """the bench checkout at <kit>, made by that commit's own make_checkout.sh (an older kit can need its own
    version of the script; main's can fail on it), run from a throwaway worktree of the lead repository."""
    wt = os.path.join('/tmp', 'bench-wt-' + kit[:12])
    if not os.path.exists(os.path.join(wt, 'docs', 'layout-bench', 'make_checkout.sh')):
        sh(['git', '-C', REPO, 'worktree', 'add', '--detach', wt, kit])
    return sh(['bash', os.path.join(wt, 'docs', 'layout-bench', 'make_checkout.sh'), d, kit, '--board=' + board])


def plan(argv):
    o, pos = opts(argv, {'--kit', '--arms', '--boards', '--reps', '--prompt', '--budget-usd', '--wave-size', '--seed'})
    study = os.path.abspath(pos[0])
    if os.path.exists(os.path.join(study, 'manifest.json')): sys.exit('%s already has a manifest' % study)
    def pin(ref):
        k = sh(['git', '-C', REPO, 'rev-parse', ref + '^{commit}']).stdout.strip()
        if not k: sys.exit('no such commit: %s' % ref)
        return k
    kit = pin(o.get('--kit', 'HEAD')); arms = []
    for spec in o['--arms'].split(','):
        name, rest = spec.split('='); rest, _, ref = rest.partition('@'); parts = rest.split(':')
        arms.append(dict(name=name, backend=parts[0], model=parts[1], effort=parts[2] if len(parts) > 2 and parts[2] else None,
                         kit=pin(ref) if ref else kit))
    boards = o.get('--boards', ','.join(BOARDS)).split(','); reps = int(o.get('--reps', 3))
    tmpl_path = o.get('--prompt', os.path.join(SUITE, 'prompt.txt')); tmpl = open(tmpl_path).read()
    os.makedirs(study, exist_ok=True)
    runs = []
    for rep in range(1, reps + 1):
        for b in boards:
            for ai, a in enumerate(arms):
                r = dict(id='%s-r%d-%s' % (a['name'], rep, b), arm=a['name'], board=b, rep=rep, pair='%s-r%d' % (b, rep),
                         prefix='%s%s%d%d_' % (b[:2], 'abcdefgh'[ai], rep, 0))
                d = run_dir(study, r)
                out = make_checkout(d, a['kit'], b)
                if out.returncode: sys.exit('checkout failed for %s:\n%s%s' % (r['id'], out.stdout, out.stderr))
                p = tmpl.replace('@D@', d).replace('@B@', b).replace('@P@', r['prefix'])
                open(os.path.join(d, 'prompt.txt'), 'w').write(p)
                runs.append(r); print('%s: %s' % (r['id'], out.stdout.strip().splitlines()[-1][:120]))
    pairs = sorted({r['pair'] for r in runs}); rng = random.Random(int(o.get('--seed', 1))); rng.shuffle(pairs)
    per = max(1, int(o.get('--wave-size', 6)) // len(arms))
    waves = [pairs[i:i + per] for i in range(0, len(pairs), per)]
    for r in runs: r['wave'] = next(i + 1 for i, w in enumerate(waves) if r['pair'] in w)
    m = dict(created=now(), kit=kit, kit_ref=o['--kit'], prompt_template=os.path.relpath(tmpl_path, REPO) if tmpl_path.startswith(REPO) else tmpl_path,
             prompt_sha256=hashlib.sha256(tmpl.encode()).hexdigest(), budget_usd=float(o.get('--budget-usd', 60)),
             arms=arms, boards=boards, reps=reps, seed=int(o.get('--seed', 1)), waves=len(waves), runs=runs,
             leakscan='checked by make_checkout.sh per run')
    save(study, m)
    print('study %s: %d runs, %d waves, kit %s' % (study, len(runs), len(waves), kit[:7]))


def show(argv):
    o, pos = opts(argv, {'--wave'}); study = os.path.abspath(pos[0]); m = load(study); arms = {a['name']: a for a in m['arms']}
    for r in m['runs']:
        if '--wave' in o and r['wave'] != int(o['--wave']): continue
        a = arms[r['arm']]
        print('\t'.join([str(r['wave']), r['id'], a['backend'], a['model'], a['effort'] or '-', state(study, r),
                         os.path.join(run_dir(study, r), 'prompt.txt')]))


def cli_cmd(m, a, prompt):
    c = ['claude', '-p', prompt, '--output-format', 'stream-json', '--verbose', '--model', a['model'],
         '--max-budget-usd', str(m['budget_usd']), '--dangerously-skip-permissions', '--no-session-persistence',
         # the bench rules, enforced instead of asked for: no sub-agents, no web
         '--disallowedTools', 'Task', 'Agent', 'WebSearch', 'WebFetch']
    if a['effort']: c += ['--effort', a['effort']]
    return c


def parse_result(path):
    """the last "result" message of a stream-json log (or a plain json result) -> usage dict"""
    res = None
    for line in open(path):
        line = line.strip()
        if not line: continue
        try: j = json.loads(line)
        except ValueError: continue
        if j.get('type') == 'result': res = j
    if res is None: return dict(status='error', error='no result message')
    tok = dict(input=0, output=0, cache_read=0, cache_write=0)
    for mu in (res.get('modelUsage') or {}).values():
        tok['input'] += mu.get('inputTokens', 0); tok['output'] += mu.get('outputTokens', 0)
        tok['cache_read'] += mu.get('cacheReadInputTokens', 0); tok['cache_write'] += mu.get('cacheCreationInputTokens', 0)
    status = 'ok'
    if res.get('is_error'): status = 'error'
    if res.get('subtype') == 'error_max_budget_usd' or 'budget' in str(res.get('terminal_reason', '')): status = 'budget'
    return dict(status=status, cost_usd=res.get('total_cost_usd'), model_usage=res.get('modelUsage'), tokens=tok,
                duration_s=(res.get('duration_ms') or 0) / 1000, num_turns=res.get('num_turns'),
                session_id=res.get('session_id'), result=res.get('result'), terminal_reason=res.get('terminal_reason'))


def launch(argv):
    o, pos = opts(argv, {'--wave', '--timeout-h'}); study = os.path.abspath(pos[0]); m = load(study)
    arms = {a['name']: a for a in m['arms']}; w = int(o['--wave']); timeout = float(o.get('--timeout-h', 4)) * 3600
    todo = [r for r in m['runs'] if r['wave'] == w and arms[r['arm']]['backend'] == 'cli' and state(study, r) == 'planned']
    ncpu = os.cpu_count() or 1; per = max(1, ncpu // max(1, len(todo))); procs = []
    for i, r in enumerate(todo):
        d = run_dir(study, r); a = os.path.join(d, 'agent'); os.makedirs(a, exist_ok=True)
        prompt = open(os.path.join(d, 'prompt.txt')).read(); open(os.path.join(a, 'prompt.txt'), 'w').write(prompt)
        cpus = ','.join(str((i * per + k) % ncpu) for k in range(per))
        cmd = ['taskset', '-c', cpus] + cli_cmd(m, arms[r['arm']], prompt)
        open(os.path.join(a, 'started'), 'w').write(json.dumps(dict(start_utc=now(), cpus=cpus, cmd=[shlex.quote(x) for x in cmd[:6]] + ['...'])))
        log = open(os.path.join(a, 'stream.jsonl'), 'w')
        procs.append((r, a, time.time(), subprocess.Popen(cmd, cwd=d, stdout=log, stderr=subprocess.STDOUT)))
        print('started %s on cpus %s' % (r['id'], cpus))
    for r, a, t0, p in procs:
        try: p.wait(timeout=max(1, timeout - (time.time() - t0)))
        except subprocess.TimeoutExpired: p.kill(); p.wait()
        u = parse_result(os.path.join(a, 'stream.jsonl'))
        if time.time() - t0 >= timeout: u['status'] = 'timeout'
        u.update(backend='cli', model=arms[r['arm']]['model'], start_utc=json.load(open(os.path.join(a, 'started')))['start_utc'], end_utc=now())
        json.dump(u, open(os.path.join(a, 'result.json'), 'w'), indent=1)
        print('%s: %s, $%s' % (r['id'], u['status'], u.get('cost_usd')))


def record(argv):
    o, pos = opts(argv, {'--tokens', '--tool-uses', '--duration-ms', '--status', '--final-run', '--start', '--end'})
    study = os.path.abspath(pos[0]); m = load(study); r = next(x for x in m['runs'] if x['id'] == pos[1])
    arm = next(a for a in m['arms'] if a['name'] == r['arm']); a = os.path.join(run_dir(study, r), 'agent'); os.makedirs(a, exist_ok=True)
    up = os.path.join(a, 'usage.json'); u = json.load(open(up)) if os.path.exists(up) else dict(backend='agent', model=arm['model'])
    if '--start' in o: u['start_utc'] = o['--start'] if o['--start'] != 'now' else now()
    if '--end' in o: u['end_utc'] = o['--end'] if o['--end'] != 'now' else now()
    if '--tokens' in o:
        # the Agent tool's "subagent_tokens": about the size of the agent's context at its end (it stays near
        # 300 k whether a run took 20 minutes or 2 hours), not what the run spent. Kept as a rough size, never as cost.
        u['agent_tokens'] = int(o['--tokens'])
    if '--tool-uses' in o: u['tool_uses'] = int(o['--tool-uses'])
    if '--duration-ms' in o: u['duration_s'] = int(o['--duration-ms']) / 1000
    if '--status' in o: u['status'] = o['--status']
    if '--final-run' in o: open(os.path.join(a, 'final_run.txt'), 'w').write(o['--final-run'] + '\n')
    json.dump(u, open(up, 'w'), indent=1); print(json.dumps(u))


def final_run(d):
    f = os.path.join(d, 'agent', 'final_run.txt')
    if os.path.exists(f): return open(f).read().strip()
    best = None
    for n in os.listdir(os.path.join(d, 'runs')) if os.path.isdir(os.path.join(d, 'runs')) else []:
        p = os.path.join(d, 'runs', n, 'clean.kicad_pcb')
        if os.path.exists(p) and (best is None or os.path.getmtime(p) > best[0]): best = (os.path.getmtime(p), n)
    return best and best[1]


def grade(argv):
    o, pos = opts(argv, {'--wave', '--jobs'}); study = os.path.abspath(pos[0]); m = load(study)
    head = sh(['git', '-C', REPO, 'rev-parse', 'HEAD']).stdout.strip()
    dirty = bool(sh(['git', '-C', REPO, 'status', '--porcelain', '--', 'tools']).stdout.strip())
    for r in m['runs']:
        if '--wave' in o and r['wave'] != int(o['--wave']): continue
        if state(study, r) != 'done': continue
        d = run_dir(study, r); fr = final_run(d)
        if not fr: print('%s: no final board' % r['id']); continue
        env = dict(os.environ, LEAD_JOBS=o.get('--jobs', '2'))
        out = sh(['bash', os.path.join(SUITE, 'lead_grade.sh'), study, '%s-r%d' % (r['arm'], r['rep']), '%s=%s' % (r['board'], fr)], env=env)
        json.dump(dict(grader=head, grader_tools_dirty=dirty, final_run=fr, at=now()), open(os.path.join(d, 'lead_grade.meta.json'), 'w'))
        print(out.stdout.strip() or out.stderr.strip())


def last_write(d):
    """wall-clock end of a run: the newest file the subject wrote (its runs/ and PROGRESS.md). The Agent tool's
    duration restarts when the machine restarts and the agent resumes, and agents' own clock notes are not reliable."""
    t = 0
    for root, dirs, files in os.walk(os.path.join(d, 'runs')):
        for f in files: t = max(t, os.path.getmtime(os.path.join(root, f)))
    for f in ('PROGRESS.md', 'GAPS.md'):
        if os.path.exists(os.path.join(d, f)): t = max(t, os.path.getmtime(os.path.join(d, f)))
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc)


def J(p):
    try: return json.load(open(p))
    except Exception: return None


def collect(argv):
    study = os.path.abspath(argv[0]); m = load(study); arms = {a['name']: a for a in m['arms']}; rows = []
    for r in m['runs']:
        d = run_dir(study, r); a = os.path.join(d, 'agent')
        u = J(os.path.join(a, 'result.json')) or J(os.path.join(a, 'usage.json')) or {}
        g, s = J(os.path.join(d, 'lead_grade', 'gate.json')), J(os.path.join(d, 'lead_grade', 'score.json'))
        row = dict(study=os.path.basename(study), arm=r['arm'], model=arms[r['arm']]['model'], effort=arms[r['arm']]['effort'] or '',
                   kit=arms[r['arm']]['kit'][:7], board=r['board'], rep=r['rep'], wave=r['wave'], run=r['id'],
                   status=u.get('status', state(study, r)), gate=(g or {}).get('gate', 'not graded' if state(study, r) == 'done' else 'not run'))
        if s:
            mg = s.get('margins', {}); f = s.get('facts', {})
            wr = lambda dd: max([v['ratio'] for v in dd.values() if v.get('ratio') is not None] or [None], key=lambda x: -1 if x is None else x)
            row.update(pct=s.get('auto_pct'), total=s.get('total'), unconnected=f.get('unconnected'), drc=f.get('drc'),
                       loop=wr(mg.get('loops', {})), loss=(mg.get('loss') or {}).get('ratio'), rise=(mg.get('rise') or {}).get('ratio'),
                       noise=wr(mg.get('victims', {})))
        try:
            t0 = datetime.datetime.fromisoformat(u['start_utc'])
            t1 = datetime.datetime.fromisoformat(u['end_utc']) if u.get('end_utc') else last_write(d)
            row['minutes'] = round((t1 - t0).total_seconds() / 60)
        except Exception:
            if u.get('duration_s'): row['minutes'] = round(u['duration_s'] / 60)
        tk = sum((u.get('tokens') or {}).values()) or None
        row.update(tokens_k=round(tk / 1000) if tk else None, agent_tokens_k=round(u['agent_tokens'] / 1000) if u.get('agent_tokens') else None,
                   tool_uses=u.get('tool_uses') or u.get('num_turns'), cost_usd=u.get('cost_usd'))
        if u.get('status') in ('budget', 'timeout', 'error') and row['gate'] != 'pass': row['gate'] = 'fail (%s)' % u['status']
        rows.append(row)
    H = ['study', 'arm', 'model', 'effort', 'kit', 'board', 'rep', 'wave', 'run', 'status', 'gate', 'pct', 'total', 'unconnected', 'drc',
         'loop', 'loss', 'rise', 'noise', 'minutes', 'tokens_k', 'agent_tokens_k', 'tool_uses', 'cost_usd']
    with open(os.path.join(study, 'runs.tsv'), 'w') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n'); w.writerow(H)
        for row in rows: w.writerow(['' if row.get(h) is None else row.get(h) for h in H])
    names = [a['name'] for a in m['arms']]
    cmd = [sys.executable, os.path.join(HERE, 'stats.py'), os.path.join(study, 'runs.tsv'), '--json', os.path.join(study, 'stats.json')]
    if len(names) >= 2: cmd += ['--a', names[0], '--b', names[1]]
    rep = sh(cmd).stdout
    kits = ', '.join('%s at %s' % (a['name'], a['kit'][:7]) for a in m['arms'])
    hdr = '# %s\n\nKits: %s; prompt sha256 %s, %d arms x %d boards x %d repeats.\n\n' % (os.path.basename(study), kits, m['prompt_sha256'][:12], len(names), len(m['boards']), m['reps'])
    open(os.path.join(study, 'STATS.md'), 'w').write(hdr + rep); print(hdr + rep)


if __name__ == '__main__':
    cmds = dict(plan=plan, show=show, launch=launch, record=record, grade=grade, collect=collect)
    if len(sys.argv) < 3 or sys.argv[1] not in cmds: print(__doc__); sys.exit(2)
    cmds[sys.argv[1]](sys.argv[2:])

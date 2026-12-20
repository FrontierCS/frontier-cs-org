#!/usr/bin/env python3
"""Update PASSBY (assets/js/fcs2-checks.js, and _data/fcs2_checks_hidden.json for models kept off the site) for the records
a newer public release changed, from that release's per-metric checks.

usage: python3 bin/fcs2_checks_from_release.py formal-results.json BASE.json
       formal-results.json: metadata/formal-results.json of the new release (Hugging Face FrontierCS2/FrontierCS-2-runs);
       BASE.json: the same file at the release revision the site's PASSBY was built from.

A record changed when its run, score, verdict, reference score or checks differ from BASE. Its PASSBY entry becomes the
release's checks, {metric: [passed, total]}, less the labels DROP_CHECKS (bin/fcs2_runs_from_db.py) leaves out; a changed
record without checks (no final) loses its entry, so it beats no metric. Every other entry is kept: for the 2026-10-31
release (10a1e897) the release's checks equal PASSBY on 910 of 912 records, and the other two have no entry where the
release lists every workload unbeaten.
Where a task's changed records check metrics that a kept record passing the task was never measured on (a task version
that added metrics: Robust Image Tokenizer's LPIPS metrics), the kept record gets each added metric as beaten on all its
workloads, as its published PASS says it beat every metric; bin/fcs2_runs_from_db.py stops unless PASS is every metric
beaten. The script prints these cells. Entries of models in HIDDEN are kept in the hidden file only (moved there when a
model is hidden), as bin/fcs2_checks_from_platform.py splits them. A cell in FALLBACK (bin/fcs2_runs_from_db.py) shows
another candidate's run, so it takes that run's entry, read from either file. Run it with BASE = the new release to apply
FALLBACK alone.
"""
import ast, collections, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
new, base = json.load(open(sys.argv[1])), {r['record_id']: r for r in json.load(open(sys.argv[2]))['runs']}
lit = {}
for n in ast.parse((ROOT / 'bin' / 'fcs2_runs_from_db.py').read_text()).body:   # the first, literal assignment of each
    for t in getattr(n, 'targets', []):
        if isinstance(t, ast.Name) and t.id in ('TASK', 'MODEL', 'HIDDEN', 'FALLBACK', 'DROP_CHECKS') and t.id not in lit: lit[t.id] = ast.literal_eval(n.value)
TASK, MODEL, HIDDEN, FALLBACK, DROP_CHECKS = lit['TASK'], lit['MODEL'], lit['HIDDEN'], lit['FALLBACK'], lit['DROP_CHECKS']
short = lambda t: TASK[t][1] or t.split(' — ')[0]
BY_SHORT = collections.defaultdict(list)
for t in TASK: BY_SHORT[short(t)].append(t)
alias = {'vllm_llm_serving_optimization': 'Continuum', 'progent_privilege_control': 'Progent', 'fast_kv_compaction': 'KV Compaction', 'lrr': 'LRR'}
RELEASE_ID = {'fable51': 'fable', 'carbon-g': 'carbon'}   # release model ids that differ from the converter's
hidden = {MODEL[c][0] for c in HIDDEN}
key = {t['task']: short(t['display_name']) if t['display_name'] in TASK else short(BY_SHORT[t['site_task_name'] or alias[t['task']]][0])
       for t in new['tasks']}
sig = lambda r: (r['run_id'], r['score'], r['verdict'], r.get('reference_score'), json.dumps(r.get('checks'), sort_keys=True))
# a release model the site does not carry (no MODEL entry: OpenCode · Nemotron 3 Ultra, and Inkling 2 Small on OpenCode and on
# Claude Code) has no PASSBY entries, so its records count as unchanged
known = {v[0] for v in MODEL.values()}
changed = {r['record_id'] for r in new['runs'] if RELEASE_ID.get(r['model_id'], r['model_id']) in known
           and (r['record_id'] not in base or sig(r) != sig(base[r['record_id']]))}

path = ROOT / 'assets/js/fcs2-checks.js'
js = path.read_text()
PB = json.loads(re.search(r'^const PASSBY = (.*);$', js, re.M).group(1))
HJ = json.load(open(ROOT / '_data/fcs2_checks_hidden.json'))
HPB = HJ['passby']
mid = lambda r: RELEASE_ID.get(r['model_id'], r['model_id'])
table = lambda r: HPB if mid(r) in hidden else PB
n_set = n_del = 0
for r in new['runs']:
    if r['record_id'] not in changed: continue
    k, tgt = key[r['task']], table(r)
    checks = [c for c in r.get('checks') or [] if c['label'].rsplit('/', 1)[-1] not in DROP_CHECKS.get(k, [])]   # labels a later judge change added
    if checks:
        tgt.setdefault(k, {})[mid(r)] = {c['label']: [c['passed'], c['total']] for c in checks}; n_set += 1
    elif mid(r) in tgt.get(k, {}):
        del tgt[k][mid(r)]; n_del += 1
moved = 0   # entries of models now kept off the site (HIDDEN) go to the hidden file, and back when a model is shown again
for k in set(PB) | set(HPB):
    for m in list(PB.get(k, {})):
        if m in hidden: HPB.setdefault(k, {})[m] = PB[k].pop(m); moved += 1
    for m in list(HPB.get(k, {})):
        if m not in hidden: PB.setdefault(k, {})[m] = HPB[k].pop(m); moved += 1
fell = 0   # FALLBACK: such a cell shows the other candidate's run, so it takes that run's entry (none where it beat no metric)
for (c, k), src in FALLBACK.items():
    if c not in MODEL or c in HIDDEN: continue
    e = HPB.get(k, {}).get(MODEL[src][0]) or PB.get(k, {}).get(MODEL[src][0])
    if e: PB.setdefault(k, {})[MODEL[c][0]] = dict(e)
    else: PB.get(k, {}).pop(MODEL[c][0], None)
    fell += 1
for t in (PB, HPB):
    for k in [k for k, v in t.items() if not v]: del t[k]
HJ['models'] = {MODEL[c][0]: MODEL[c][1] for c in MODEL if c in HIDDEN}
imputed = []
for task in sorted({r['task'] for r in new['runs'] if r['record_id'] in changed}):
    k = key[task]
    labels = set().union(*[set(v) for v in list(PB.get(k, {}).values()) + list(HPB.get(k, {}).values())])
    for r in new['runs']:
        if r['task'] != task or r['record_id'] in changed or r['verdict'] != 'PASS' or mid(r) not in known: continue
        if (mid(r), k) in {(MODEL[c][0], kk) for c, kk in FALLBACK if c in MODEL}: continue   # the cell shows another run
        cur = table(r).get(k, {}).get(mid(r), {})
        add = sorted(labels - set(cur))
        if add:
            n = max(v[1] for v in cur.values()) if cur else 1
            for a in add: cur[a] = [n, n]
            table(r).setdefault(k, {})[mid(r)] = cur; imputed.append((r['record_id'], add))
# Beat verdicts the release overrides while keeping the score (owner): the record is FAIL with beats_reference 0, its checks
# as measured; the metrics named here count as beaten on no workload, so PASS stays "every metric beaten"
# (bin/fcs2_runs_from_db.py). Claude Fable 5.2's Nano World Model (2026-12-19) copies the context frames' latents into the
# static image regions of the predicted frames, which the scorer's copy baseline does not account for; most of its margin
# over the reference, and its beat on all three metrics, come from this (without the copy its sample tied the reference on
# every development clip). The mechanism is the one DeepSeek V4.1 Flash 1214's Residual State Advancement used from
# 2026-12-16 until its rerun replaced that record (2026-12-18).
NOT_BEATEN = {'nano_world_model/fable52': ['lpips', 'psnr', 'ssim']}
for r in new['runs']:
    for lab in NOT_BEATEN.get(r['record_id'], []):
        assert r['verdict'] == 'FAIL' and r['beats_reference'] == 0, r['record_id']
        e = table(r)[key[r['task']]][mid(r)]; e[lab] = [0, e[lab][1]]
path.write_text(js[:js.index('const PASSBY = ')] + 'const PASSBY = ' + json.dumps(PB, separators=(',', ':')) + ';\n')
(ROOT / '_data/fcs2_checks_hidden.json').write_text(json.dumps(HJ, ensure_ascii=False, indent=1) + '\n')   # as bin/fcs2_checks_from_platform.py writes it
print(f'{len(changed)} changed records: PASSBY entries set {n_set}, removed {n_del}; moved between shown and hidden {moved}; FALLBACK cells given the other run\'s entry {fell}; added metrics counted as beaten for kept PASS records: {imputed}')

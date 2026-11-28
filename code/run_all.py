"""Run every analysis and regenerate every table and figure, in dependency order."""
import os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
RELEASE = os.path.join('..', 'data', 'release_check', 'migration_panel_2026-06.csv')
STEPS = [
    ('self-test', [os.path.join('common', 'estimators.py')], {}),
    ('Table 2, Figure 1 series, Section 3 figures', ['analysis_rq1_panel.py'], {}),
    ('cross-release check (Section 3)', ['analysis_release_check.py', RELEASE], {}),
    ('pipeline accounting and top-25 audit (Section 4.1)', ['analysis_validation.py'], {}),
    ('Table 3 top block', ['analysis_locality_audit.py'], {}),
    ('Tables 4 and 5 (180 days), Table 3 bottom', ['analysis_rq2_authority.py'], {}),
    ('Table 5 (at creation)', ['analysis_rq2_authority.py'], {'SNAPSHOT': 'creation'}),
    ('trap 3: redirects kept', ['analysis_rq2_authority.py'], {'KEEP_REDIRECTS': '1'}),
    ('Table 5: recall-corrected rule', ['analysis_rq2_authority.py'], {'RULE': 'augmented'}),
    ('Table 6, Figure 2, Table 7 main row', ['analysis_rq3_benchmark.py'], {}),
    ('Table 7: recall-corrected rule', ['analysis_rq3_benchmark.py'], {'RULE': 'augmented'}),
    ('Table 7: no database pages', ['analysis_rq3_benchmark.py'], {'DROPDB': '1'}),
    ('Table 7: calibration 2016', ['analysis_rq3_benchmark.py'], {'Y0': '2016'}),
    ('Table 7: calibration 2017', ['analysis_rq3_benchmark.py'], {'Y0': '2017'}),
    ('Table 7: pooled three-year endpoints', ['analysis_rq3_benchmark.py'], {'POOL': '1'}),
    ('Table 7: novel foreign sources scale with native mass', ['analysis_rq3_benchmark.py'], {'UMODE': 'native'}),
    ('descriptive figures quoted in the text', ['analysis_descriptives.py'], {}),
    ('Table 8 and the deletion diagnostic', ['analysis_traps.py'], {}),
    ('revert-rate standardization (Section 6)', ['analysis_enforcement.py'], {}),
    ('figures', ['make_figures.py'], {}),
]

if __name__ == '__main__':
    failed = []
    for label, cmd, env in STEPS:
        print('=' * 70)
        print('%-44s %s %s' % (label, ' '.join('%s=%s' % kv for kv in env.items()), ' '.join(cmd)))
        print('=' * 70, flush=True)
        t0 = time.time()
        r = subprocess.run([sys.executable] + cmd, cwd=HERE, env={**os.environ, **env})
        print('[%s in %.1fs]\n' % ('ok' if r.returncode == 0 else 'FAILED', time.time() - t0), flush=True)
        if r.returncode != 0:
            failed.append(label)
    print('=' * 70)
    if failed:
        print('failed: ' + ', '.join(failed))
        sys.exit(1)
    print('all analyses completed; output is in results/')

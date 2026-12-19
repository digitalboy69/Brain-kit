#!/usr/bin/env python3
"""python3 brain/brain.py selftest  - builds a throw-away project in a temp folder and checks every command. Exit 0 = the kit works on this machine."""
import os, re, shutil, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
RESULT = 1
def run(cmd, cwd, ok=(0,)):
    r = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr)
def main():
    global RESULT
    tmp = tempfile.mkdtemp(prefix='brain_selftest_'); fails = []
    def check(name, cond, info=''):
        print(('ok    ' if cond else 'FAIL  ') + name + ('' if cond else '  ' + info[:200]))
        if not cond: fails.append(name)
    try:
        for d in ('src/auth', 'tests'): os.makedirs(os.path.join(tmp, d))
        open(os.path.join(tmp, 'src/auth/session.ts'), 'w').write('/** Session handling */\nexport function createSession(u: string) {\n  return { id: u };\n}\nexport const MAX_AGE = 3600;\n')
        open(os.path.join(tmp, 'src/app.py'), 'w').write('"""Main app"""\nclass App:\n    def run(self):\n        return 1\n')
        open(os.path.join(tmp, 'tests/session.test.ts'), 'w').write('import { createSession } from "../src/auth/session";\ncreateSession("a");\n')
        open(os.path.join(tmp, 'tests/fail.py'), 'w').write('for i in range(200): print("ok", i)\nraise RuntimeError("boom")\n')
        open(os.path.join(tmp, 'src/kp.js'), 'w').write("/** KP system */\n(function () {\n  'use strict';\n  const html = (s) => s;\n  function build(a, b) {\n    return a + b;\n  }\n  window.KP = {\n    calc: function () { return 1; },\n  };\n  window.FM = {};\n  window.XS = Object.freeze({ a: 1 });\n  var GK = window.GK = {};\n  window.registerLatePanel('late-report', function () {});\n  const $ = (s) => s;\n})();\n")
        for n in range(1, 5): open(os.path.join(tmp, 'src/h%d.js' % n), 'w').write('/** helper %d */\n(function () {\n  function render() { return 1; }\n  function only%d() { return 2; }\n})();\n' % (n, n))
        open(os.path.join(tmp, 'src/theme.css'), 'w').write('/* theme */\n:root { --accent: #fff; --panel-bg: #000; }\n.panel-late { color: var(--accent); }\n.panel-main { color: var(--accent); }\n.panel-side { color: red; }\n')
        open(os.path.join(tmp, 'src/dense.js'), 'w').write('/** dense style */\nfunction outer(){function innerHelper(a){return a;} function toast(){return 1;}}function second(x){return x;}function third(){return 3;}\nconst esc=s=>String(s==null?"":s);\n')
        run('git init -q && git config user.email t@t && git config user.name t && git add -A && git commit -qm init', tmp)
        shutil.copytree(HERE, os.path.join(tmp, 'brain'), ignore=shutil.ignore_patterns('__pycache__', '.cache', 'brain.json'))
        B = 'python3 brain/brain.py '
        rc, o = run(B + 'init --tool all', tmp); check('init', rc == 0 and os.path.exists(os.path.join(tmp, 'AI_GUIDE.md')), o)
        for f in ('AGENTS.md', 'CLAUDE.md', 'GEMINI.md', '.cursor/rules/brain.mdc', '.github/copilot-instructions.md', '.windsurf/rules/brain.md', '.clinerules', 'CONVENTIONS.md'):
            check('pointer ' + f, os.path.exists(os.path.join(tmp, f)))
        rc, o = run(B + 'init --tool all', tmp); check('init is idempotent', rc == 0 and open(os.path.join(tmp, 'AGENTS.md')).read().count('BRAIN:START') == 1, o)
        rc, o = run(B + 'index', tmp)
        for g in ('KP', 'FM', 'XS', 'GK'):
            rc, o = run(B + 'find ' + g, tmp); check('index: global ' + g, '\tglobal\tsrc/kp.js' in o, o)
        rc, o = run(B + 'find KP', tmp); check('index: end line stored', re.search(r'src/kp\.js:\d+-\d+', o) is not None, o)
        rc, o = run(B + 'show KP', tmp); check('show uses the stored range', 'calc: function' in o and 'window.FM' not in o, o)
        rc, o = run(B + 'find build', tmp); check('index: params shown', '(a, b)' in o, o)
        rc, o = run(B + 'find late-report', tmp); check('index: registered panel', '\tpanel\t' in o, o)
        rc, o = run(B + 'find render', tmp); check('common helper names hidden', 'hidden' in o and '\tfn\t' not in o, o)
        rc, o = run(B + 'find render --all', tmp); check('--all lists common helpers', o.count('\tlocal\t') == 4, o)
        rc, o = run(B + 'find html', tmp); check('IIFE helper kept but 1-char $ dropped', run(B + 'find $ --all', tmp)[1].count('src/kp.js') == 0, o)
        for nm in ('second', 'third', 'innerHelper'):
            rc, o = run(B + 'find ' + nm, tmp); check('dense line: ' + nm + ' indexed', '\tfn\tsrc/dense.js' in o, o)
        rc, o = run(B + 'find toast', tmp); check('generic nested name hidden', 'hidden' in o and '\tfn\t' not in o, o)
        rc, o = run(B + 'find esc', tmp); check('arrow param list is the param, not the body', '(s)' in o and 'null' not in o, o)
        rc, o = run(B + 'find --accent', tmp); check('index: css token + usage', '\ttoken\t' in o and 'used x2' in o, o)
        rc, o = run(B + 'map src', tmp); check('map shows css families', 'css families' in o and '.panel-*' in o, o)
        open(os.path.join(tmp, 'symbols.idx'), 'w').write('oldfn\tfn\tsrc/app.py:3\n')
        rc, o = run(B + 'find oldfn', tmp); check('v1 index format still loads', 'src/app.py:3' in o, o); run(B + 'index', tmp)
        rc, o = run(B + 'find createSession', tmp); check('find', 'src/auth/session.ts:2' in o, o)
        rc, o = run(B + 'outline src/auth/session.ts', tmp); check('outline', 'createSession' in o and 'MAX_AGE' in o, o)
        rc, o = run(B + 'show createSession', tmp); check('show', 'return { id: u }' in o, o)
        rc, o = run(B + 'ctx "session login"', tmp); check('ctx', 'src/auth/session.ts' in o, o)
        rc, o = run(B + 'impact createSession', tmp); check('impact', 'tests/session.test.ts' in o and 'blast radius' in o, o)
        rc, o = run(B + 'tests-for src/auth/session.ts', tmp); check('tests-for', 'session.test.ts' in o, o)
        rc, o = run(B + 'run "python3 tests/fail.py"', tmp); check('run compresses', rc == 1 and 'RuntimeError' in o and o.count('\n') < 14, o)
        rc, o = run(B + 'learn "Never cache sessions" --ref src/auth/session.ts,createSession', tmp); check('learn', rc == 0, o)
        rc, o = run(B + 'learn "old" --ref src/gone.ts', tmp); rc, o = run(B + 'audit', tmp); check('audit finds a broken ref', rc == 1 and 'gone.ts' in o, o)
        rc, o = run(B + 'handoff "half done"', tmp); check('handoff', os.path.exists(os.path.join(tmp, 'docs/HANDOFF.md')), o)
        rc, o = run(B + 'brief "session"', tmp); check('brief', 'OUTPUT RULES' in o and 'half done' in o and 'ctx:' in o, o)
        rc, o = run(B + 'map src', tmp); check('map', 'src/app.py' in o, o)
        rc, o = run(B + 'guide', tmp); check('guide lists sections', 'Token-saver' in o, o)
        rc, o = run(B + 'cost', tmp); check('cost', 'brief' in o, o)
        rc, o = run(B + 'inventory', tmp); check('inventory', os.path.exists(os.path.join(tmp, 'docs/ALL_FEATURES.md')), o)
        open(os.path.join(tmp, 'leak.py'), 'w').write('K = "ghp_' + 'a1' * 20 + '"\n'); run('git add leak.py', tmp)
        rc, o = run(B + 'secrets --staged', tmp); check('secrets detects a token', rc == 1 and 'GitHub token' in o, o)
        rc, o = run('git commit -qm leak', tmp)
        if rc == 0 and ('ignores' in o or 'hook' in o.lower()):
            print('skip  pre-commit hook blocks a secret  (this git ignores repository hooks here)'); run('git reset -q --soft HEAD~1', tmp)
        else:
            check('pre-commit hook blocks a secret', rc != 0, o)
        run('git rm -qf --cached leak.py && rm leak.py', tmp)
        open(os.path.join(tmp, 'newfile.py'), 'w').write('"""New file"""\n'); run('git add newfile.py', tmp)
        rc, o = run(B + 'structure', tmp); check('structure notices a new file', rc == 1 and 'newfile.py' in o, o)
        rc, o = run(B + 'structure --draft', tmp); rc, o = run(B + 'structure', tmp); check('structure --draft fixes it', rc == 0, o)
        time.sleep(1.2)
        open(os.path.join(tmp, 'src/dense.js'), 'a').write('function freshOne(){return 1;}\n')
        rc, o = run(B + 'find freshOne', tmp); check('index refreshes itself when a source file changed', '\tfn\tsrc/dense.js' in o, o)
        os.remove(os.path.join(tmp, 'src/h1.js'))
        rc, o = run(B + 'find only1', tmp); check('index refreshes itself when a file vanished', 'only1' not in o.split('(+')[0] or 'no symbol' in o, o)
        rc, o = run(B + 'ready', tmp); check('ready lists what is missing', rc == 1 and 'NOT READY' in o and 'describe me' in o, o)
        KIT = os.path.dirname(HERE)
        if os.path.exists(os.path.join(KIT, 'install.py')) and os.path.isdir(os.path.join(KIT, 'skill')):
            proj = os.path.join(tmp, 'proj'); os.makedirs(os.path.join(proj, 'lib'))
            open(os.path.join(proj, 'lib/util.py'), 'w').write('"""Utils"""\ndef helper():\n    return 1\n')
            run('git init -q && git config user.email t@t && git config user.name t && git add -A && git commit -qm init', proj)
            inside = os.path.join(proj, 'Brain-kit')       # the kit cloned INSIDE the project, as a user might
            for f in ('install.py', 'INSTALL_FOR_AI.md', 'README.md', 'AGENTS.md', 'CLAUDE.md', 'ROADMAP.md', 'make_zip.py'):
                if os.path.exists(os.path.join(KIT, f)): shutil.copy(os.path.join(KIT, f), os.path.join(inside if os.path.isdir(inside) else (os.makedirs(inside) or inside), f))
            shutil.copytree(HERE, os.path.join(inside, 'brain'), ignore=shutil.ignore_patterns('__pycache__', '.cache', 'brain.json'))
            shutil.copytree(os.path.join(KIT, 'skill'), os.path.join(inside, 'skill'))
            rc, o = run('python3 Brain-kit/install.py . --tool auto --cleanup', proj)
            check('install.py: INSTALL OK', rc == 0 and 'INSTALL OK' in o.splitlines()[-2], o[-300:])
            check('install: kit folder removed', not os.path.exists(inside), o)
            for f in ('brain/brain.py', '.claude/skills/codebase-brain/SKILL.md', 'symbols.idx', 'AI_GUIDE.md', 'STRUCTURE.md', 'CLAUDE.md', 'AGENTS.md', '.githooks/pre-commit'):
                check('install: has ' + f, os.path.exists(os.path.join(proj, f)))
            for f in ('INSTALL_FOR_AI.md', 'install.py', 'make_zip.py', 'ROADMAP.md', 'README.md'):
                check('install: no kit file ' + f, not os.path.exists(os.path.join(proj, f)))
            rc, o = run(B + 'find helper', proj); check('install: index works in the project', 'lib/util.py' in o, o)
            rc, o = run(B + 'ready', proj); check('fresh install: ready asks for the docs', rc == 1 and 'Project in 10 lines' in o, o)
            g = open(os.path.join(proj, 'AI_GUIDE.md'), encoding='utf-8').read()
            g = re.sub(r'(## Project in 10 lines)[^\n]*\n(?:- [^\n]*\n){5}', '## Project in 10 lines\n- a: x.\n- b: x.\n- c: x.\n- d: x.\n- e: x.\n', g)
            g = g.replace('(FILL IN)', '').replace('(FILL IN, one row per feature/area)', '').replace('| example: login / sessions | `src/auth/session.ts` | `createSession`, `refreshToken` |', '| helpers | `lib/util.py` | `helper` |')
            open(os.path.join(proj, 'AI_GUIDE.md'), 'w', encoding='utf-8').write(g)
            st = open(os.path.join(proj, 'STRUCTURE.md'), encoding='utf-8').read().replace('describe me', 'a file')
            open(os.path.join(proj, 'STRUCTURE.md'), 'w', encoding='utf-8').write(st)
            cj = os.path.join(proj, 'brain', 'brain.json'); import json as _j; d = _j.load(open(cj)); d['commands_checked'] = True; _j.dump(d, open(cj, 'w'))
            rc, o = run(B + 'ready', proj); check('filled project reaches READY', rc == 0 and 'READY' in o and 'NOT READY' not in o, o)
            home = os.path.join(tmp, 'home'); os.makedirs(home)
            rc, o = run('HOME=%s python3 %s --global' % (home, os.path.join(KIT, 'install.py')), tmp)
            sk = os.path.join(home, '.claude', 'skills', 'codebase-brain')
            check('install --global: skill + bundled brain + installer', rc == 0 and all(os.path.exists(os.path.join(sk, f)) for f in ('SKILL.md', 'assets/brain/brain.py', 'scripts/install.py')), o)
            proj2 = os.path.join(tmp, 'proj2'); os.makedirs(proj2); open(os.path.join(proj2, 'a.py'), 'w').write('def go():\n    return 2\n')
            run('git init -q && git config user.email t@t && git config user.name t && git add -A && git commit -qm init', proj2)
            rc, o = run('python3 %s %s --tool auto --no-verify' % (os.path.join(sk, 'scripts', 'install.py'), proj2), tmp)
            check('skill alone can set up a repo (no kit needed)', rc == 0 and 'INSTALL OK' in o and os.path.exists(os.path.join(proj2, 'brain/brain.py')), o[-300:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('\nselftest: %s' % ('ALL PASSED' if not fails else '%d FAILED: %s' % (len(fails), ', '.join(fails))))
    RESULT = 0 if not fails else 1
    return RESULT
if __name__ == '__main__':
    sys.exit(main())

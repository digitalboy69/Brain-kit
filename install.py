#!/usr/bin/env python3
"""Install the codebase-brain skill + brain into a project (or just the skill into the AI's own environment).

  python3 install.py [PROJECT] [--tool auto|all|claude,cursor,copilot,windsurf,gemini,agents,cline,aider]
                     [--cleanup] [--no-hooks] [--no-skill] [--no-init] [--no-verify]
  python3 install.py --global          skill only -> ~/.claude/skills/codebase-brain (bundles the brain, so it can set up any repo later)

PROJECT defaults to the current folder. Copies only brain/ and the skill: none of the kit's own pointer/installer files (README, INSTALL_FOR_AI.md,
install.py, make_zip.py, ROADMAP.md, Test/) ever land in the project. --cleanup also deletes the kit folder when it was cloned INSIDE the project.
Safe to re-run: existing AI_GUIDE.md / STRUCTURE.md / pointer files / brain.json are never overwritten (brain.py and templates are refreshed).
Last output line: 'INSTALL OK ...' or 'INSTALL FAILED ...'."""
import os, shutil, stat, subprocess, sys

def locate():
    """-> (kit_root, brain_src, skill_src, layout). Works from the repo (install.py at root) and from an installed skill (scripts/install.py)."""
    here = os.path.dirname(os.path.abspath(__file__))
    if os.path.isdir(os.path.join(here, 'brain')) and os.path.isdir(os.path.join(here, 'skill', 'codebase-brain')):
        return here, os.path.join(here, 'brain'), os.path.join(here, 'skill', 'codebase-brain'), 'repo'
    sk = os.path.dirname(here)
    if os.path.isdir(os.path.join(sk, 'assets', 'brain')):
        return sk, os.path.join(sk, 'assets', 'brain'), sk, 'skill'
    fail('kit files (brain/, skill/) not found next to install.py')

def fail(msg):
    print('INSTALL FAILED: ' + msg); sys.exit(1)

def detect_tools(dest):
    t = ['claude', 'agents']
    def has(*ps): return any(os.path.exists(os.path.join(dest, p)) for p in ps)
    for name, marks in (('cursor', ('.cursor', '.cursorrules')), ('copilot', ('.github/copilot-instructions.md',)), ('windsurf', ('.windsurf', '.windsurfrules')),
                        ('gemini', ('GEMINI.md', '.gemini')), ('cline', ('.clinerules',)), ('aider', ('CONVENTIONS.md', '.aider.conf.yml'))):
        if has(*marks):
            t.append(name)
    return ','.join(t)

def rm_readonly(fn, path, _):
    os.chmod(path, stat.S_IWRITE); fn(path)

def copy_skill(skill_src, sdst, bundle=None, kit_installer=None):
    ign = shutil.ignore_patterns('__pycache__', 'assets', 'scripts')
    shutil.copytree(skill_src, sdst, dirs_exist_ok=True, ignore=ign)
    if bundle:
        shutil.copytree(bundle, os.path.join(sdst, 'assets', 'brain'), dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__', '.cache', 'brain.json'))
        os.makedirs(os.path.join(sdst, 'scripts'), exist_ok=True)
        shutil.copy2(kit_installer, os.path.join(sdst, 'scripts', 'install.py'))

def main(argv):
    flags = [a for a in argv if a.startswith('--')]
    tool = ''
    if '--tool' in argv:
        i = argv.index('--tool'); tool = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    args = [a for a in argv if not a.startswith('--')]
    kit, brain_src, skill_src, layout = locate()
    installer = os.path.abspath(__file__)
    if '--global' in flags:
        sdst = os.path.join(os.path.expanduser('~'), '.claude', 'skills', 'codebase-brain')
        try:
            copy_skill(skill_src, sdst, bundle=brain_src, kit_installer=installer)
        except OSError as e:
            fail('cannot write %s (%s). Build the zip instead: python3 make_zip.py, then give dist/ai-brain-skill.zip to the user (Settings -> Capabilities -> Skills)' % (sdst, e))
        print('INSTALL OK (global skill): %s   Set up any repo later with: python3 %s <repo>' % (sdst, os.path.join(sdst, 'scripts', 'install.py')))
        return 0
    dest = os.path.abspath(args[0] if args else '.')
    if not os.path.isdir(dest):
        fail('not a folder: ' + dest)
    if layout == 'repo' and dest == kit:
        fail('run this against YOUR project folder, not the kit folder')
    if sys.version_info < (3, 8):
        fail('python 3.8+ is required')
    bdst = os.path.join(dest, 'brain'); keep = None
    if os.path.exists(os.path.join(bdst, 'brain.json')):
        keep = open(os.path.join(bdst, 'brain.json'), encoding='utf-8').read()
    shutil.copytree(brain_src, bdst, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__', '.cache', 'brain.json'))
    if keep is not None:
        open(os.path.join(bdst, 'brain.json'), 'w', encoding='utf-8').write(keep)
    print('copied brain/ ->', bdst)
    if '--no-skill' not in flags:
        sdst = os.path.join(dest, '.claude', 'skills', 'codebase-brain')
        copy_skill(skill_src, sdst); print('copied skill ->', sdst)
    tools = tool if tool and tool != 'auto' else detect_tools(dest)
    summary = ''
    if '--no-init' not in flags:
        cmd = [sys.executable, os.path.join(bdst, 'brain.py'), 'init', '--tool', tools] + (['--no-hooks'] if '--no-hooks' in flags else [])
        if subprocess.call(cmd, cwd=dest) != 0:
            fail('brain.py init failed (see above)')
        r = subprocess.run([sys.executable, os.path.join(bdst, 'brain.py'), 'index'], cwd=dest, capture_output=True, text=True)
        summary = (r.stdout.strip().splitlines() or [''])[0]
        if r.returncode != 0 or not os.path.exists(os.path.join(dest, 'symbols.idx')):
            fail('symbols.idx was not built: ' + (r.stderr or r.stdout)[-300:])
        if '--no-verify' not in flags:
            r = subprocess.run([sys.executable, os.path.join(bdst, 'brain.py'), 'selftest'], cwd=dest, capture_output=True, text=True)
            last = (r.stdout.strip().splitlines() or ['?'])[-1]
            print(last)
            if r.returncode != 0:
                fail('selftest failed: ' + last)
    removed = ''
    if '--cleanup' in flags and layout == 'repo' and kit.startswith(dest + os.sep):
        if all(os.path.exists(os.path.join(kit, f)) for f in ('install.py', 'INSTALL_FOR_AI.md')):
            os.chdir(dest); shutil.rmtree(kit, onerror=rm_readonly); removed = '   removed kit folder %s' % os.path.relpath(kit, dest)
    print('INSTALL OK  project=%s  tools=%s  %s%s' % (dest, tools, summary, removed))
    print('NEXT (AI): run `python3 brain/brain.py ready` and do what it lists (fill AI_GUIDE.md, STRUCTURE.md, brain.json commands) until it prints READY.')
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

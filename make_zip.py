#!/usr/bin/env python3
"""python3 make_zip.py  ->  dist/ai-brain-kit.zip (whole kit) and dist/ai-brain-skill.zip (just the Claude skill, for Settings -> Skills)."""
import os, zipfile
root = os.path.dirname(os.path.abspath(__file__)); dist = os.path.join(root, 'dist'); os.makedirs(dist, exist_ok=True)
SKIP_DIRS = {'.git', 'dist', '__pycache__', '.cache', 'Test'}
def add_tree(z, src, arc_root, skip=()):
    for d, dirs, files in os.walk(src):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and x not in skip]
        for f in files:
            if f.endswith(('.pyc', '.zip')) or f == 'brain.json' and 'brain' in d.split(os.sep)[-1:]:
                continue
            p = os.path.join(d, f); z.write(p, os.path.join(arc_root, os.path.relpath(p, src)))
with zipfile.ZipFile(os.path.join(dist, 'ai-brain-kit.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
    add_tree(z, root, 'ai-brain-kit')
with zipfile.ZipFile(os.path.join(dist, 'ai-brain-skill.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
    add_tree(z, os.path.join(root, 'skill', 'codebase-brain'), 'codebase-brain')
print('built', os.listdir(dist))

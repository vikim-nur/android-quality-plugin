"""Exercise promotion using local tags only, in a disposable clone."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from survey_package import published_bases, ROOT, SURVEY

with tempfile.TemporaryDirectory() as directory:
    repo = Path(directory)/'repo'
    subprocess.run(['git','clone','--quiet','--no-tags',str(ROOT),repo],check=True)
    subprocess.run(['git','fetch','origin','tag','v0.8.0-pilot.5','tag','v0.8.0-pilot.6'],cwd=repo,check=True)
    bases = published_bases()
    sha = next(sha for sha,version in bases.items() if version.endswith('pilot.6'))
    manifest = json.loads((SURVEY/'manifest.json').read_text())
    ballot = {key:manifest[key] for key in ('catalog','questionnaire')}
    ballot.update(base={'version':bases[sha],'sha':sha}, answers={'ktlint:standard:op-spacing':'off'})
    env = {**os.environ, 'SURVEY_BALLOT':json.dumps(ballot)}
    for action in ('candidate','promote'):
        subprocess.run(['python3','ci/survey_release.py',action,'0.1.2-rc.29'],cwd=repo,env=env,check=True)
    diff = subprocess.check_output(['git','diff','--name-only','v0.1.2-rc.29','v0.1.2'],cwd=repo,text=True)
    assert diff.splitlines()==['nur-quality-plugin/src/main/resources/quality/versions.properties']
    print('Promotion verified: v0.1.2-rc.29 -> v0.1.2; only version changed.')
    register = ['ruby','ci/register_survey_base.rb']
    index_path = repo / 'docs/survey/pilot5/versions.json'
    # Isolate the synthetic release namespace even once real 0.1.2 exists.
    fixture = json.loads(index_path.read_text())
    fixture['versions'] = [b for b in fixture['versions'] if b['version'] in ('0.8.0-pilot.5','0.8.0-pilot.6')]
    fixture['review'] = []
    index_path.write_text(json.dumps(fixture))
    original = index_path.read_bytes()
    subprocess.run(register + ['0.1.2-rc.29'],cwd=repo,check=True)
    assert index_path.read_bytes() == original
    subprocess.run(register + ['0.1.2'],cwd=repo,check=True)
    base = json.loads(index_path.read_text())['versions'][0]
    assert base['version']=='0.1.2' and base['overrides']=={'ktlint:standard:op-spacing':False}, base
    subprocess.run(register + ['0.1.2'],cwd=repo,check=True)
    assert json.loads(index_path.read_text())['versions'].count(base)==1
    print('Survey index verified: stable selected, RC excluded, base switch recomputed.')
    future = Path(directory)/'future'
    subprocess.run(['git','worktree','add','--detach',future,'v0.1.2'],cwd=repo,check=True)
    with (future/'config/profiles/nur-reference.editorconfig').open('a') as f:
        f.write('\nktlint_standard_future-rule = enabled\n')
    subprocess.run(['git','commit','-am','Synthetic unknown rule'],cwd=future,env=env,check=True)
    subprocess.run(['git','tag','v0.1.3'],cwd=future,check=True)
    subprocess.run(register + ['0.1.3'],cwd=repo,check=True)
    index = json.loads(index_path.read_text())
    assert index['versions'][0] == base and 'future-rule' in index['review'][0]['reason']

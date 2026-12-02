"""Exercise promotion using local tags only, in a disposable clone."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from survey_package import BASES, ROOT, SURVEY

with tempfile.TemporaryDirectory() as directory:
    repo = Path(directory)/'repo'
    subprocess.run(['git','clone','--quiet',str(ROOT),repo],check=True)
    sha = next(sha for sha,version in BASES.items() if version.endswith('pilot.6'))
    manifest = json.loads((SURVEY/'manifest.json').read_text())
    ballot = {key:manifest[key] for key in ('catalog','questionnaire')}
    ballot.update(base={'version':BASES[sha],'sha':sha}, answers={'ktlint:standard:op-spacing':'off'})
    env = {**os.environ, 'SURVEY_BALLOT':json.dumps(ballot)}
    for action in ('candidate','promote'):
        subprocess.run(['python3','ci/survey_release.py',action,'0.1.2-rc.29'],cwd=repo,env=env,check=True)
    diff = subprocess.check_output(['git','diff','--name-only','v0.1.2-rc.29','v0.1.2'],cwd=repo,text=True)
    assert diff.splitlines()==['nur-quality-plugin/src/main/resources/quality/versions.properties']
    print('Promotion verified: v0.1.2-rc.29 -> v0.1.2; only version changed.')
    register = ['ruby','ci/register_survey_base.rb']
    index_path = repo / 'docs/survey/pilot5/versions.json'
    original = index_path.read_bytes()
    subprocess.run(register + ['0.1.2-rc.29'],cwd=repo,check=True)
    assert index_path.read_bytes() == original
    subprocess.run(register + ['0.1.2'],cwd=repo,check=True)
    base = json.loads(index_path.read_text())['versions'][0]
    assert base['version']=='0.1.2' and base['overrides']=={'ktlint:standard:op-spacing':False}, base
    subprocess.run(register + ['0.1.2'],cwd=repo,check=True)
    assert json.loads(index_path.read_text())['versions'].count(base)==1
    print('Survey index verified: stable selected, RC excluded, base switch recomputed.')

"""Install a locally generated profile; run from the root of the survey branch."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)


survey = Path('docs/survey/pilot5').resolve()
manifest = json.loads((survey / 'manifest.json').read_text())
ref, expected_version = sys.argv[1:]
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    page = work / 'survey.html'
    run('ruby', survey / 'base.rb', ref, page)
    base = json.loads(re.search(r'^const initialBase = (.+);$', page.read_text(), re.M)[1])
    assert base['ref'] == ref and base['version'] == expected_version
    ballot = {key: manifest[key] for key in ('catalog', 'questionnaire')}
    ballot.update(base=base, answers={'ktlint:standard:op-spacing': 'off'})
    answers = work / 'answers.json'
    answers.write_text(json.dumps(ballot))
    profile = work / 'profile'
    run('ruby', survey / 'profile.rb', answers, profile, '--keep-base')
    parent = subprocess.check_output(['git', '-C', profile, 'rev-parse', 'HEAD^'], text=True).strip()
    assert parent == base['sha']
    module = profile / 'nur-quality-plugin'
    properties = (module / 'src/main/resources/quality/versions.properties').read_text()
    version = re.search(r'^release=(.+)$', properties, re.M)[1]
    assert version.startswith(expected_version + '-profile.')
    repo = module / 'build/delivery-maven'
    jar, = repo.rglob(f'nur-quality-plugin-{version}.jar')
    with zipfile.ZipFile(jar) as archive:
        assert b'ktlint_standard_op-spacing = disabled' in archive.read('quality/editorconfig')
        english = any(b'Parcelable methods verified in compiled class' in archive.read(name)
                      for name in archive.namelist() if 'ArchitectureTasks' in name and name.endswith('.class'))
        assert english == (expected_version == '0.8.0-pilot.6')
    consumer = work / 'consumer'
    source = consumer / 'src/main/kotlin/Probe.kt'
    source.parent.mkdir(parents=True)
    source.write_text('val  answer=1\n')
    (consumer / 'settings.gradle.kts').write_text(
        'pluginManagement { repositories { maven { url = uri("' + repo.as_uri() +
        '") }; gradlePluginPortal(); mavenCentral() } }\nrootProject.name = "probe"\n')
    (consumer / 'build.gradle.kts').write_text(
        f'plugins {{ id("kg.nur.quality") version "{version}" }}\nrepositories {{ mavenCentral() }}\n')
    run(os.environ['GRADLE_BINARY'], 'qualityFormat', '--path=src/main/kotlin/Probe.kt', cwd=consumer)
    assert source.read_text() == 'val answer=1\n'
    print(f'Installed {version} from {ref} @ {parent}; formatting and base code verified.')

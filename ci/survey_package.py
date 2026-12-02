"""Build a downloadable private Maven repository; never push branches or packages."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
SURVEY = ROOT / 'docs/survey/pilot5'
def published_bases():
    index = json.loads((SURVEY / 'versions.json').read_text())
    return {item['sha']: item['version'] for item in index['versions']}


def validate(data):
    manifest = json.loads((SURVEY / 'manifest.json').read_text())
    base = data['base']; answers = data['answers']
    if not isinstance(base, dict) or not isinstance(base.get('sha'), str) or base.get('version') is None or published_bases().get(base['sha']) != base['version']:
        raise ValueError('Для сборки кнопкой выберите проверенный выпуск из списка анкеты.')
    if any(data[key] != manifest[key] for key in ('catalog', 'questionnaire')):
        raise ValueError('Нужна актуальная редакция анкеты.')
    if not isinstance(answers, dict) or any(k not in manifest['rules'] or v not in ('on', 'off', 'later') for k, v in answers.items()):
        raise ValueError('Некорректные ответы.')
    return {'catalog': manifest['catalog'], 'questionnaire': manifest['questionnaire'], 'answers': answers,
            'base': {'sha': base['sha'], 'version': base['version'], 'ref': 'v'+base['version']}}


def package(data, output):
    ballot = validate(data)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp); author = work/'author'; profile = work/'profile'
        subprocess.run(['git','clone','--quiet','--no-checkout',str(ROOT),str(author)],check=True)
        head = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
        subprocess.run(['git','checkout','--quiet','--detach',head],cwd=author,check=True)
        answers = work/'answers.json'; answers.write_text(json.dumps(ballot))
        env = {**os.environ,'GIT_AUTHOR_NAME':'Survey build','GIT_COMMITTER_NAME':'Survey build',
               'GIT_AUTHOR_EMAIL':'survey@localhost','GIT_COMMITTER_EMAIL':'survey@localhost'}
        subprocess.run(['ruby',author/'docs/survey/pilot5/profile.rb',answers,profile,'--keep-base'],env=env,check=True)
        module = profile/'nur-quality-plugin'; repo = module/'build/delivery-maven'
        version = next(line.removeprefix('release=') for line in (module/'src/main/resources/quality/versions.properties').read_text().splitlines() if line.startswith('release='))
        consumer = work/'consumer'; consumer.mkdir()
        (consumer/'settings.gradle.kts').write_text(f'pluginManagement {{ repositories {{ maven {{ url = uri("{repo.as_uri()}") }}; gradlePluginPortal(); mavenCentral() }} }}\nrootProject.name="probe"')
        (consumer/'build.gradle.kts').write_text(f'plugins {{ id("kg.nur.quality") version "{version}" }}\nrepositories {{ mavenCentral() }}')
        subprocess.run([env.get('GRADLE_BINARY','gradle'),'help','--task','qualityFormatCheck'],cwd=consumer,env=env,check=True)
        with ZipFile(output,'w',ZIP_DEFLATED) as archive:
            for file in sorted(repo.rglob('*')):
                if file.is_file(): archive.write(file,'maven/'+file.relative_to(repo).as_posix())
            archive.writestr('README.txt',f'Base: {ballot["base"]["sha"]}\nAdd the extracted maven directory to pluginManagement.repositories.\nid("kg.nur.quality") version "{version}"\n')


if __name__ == '__main__':
    package(json.loads(sys.stdin.read(96000)), Path(sys.argv[1]))

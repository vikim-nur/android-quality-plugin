"""Prepare an RC from a trusted survey base, or promote its exact tagged source."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from survey_package import ROOT, SURVEY, validate

PROPS = 'nur-quality-plugin/src/main/resources/quality/versions.properties'
RECEIPT = 'survey-release.json'
VERSION = r'(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)'


def git(root, *args):
    return subprocess.check_output(['git', '-C', root, *args], text=True).strip()


def release_at(root):
    return next(line[8:] for line in (root / PROPS).read_text().splitlines() if line.startswith('release='))


def set_version(root, version):
    file = root / PROPS
    text, count = re.subn('^release=.*$', 'release='+version, file.read_text(), flags=re.M)
    if count != 1:
        raise ValueError('Expected exactly one release property')
    file.write_text(text)


def make_candidate(ballot, version, out, tmp):
    ballot = validate(ballot)
    answers = tmp / 'answers.json'
    answers.write_text(json.dumps(ballot))
    subprocess.run(['ruby', SURVEY/'profile.rb', answers, out, '--keep-base'], check=True)
    if git(out, 'rev-parse', 'HEAD^') != ballot['base']['sha']:
        raise ValueError('Profile base differs from ballot')
    set_version(out, version)
    (out/RECEIPT).write_text(json.dumps({'candidate':version,'ballot':ballot}, ensure_ascii=False, indent=2)+'\n')
    git(out, 'add', PROPS, RECEIPT)
    git(out, 'commit', '-m', 'Prepare survey candidate '+version)


def promote(candidate, out):
    tag = 'refs/tags/v'+candidate
    git(ROOT, 'worktree', 'add', '--detach', str(out), tag)
    receipt = json.loads((out/RECEIPT).read_text())
    ballot = validate(receipt['ballot'])
    if (receipt['candidate'] != candidate or release_at(out) != candidate or
            git(out, 'rev-parse', 'HEAD~2') != ballot['base']['sha']):
        raise ValueError('Candidate tag, source version and survey receipt must agree')
    version = candidate.partition('-rc.')[0]
    set_version(out, version)
    git(out, 'add', PROPS)
    git(out, 'commit', '-m', 'Promote '+candidate+' to '+version)
    if git(out,'diff','--name-only',tag,'HEAD') != PROPS:
        raise ValueError('Promotion must change only the release property')
    return version


def build(out):
    subprocess.run([os.environ['GRADLE_BINARY'],'-p',out/'nur-quality-plugin','publishAllPublicationsToDeliveryTestRepository'],check=True)


def consume(out, version, work):
    jar = out/'nur-quality-plugin/build/libs'/f'nur-quality-plugin-{version}.jar'
    subprocess.run(['python3',ROOT/'ci/consume.py','--version',version,'--expected-jar',jar,'--work-dir',work],check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['candidate','promote'])
    parser.add_argument('candidate', help='e.g. 0.1.2-rc.29')
    parser.add_argument('--publish',action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(VERSION+r'-rc\.[1-9]\d*', args.candidate):
        parser.error('Expected a complete RC number')
    if args.publish and (os.environ.get('GITHUB_REPOSITORY') != 'vikim-nur/android-quality-plugin' or
                         os.environ.get('GITHUB_REF') not in ('refs/heads/main', 'refs/heads/tools/rule-survey') or
                         os.environ.get('GITHUB_EVENT_NAME') != 'workflow_dispatch'):
        parser.error('Publication is restricted to a manual dispatch on main or tools/rule-survey')
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory); out = tmp/'release'; version=args.candidate
        if args.action=='candidate':
            make_candidate(json.loads(os.environ['SURVEY_BALLOT']),version,out,tmp)
        else:
            if args.publish:
                rc=tmp/'verified-candidate'
                git(ROOT,'worktree','add','--detach',str(rc),'refs/tags/v'+version)
                build(rc); consume(rc,version,tmp/'rc-install')
            version=promote(version,out)
        build(out)
        tag = 'refs/tags/v'+version
        sha = git(out,'rev-parse','HEAD')
        if args.publish:
            if git(out,'ls-remote','origin',tag):
                raise ValueError('Tag already exists; stop and inspect the previous run')
            subprocess.run(['python3',out/'ci/acceptance.py','--work-dir',tmp/'acceptance'],cwd=out,check=True)
            git(out,'push','origin',sha+':'+tag)
            if git(out,'ls-remote','origin',tag).split() != [sha,tag]:
                raise ValueError('Remote tag does not point to prepared commit')
            # The immutable publisher expects the tag, not the dispatch branch.
            # Only supply it after comparing the remote ref to the built HEAD.
            subprocess.run([os.environ['GRADLE_BINARY'],'-p',out/'nur-quality-plugin','publishAllPublicationsToGitHubRepository'],env={**os.environ,'GITHUB_REF_NAME':'v'+version},check=True)
            consume(out,version,tmp/'install')
        else:
            git(out,'tag','v'+version,sha)
        print(f'{version}: {sha} ({"GitHub Packages verified" if args.publish else "local tag only"})')


if __name__=='__main__':
    main()

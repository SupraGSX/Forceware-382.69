"""Preview or publish the original installer artifact from a successful XP build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def api(path, *, method='GET', data=None, optional=False, pages=False):
    cmd = ['gh', 'api', '--method', method, 'repos/' + os.environ['GITHUB_REPOSITORY'] + '/' + path]
    if pages:
        cmd.extend(['--paginate', '--slurp'])
    if data is not None:
        cmd.extend(['-H', 'Content-Type: application/json', '--input', '-'])
    result = subprocess.run(cmd, input=json.dumps(data) if data is not None else None,
                            capture_output=True, text=True)
    if optional and result.returncode and '(HTTP 404)' in result.stderr:
        return None
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def checked_plan(run_id, tag, channel, folder):
    require(re.fullmatch(r'[1-9][0-9]*', run_id), 'Expected a numeric build run ID')
    require(re.fullmatch(r'382\.69-[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*', tag), 'Invalid release tag')
    require(channel in ('stable', 'prerelease'), 'Invalid release type')
    spec = json.loads((Path('releases') / (tag + '.json')).read_text())
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 .()_-]*\.exe', spec['installer']), 'Invalid installer name')
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*\.exe', spec['asset']), 'Invalid public asset name')
    require(re.fullmatch(r'[0-9a-f]{64}', spec['sha256']), 'Invalid tested SHA-256')
    require(isinstance(spec['changelog'], list) and any(spec['changelog']), 'Missing changelog')
    notes = '\n'.join(spec['changelog'])
    repo = os.environ['GITHUB_REPOSITORY']
    run = api('actions/runs/' + run_id)
    require(run['path'] == '.github/workflows/xp-installer.yml' and run['head_branch'] == 'main'
            and run['head_repository']['full_name'] == repo and run['event'] == 'workflow_dispatch'
            and run['status'] == 'completed' and run['conclusion'] == 'success',
            'Select a successful main-branch XP installer build from this repository')
    require(re.fullmatch(r'[0-9a-f]{40}', run['head_sha']), 'Missing source commit')
    listing = api('actions/runs/' + run_id + '/artifacts')
    require(listing['total_count'] == 1, 'Expected one build artifact')
    art, = listing['artifacts']
    require(not art['expired'] and art['name'].startswith('Forceware-XP-32bit-'), 'Build artifact unavailable')
    archive = folder / 'artifact.zip'
    with archive.open('wb') as output:
        subprocess.run(['gh', 'api', f"repos/{repo}/actions/artifacts/{art['id']}/zip"],
                       check=True, stdout=output)
    require('sha256:' + digest(archive) == art['digest'], 'Artifact archive hash mismatch')
    exe = folder / spec['asset']
    with zipfile.ZipFile(archive) as package:
        require(package.namelist() == [spec['installer']], 'Unexpected installer archive contents')
        info, = package.infolist()
        require(not stat.S_ISLNK(info.external_attr >> 16) and 0 < info.file_size <= 2**31,
                'Expected one regular installer within the release asset size limit')
        with package.open(info) as src, exe.open('xb') as out:
            shutil.copyfileobj(src, out)
    require(digest(exe) == spec['sha256'], 'Installer differs from the tested EXE')
    return dict(repository=repo, run=run_id, artifact=art['id'], commit=run['head_sha'],
                tag=tag, channel=channel, title=spec['title'], notes=notes,
                asset=spec['asset'], sha256=spec['sha256'])


def confirmation(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()


def draft_title(plan):
    return plan['title'] + ' [tested build ' + confirmation(plan)[:16] + ']'


def release_state(plan):
    tag = plan['tag']
    ref = api('git/ref/tags/' + tag, optional=True)
    releases = api('releases?per_page=100', pages=True)
    matching = [r for page in releases for r in page if r['tag_name'] == tag]
    require(len(matching) <= 1, 'Multiple releases use this tag')
    draft = matching[0] if matching else None
    if draft:
        if not draft['draft']:
            return 'Already published', None
        if (draft['name'] != draft_title(plan) or draft['target_commitish'] != plan['commit']
                or draft['body'].replace('\r\n', '\n') != plan['notes'] or draft['prerelease'] != (plan['channel'] == 'prerelease')):
            return 'Different draft already exists', None
    if ref and (ref['object']['type'] != 'commit' or ref['object']['sha'] != plan['commit']):
        return 'Tag already points elsewhere or is annotated', None
    return ('Resume matching draft' if draft else 'Ready to publish'), draft


def verify_asset(release, plan):
    assets = release['assets']
    require(len(assets) == 1 and assets[0]['name'] == plan['asset'] and assets[0]['state'] == 'uploaded'
            and assets[0]['digest'] == 'sha256:' + plan['sha256'], 'Release asset differs from the tested EXE')


def publish(plan, folder, draft):
    tag = plan['tag']
    pre = plan['channel'] == 'prerelease'
    if not draft:
        draft = api('releases', method='POST', data=dict(tag_name=tag, target_commitish=plan['commit'],
                    name=draft_title(plan), body=plan['notes'], prerelease=pre, draft=True))
    rid = draft['id']
    if not draft['assets']:
        url = f"https://uploads.github.com/repos/{plan['repository']}/releases/{rid}/assets?name={plan['asset']}"
        subprocess.run(['gh', 'api', '--method', 'POST', '-H', 'Content-Type: application/octet-stream',
                        '--input', str(folder / plan['asset']), '--silent', url], check=True)
    state, current = release_state(plan)
    require(state == 'Resume matching draft' and current['id'] == rid, 'Draft or tag changed')
    verify_asset(current, plan)
    if not api('git/ref/tags/' + tag, optional=True):
        api('git/refs', method='POST', data={'ref': 'refs/tags/' + tag, 'sha': plan['commit']})
    ref = api('git/ref/tags/' + tag)['object']
    require(ref['type'] == 'commit' and ref['sha'] == plan['commit'], 'Tag moved away from tested source')
    release = api(f'releases/{rid}', method='PATCH', data=dict(name=plan['title'], draft=False,
                  prerelease=pre, make_latest='false' if pre else 'true'))
    require(not release['draft'] and release['prerelease'] == pre, 'Unexpected release status')
    verify_asset(release, plan)
    if not pre:
        require(api('releases/latest')['id'] == rid, 'Stable release was not marked latest')
    print(release['html_url'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['preview', 'publish'])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        plan = checked_plan(os.environ['BUILD_RUN'], os.environ['RELEASE_TAG'], os.environ['RELEASE_CHANNEL'], folder)
        code = confirmation(plan)
        state, draft = release_state(plan)
        available = state in ('Ready to publish', 'Resume matching draft')
        with Path(os.environ['GITHUB_STEP_SUMMARY']).open('a') as summary:
            print(f"## {plan['title']}\n\n{state} · {plan['channel']} · `{plan['tag']}`\n", file=summary)
            print(f"Build [#{plan['run']}](https://github.com/{plan['repository']}/actions/runs/{plan['run']})"
                  f" · commit `{plan['commit']}`\n\n{plan['asset']} · SHA-256 `{plan['sha256']}`\n", file=summary)
            print(plan['notes'], file=summary)
            if available:
                print(f'\nPreview confirmation: `{code}`', file=summary)
        print(state)
        approved = os.environ.get('PREVIEW_CONFIRMATION', '')
        if approved or args.mode == 'publish':
            require(approved == code, 'Confirmation differs from this preview')
            require(state != 'Already published', 'This release has already been published')
        if args.mode == 'publish':
            require(available, 'This tag or release is already in use')
            publish(plan, folder, draft)


if __name__ == '__main__':
    main()

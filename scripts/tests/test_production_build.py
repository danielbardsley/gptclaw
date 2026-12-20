"""Exercise the inert candidate build template with synthetic Git, ECR and Docker."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

TEMPLATE = Path(__file__).resolve().parents[2] / 'templates/production/v1/workflows/build.yml'
SOURCE = 'a' * 40
SOURCE_TREE = 'e' * 40
DIGEST = 'sha256:' + 'b' * 64
REGISTRY = '123456789012.dkr.ecr.us-east-1.amazonaws.com/build/bravo'
WORKFLOW = yaml.load(TEMPLATE.read_text(), Loader=yaml.BaseLoader)
BUILD = WORKFLOW['jobs']['build']
STEPS = {step['id']: step for step in BUILD['steps'] if 'id' in step}

# PATH is a task-owned directory, without cloud or container executables.
STUB = """#!/bin/bash
set -euo pipefail
printf '%s %s\\n' "${0##*/}" "$*" >> calls
case "${0##*/} $1" in
  'git rev-parse')
    if [[ "$2" == "HEAD:pilot" ]]; then echo "$PILOT_TREE"; else echo "$HEAD_SHA"; fi ;;
  'git cat-file') echo "$TYPE" ;;
  'docker login') read -r ignored ;;
  'docker logout') exit 0 ;;
  'docker buildx')
    while [[ "$1" != --metadata-file ]]; do shift; done
    printf '{"containerimage.digest":"%s"}' "$BUILD_DIGEST" > "$2" ;;
  'aws ecr')
    case "$2" in
      batch-get-image) echo "$PREVIOUS" ;;
      get-login-password) echo 'synthetic-input' ;;
      describe-images) echo "$OBSERVED" ;;
      wait) exit "$WAIT" ;;
      describe-image-scan-findings) echo "$SCAN" ;;
      *) exit 90 ;;
    esac ;;
  *) exit 91 ;;
esac
"""


class ProductionBuildTests(unittest.TestCase):
    def test_protected_dispatch_isolated_verification_and_pins(self):
        self.assertEqual(set(WORKFLOW['on']), {'workflow_dispatch'})
        self.assertEqual(WORKFLOW['permissions'], {'contents': 'read'})
        self.assertEqual(set(WORKFLOW['jobs']), {'verify', 'build'})
        verify = WORKFLOW['jobs']['verify']
        self.assertNotIn('permissions', verify)
        self.assertNotIn('environment', verify)
        self.assertIn('./pilot/verify.sh docker', [s.get('run') for s in verify['steps']])
        self.assertEqual(BUILD['needs'], 'verify')
        self.assertEqual(BUILD['environment'], 'build')
        self.assertEqual(BUILD['permissions'], {
            'contents': 'read', 'id-token': 'write', 'attestations': 'write'})
        for job in (verify, BUILD):
            self.assertEqual(job['if'], "github.ref == 'refs/heads/main' && github.ref_protected")
            for step in job['steps']:
                if 'uses' in step:
                    self.assertRegex(step['uses'], r'^[\w/-]+@[0-9a-f]{40}$')
                else:
                    subprocess.run(['bash', '-n', '-c', step['run']], check=True)
            self.assertEqual(job['steps'][0]['with'],
                             {'ref': '${{ github.sha }}', 'persist-credentials': 'false'})

    def test_attest_image_and_only_upload_the_attested_manifest(self):
        image = STEPS['image']['with']
        self.assertEqual(image['subject-digest'], '${{ steps.publish.outputs.digest }}')
        self.assertEqual(image['subject-name'], '${{ vars.REGISTRY }}')
        self.assertEqual(image['push-to-registry'], 'false')
        path = STEPS['candidate']['with']['subject-path']
        self.assertEqual(path, '${{ runner.temp }}/candidate.json')
        uploads = [s for s in BUILD['steps'] if s.get('uses', '').startswith('actions/upload-artifact@')]
        self.assertEqual(len(uploads), 1)
        self.assertEqual(uploads[0]['with']['path'], path)
        self.assertLess(BUILD['steps'].index(STEPS['candidate']), BUILD['steps'].index(uploads[0]))

    def run_steps(self, success, **overrides):
        with tempfile.TemporaryDirectory(prefix='build-simulation-') as directory:
            root = Path(directory)
            for name in ['git', 'docker', 'aws']:
                (root / name).write_text(STUB)
                (root / name).chmod(0o700)
            for name in ['jq', 'mktemp']:
                (root / name).symlink_to(shutil.which(name))
            env = dict(PATH=directory, RUNNER_TEMP=directory, GITHUB_SHA=SOURCE,
                       GITHUB_REPOSITORY='fixture/bravo', HEAD_SHA=SOURCE,
                       PILOT_TREE=SOURCE_TREE, TYPE='tree',
                       GITHUB_OUTPUT=str(root / 'output'), AWS_REGION='us-east-1',
                       BUILD_ROLE='arn:aws:iam::123456789012:role/build-bravo',
                       REGISTRY=REGISTRY, OBSERVED=DIGEST, BUILD_DIGEST=DIGEST, WAIT='0',
                       PREVIOUS='{"images":[],"failures":[{"failureCode":"ImageNotFound"}]}',
                       SCAN=self.scan())
            env.update(overrides)
            for step in ['scope', 'publish']:
                result = subprocess.run(['/bin/bash', '-c', STEPS[step]['run']], cwd=root,
                                        timeout=10, capture_output=True, env=env, text=True)
                if result.returncode:
                    break
                if step == 'scope':
                    self.assertEqual(STEPS['publish']['env']['SOURCE_TREE'], '${{ steps.scope.outputs.tree }}')
                    values = dict(line.split('=', 1) for line in (root / 'output').read_text().splitlines())
                    env['SOURCE_TREE'] = values['tree']
            self.assertEqual(result.returncode == 0, success, result.stderr)
            manifest = root / 'candidate.json'
            self.assertEqual(manifest.exists(), success)
            if success:
                self.assertEqual(json.loads(manifest.read_text()), {
                    'source': SOURCE, 'digest': DIGEST, 'registry': REGISTRY,
                    'repository': 'fixture/bravo', 'source_tree': SOURCE_TREE})
                self.assertIn('digest=' + DIGEST, (root / 'output').read_text())
            return (root / 'calls').read_text()

    @staticmethod
    def scan(status='COMPLETE', digest=DIGEST, **counts):
        return json.dumps({'imageId': {'imageDigest': digest},
                           'imageScanStatus': {'status': status},
                           'imageScanFindings': {'findingSeverityCounts': counts}})

    def test_build_once_pinned_to_tag_and_digest(self):
        calls = self.run_steps(True)
        self.assertEqual(calls.count('docker buildx build'), 1)
        self.assertIn(f'--tag {REGISTRY}:{SOURCE} --push', calls)
        self.assertIn('--repository-name build/bravo --image-id imageDigest=' + DIGEST, calls)

    def test_wrong_role_target_or_revision_prevents_registry_access(self):
        for overrides in [
            {'REGISTRY': REGISTRY.replace('build/', 'production/')},
            {'REGISTRY': REGISTRY.replace('bravo', 'alpha')},
            {'BUILD_ROLE': 'arn:aws:iam::123456789012:role/production'},
            {'AWS_REGION': 'us-west-2'}, {'HEAD_SHA': 'c' * 40},
            {'PILOT_TREE': 'invalid'}, {'TYPE': 'blob'},
        ]:
            with self.subTest(overrides=overrides):
                self.assertNotIn('aws ', self.run_steps(False, **overrides))

    def test_previous_or_uncertain_push_never_rebuilt(self):
        for previous in ['{"images":[{}],"failures":[]}', '{"images":[],"failures":[]}', '{}']:
            self.assertNotIn('docker ', self.run_steps(False, PREVIOUS=previous))

    def test_scan_timeout_bad_digest_or_findings_block_candidate(self):
        for overrides in [
            {'WAIT': '255'}, {'OBSERVED': 'sha256:' + 'd' * 64}, {'BUILD_DIGEST': 'latest'},
            {'SCAN': '{}'}, {'SCAN': self.scan(status='IN_PROGRESS')},
            {'SCAN': self.scan(digest='sha256:' + 'd' * 64)},
            {'SCAN': self.scan(HIGH=1)}, {'SCAN': self.scan(CRITICAL=1)},
        ]:
            with self.subTest(overrides=overrides):
                self.run_steps(False, **overrides)


if __name__ == '__main__':
    unittest.main()

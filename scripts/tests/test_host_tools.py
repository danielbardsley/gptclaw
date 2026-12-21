#!/usr/bin/env python3
"""Offline host-tool tests: all installers, network and systemd calls are fake."""
import copy
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path, PurePosixPath
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / 'infra/dev-host/lib/host_tools.py'
spec = importlib.util.spec_from_file_location('host_tools', HELPER)
ht = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ht)
BASE = ht.load(ROOT / 'infra/dev-host/host-tools.json')
PINS = {'aws-cli': '2.37.11', 'tailscale': '1.104.6', 'cloudwatch': '1.300073.2b1889-1', 'codex': '0.177.3'}
ARTIFACT = b'synthetic artifact'
SSM_DEB = 'amazon-ssm-agent.service'
SSM_SNAP = 'snap.amazon-ssm-agent.amazon-ssm-agent.service'
SSM_PROBE = ['/snap/amazon-ssm-agent/current/amazon-ssm-agent', '-version']
FORGE = ['sudo', '-u', 'forge', '-H']


def component(profile, adapter):
    return next(c for c in profile['components'] if c['adapter'] == adapter)


def candidate(version='1.0', host='archive.ubuntu.com'):
    return f'  Candidate: {version}\n  Version table:\n     {version} 500\n        500 http://{host}/ubuntu noble/main amd64 Packages\n'


class Fake:
    def __init__(self):
        self.calls = []
        self.present = True
        self.fail = None
        self.version = '1.0'
        self.versions = PINS.copy()
        self.paths = set()
        self.units = {SSM_DEB: 'not-found', SSM_SNAP: 'loaded'}
        self.snap = ('Name              Version     Rev    Tracking       Publisher             Notes\n'
                     'amazon-ssm-agent  3.3.4793.0  13349  latest/stable  aws-snap-publisher**  classic')
        self.artifact = ARTIFACT

    def __call__(self, args, optional=False, umask=-1):
        self.calls.append(args)
        if self.fail and self.fail in args:
            raise ht.ProfileError('synthetic command failure')
        if args[0] == 'dpkg-query':
            package = args[-1]
            key = 'cloudwatch' if package == 'amazon-cloudwatch-agent' else package
            return 'installed ' + self.versions.get(key, self.version) if self.present else None
        if args[:2] == ['systemctl', 'show']:
            return self.units[args[-1]]
        if args == ['snap', 'list', 'amazon-ssm-agent']:
            return self.snap
        if args == SSM_PROBE:
            return 'SSM Agent version: 3.3.4793.0'
        if args[0] == 'test':
            return '' if args[1] == '-e' and (self.present or args[-1] in self.paths) else None
        if '/usr/local/bin/aws' in args:
            return 'aws-cli/' + self.versions['aws-cli'] + ' Python/3.13 Linux/amd64'
        if args[0] == '/usr/bin/tailscale':
            return self.versions['tailscale'] + '\n  version details'
        if args[-1] == '--version' and 'forge' in args:
            return 'codex-cli ' + self.versions['codex']
        if args[:2] == ['apt-cache', 'policy']:
            return candidate(self.version)
        if args[0] == 'curl':
            Path(args[args.index('-o') + 1]).write_bytes(self.artifact)
        if (args[0] in ('apt-get', 'dpkg') or args[0].endswith('/aws/install')
                or args[:5] == FORGE + ['ln']):
            self.present = True
        return ''


class HostToolsTests(unittest.TestCase):
    def setUp(self):
        self.profile = copy.deepcopy(BASE)

    def synthetic_download(self, adapter):
        c = component(self.profile, adapter)
        c['version']['sha256'] = hashlib.sha256(ARTIFACT).hexdigest()
        return c

    def invalid(self, mutate):
        p = copy.deepcopy(self.profile)
        mutate(p)
        fake = Fake()
        with self.assertRaises(ht.ProfileError):
            ht.Provisioner(p, fake)
        self.assertEqual(fake.calls, [])

    def test_baseline_and_duplicate_json(self):
        ht.validate(BASE)
        self.assertTrue(all(c['version']['exception'] is None for c in BASE['components']))
        self.assertEqual({c['adapter']: c['version']['value'] for c in BASE['components']
                          if c['version']['policy'] == 'exact'}, PINS)
        ssm = component(BASE, 'ssm')
        self.assertEqual(ssm['source'], 'ami:ubuntu-noble/amazon-ssm-agent')
        self.assertEqual(ssm['version']['policy'], 'distribution')
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'p.json'
            p.write_text('{"schema_version":1,"schema_version":1}')
            with self.assertRaises(ht.ProfileError):
                ht.load(p)

    def test_invalid_shapes_and_unsafe_values_before_commands(self):
        mutations = [
            lambda p: p.update(schema_version=True),
            lambda p: p.update(schema_version=1.0),
            lambda p: p.update(schema_version=2),
            lambda p: p.update(extra='x'),
            lambda p: p.update(components={}),
            lambda p: p['target'].update(extra='x'),
            lambda p: p['components'].append(copy.deepcopy(p['components'][0])),
            lambda p: p['components'][0].update(adapter='shell'),
            lambda p: p['components'][0].update(identity='forge'),
            lambda p: p['components'][0].update(source='https://evil.invalid'),
            lambda p: p['components'][0].update(package='--allow-unauthenticated'),
            lambda p: p['components'][0].update(package='curl; id'),
            lambda p: p['components'][0].update(verification='sh -c id'),
            lambda p: p['components'][0].update(extra='x'),
            lambda p: p['components'][0]['version'].update(policy='latest'),
            lambda p: p['components'][0]['version'].update(value='$(id)'),
            lambda p: p['components'][0].pop('owner'),
            lambda p: p['components'][1].update(package=p['components'][0]['package']),
            lambda p: p['components'].pop(),
            lambda p: p['components'].pop(0),
        ]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                self.invalid(mutate)

    def test_old_channels_and_even_future_waivers_are_rejected(self):
        old = {'ssm': 'snap:amazon-ssm-agent/latest/stable',
               'aws-cli': 'https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip',
               'tailscale': 'https://tailscale.com/install.sh',
               'cloudwatch': 'https://amazoncloudwatch-agent.s3.amazonaws.com/ubuntu/amd64/latest/amazon-cloudwatch-agent.deb',
               'codex': 'https://chatgpt.com/codex/install.sh'}
        for adapter, source in old.items():
            with self.subTest(adapter=adapter):
                self.invalid(lambda p: component(p, adapter).update(source=source))
                for expiry in ('2026-12-18', '2099-12-31'):
                    waiver = dict(owner='project owner', scope=adapter, reason='synthetic',
                                  approved_on='2026-12-11', expires_on=expiry, removal='remove')
                    self.invalid(lambda p: component(p, adapter)['version'].update(exception=waiver))
                    self.invalid(lambda p: component(p, adapter).update(
                        source=source, version=dict(policy='channel', value=None, sha256=None, exception=waiver)))

    def test_download_policy_is_exact_and_bound_to_version_and_origin(self):
        for adapter in PINS:
            with self.subTest(adapter=adapter):
                for change in ({'policy': 'distribution', 'value': None, 'sha256': None},
                               {'value': 'latest'}, {'value': None}, {'sha256': None}, {'sha256': 'g'*64}):
                    self.invalid(lambda p: component(p, adapter)['version'].update(change))
                source = component(self.profile, adapter)['source']
                for other in (source.replace('https://', 'http://'), source + '?version=other',
                              source.replace('https://', 'https://example.invalid/')):
                    self.invalid(lambda p: component(p, adapter).update(source=other))
                self.invalid(lambda p: component(p, adapter).update(source=source.replace(
                    PINS[adapter].removesuffix('-1'), '9.9.9')))
        self.invalid(lambda p: component(p, 'ssm')['version'].update(sha256='a'*64))
        self.invalid(lambda p: component(p, 'codex').update(identity='root'))
        for package in ('tailscale', 'amazon-cloudwatch-agent', 'amazon-ssm-agent'):
            with self.subTest(duplicate=package):
                self.invalid(lambda p: p['components'].append(
                    dict(p['components'][0], id='duplicate', package=package)))

    def test_selected_origin_and_version(self):
        ht.check_ubuntu_candidate(candidate())
        ht.check_ubuntu_candidate(candidate(host='us-east-1.ec2.archive.ubuntu.com'))
        for policy, selected in [(candidate(host='evil-ubuntu.example'), None),
                                 (candidate(), '9.9'),
                                 (candidate().replace('noble/main', 'jammy/main'), None),
                                 ('  Candidate: (none)', None),
                                 (candidate()+'        500 https://evil.invalid noble/main amd64 Packages\n',None)]:
            with self.assertRaises(ht.ProfileError):
                ht.check_ubuntu_candidate(policy, selected)

    def test_repeat_is_observation_only(self):
        fake = Fake()
        engine = ht.Provisioner(self.profile, fake)
        for _ in range(2):
            for c in self.profile['components']:
                engine.install(c)
        self.assertFalse(any(c[0] in ('apt-get', 'curl', 'sh', 'unzip', 'dpkg')
                             or (c[0] == 'snap' and c[1] != 'list')
                             or (c[0] == 'sudo' and c[-1] != '--version') for c in fake.calls))

    def test_install_missing_apt_and_no_silent_exact_fallback(self):
        fake = Fake(); fake.present = False
        engine = ht.Provisioner(self.profile, fake)
        engine.install(self.profile['components'][0])
        self.assertIn(['apt-get','install','-y','--no-install-recommends','--','ca-certificates'],fake.calls)
        c = self.profile['components'][0]
        c['version'].update(policy='exact',value='9.9')
        fake = Fake(); fake.present = False
        engine = ht.Provisioner(self.profile, fake)
        with self.assertRaises(ht.ProfileError): engine.install(c)
        self.assertFalse(any(x[0]=='apt-get' for x in fake.calls))

    def test_not_installed_dpkg_record_is_installed_and_verified(self):
        component = next(c for c in self.profile['components'] if c['package'] == 'nvme-cli')
        fake = Fake(); fake.present = False
        def runner(args, **kwargs):
            if args[0] == 'dpkg-query' and not fake.present:
                fake.calls.append(args)
                # dpkg-query can succeed for a known package that has no files.
                return 'not-installed'
            return fake(args, **kwargs)
        engine = ht.Provisioner(self.profile, runner)
        engine.install(component)
        self.assertEqual(engine.verify(component)['version'], fake.version)
        engine.install(component)
        self.assertEqual(fake.calls.count(
            ['apt-get', 'install', '-y', '--no-install-recommends', '--', 'nvme-cli']), 1)

    def test_partial_dpkg_records_refuse_installation(self):
        component = next(c for c in self.profile['components'] if c['package'] == 'nvme-cli')
        for status in ('config-files', 'half-installed', 'unpacked', 'half-configured',
                       'triggers-awaited', 'triggers-pending'):
            with self.subTest(status=status):
                fake = Fake()
                def runner(args, **kwargs):
                    if args[0] == 'dpkg-query':
                        fake.calls.append(args)
                        return status + ' 1.0'
                    return fake(args, **kwargs)
                with self.assertRaisesRegex(ht.ProfileError, 'not fully installed'):
                    ht.Provisioner(self.profile, runner).install(component)
                self.assertEqual(len(fake.calls), 1)
                self.assertEqual(fake.calls[0][0], 'dpkg-query')

    def test_existing_version_conflict_does_not_downgrade(self):
        c = self.profile['components'][0]
        c['version'].update(policy='exact',value='0.9')
        fake=Fake(); engine=ht.Provisioner(self.profile,fake)
        with self.assertRaises(ht.ProfileError): engine.install(c)
        self.assertFalse(any(x[0]=='apt-get' for x in fake.calls))

    def test_bad_artifact_never_executes(self):
        for adapter in PINS:
            with self.subTest(adapter=adapter):
                c = self.synthetic_download(adapter)
                fake = Fake()
                fake.present = False
                fake.artifact = b'corrupt'
                with self.assertRaisesRegex(ht.ProfileError, 'integrity'):
                    ht.Provisioner(self.profile, fake).install(c)
                self.assertEqual([a[0] for a in fake.calls if a[0] not in ('test', 'dpkg-query')], ['curl'])

    def test_download_failure_has_no_fallback(self):
        for adapter in PINS:
            with self.subTest(adapter=adapter):
                fake = Fake()
                fake.present = False
                fake.fail = 'curl'
                with self.assertRaises(ht.ProfileError):
                    ht.Provisioner(self.profile, fake).install(component(self.profile, adapter))
                self.assertEqual([a[0] for a in fake.calls if a[0] not in ('test', 'dpkg-query')], ['curl'])

    def test_exact_installers_verify_and_preserve_codex_identity(self):
        for adapter, version in PINS.items():
            with self.subTest(adapter=adapter):
                c = self.synthetic_download(adapter)
                fake = Fake()
                fake.present = False
                engine = ht.Provisioner(self.profile, fake)
                engine.install(c)
                self.assertEqual(engine.verify(c)['version'], version)
                downloads = [args for args in fake.calls if args[0] == 'curl']
                self.assertEqual(len(downloads), 1)
                self.assertIn(c['source'], downloads[0])
                artifact = downloads[0][downloads[0].index('-o') + 1]
                self.assertFalse(Path(artifact).exists())
                self.assertFalse(any('sh' in args or 'bash' in args for args in fake.calls))
                if adapter in ('tailscale', 'cloudwatch'):
                    self.assertIn(['dpkg', '-i', artifact], fake.calls)
                elif adapter == 'codex':
                    steps = [args for args in fake.calls if args[0] not in ('curl', 'test') and args[-1] != '--version']
                    base = '/home/forge/.codex/packages/standalone'
                    release = base + '/releases/' + version + '-x86_64-unknown-linux-musl'
                    self.assertEqual(steps, [
                        FORGE + ['mkdir', '-p', base + '/releases'],
                        FORGE + ['mkdir', release],
                        FORGE + ['tar', '-xzf', artifact, '--no-same-owner', '-C', release],
                        FORGE + ['ln', '-sT', 'bin/codex', release + '/codex'],
                        FORGE + ['ln', '-sT', release, base + '/current'],
                        FORGE + ['ln', '-sT', base + '/current/bin/codex', '/home/forge/.local/bin/codex'],
                    ])
                    probes = [args for args in fake.calls if args[-1] == '--version']
                    self.assertTrue(probes)
                    self.assertTrue(all(args[0] == 'sudo' and 'forge' in args for args in probes))

    def test_conflicting_installs_are_never_replaced(self):
        for adapter in PINS:
            with self.subTest(adapter=adapter):
                fake = Fake()
                fake.versions[adapter] = '2.0.0'
                with self.assertRaises(ht.ProfileError):
                    ht.Provisioner(self.profile, fake).install(component(self.profile, adapter))
                self.assertTrue(all(args[0] in ('test', 'dpkg-query') or args[-1] in ('version', '--version')
                                    for args in fake.calls))
        for adapter, path in [('aws-cli', '/usr/local/aws-cli'), ('cloudwatch', '/opt/aws/amazon-cloudwatch-agent'),
                              ('tailscale', '/usr/bin/tailscale')]:
            with self.subTest(tree=path):
                fake = Fake()
                fake.present = False
                fake.paths.add(path)
                with self.assertRaises(ht.ProfileError):
                    ht.Provisioner(self.profile, fake).install(self.synthetic_download(adapter))
                self.assertTrue(all(args[0] in ('test', 'dpkg-query', 'curl') for args in fake.calls))

    def test_tailscale_package_must_match_executable(self):
        fake = Fake()
        def runner(args, **kwargs):
            if args == ['/usr/bin/tailscale', 'version']:
                return '1.0.0'
            return fake(args, **kwargs)
        with self.assertRaisesRegex(ht.ProfileError, 'binary and package differ'):
            ht.Provisioner(self.profile, runner).install(component(self.profile, 'tailscale'))
        self.assertEqual([args[0] for args in fake.calls], ['dpkg-query'])

    def test_aws_installer_permissions_are_scoped(self):
        c = self.synthetic_download('aws-cli')
        fake = Fake(); fake.present = False
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            def runner(args, optional=False, umask=-1):
                if args[0].endswith('/aws/install'):
                    # Exercise the real subprocess wrapper with a synthetic installer.
                    ht.run([sys.executable, '-c',
                            "from pathlib import Path; import sys; p=Path(sys.argv[1]); "
                            "(p/'cli').mkdir(); (p/'cli'/'library').write_text('fixture')",
                            d], umask=umask)
                elif args[0] == 'unzip':
                    self.assertEqual(umask, 0o022)
                else:
                    self.assertEqual(umask, -1)
                return fake(args, optional=optional)
            previous = os.umask(0o027)
            try:
                ht.Provisioner(self.profile, runner).install(c)
                (root/'private').write_text('fixture')
            finally:
                os.umask(previous)
            self.assertEqual((root/'cli').stat().st_mode & 0o777, 0o755)
            self.assertEqual((root/'cli'/'library').stat().st_mode & 0o777, 0o644)
            self.assertEqual((root/'private').stat().st_mode & 0o777, 0o640)

    def test_receipt_requires_aws_execution_as_forge(self):
        fake = Fake()
        def denied(args, optional=False, **kwargs):
            if args[:4] == ['sudo', '-u', 'forge', '-H']:
                raise ht.ProfileError('synthetic permission denied')
            return fake(args, optional=optional, **kwargs)
        with self.assertRaisesRegex(ht.ProfileError, 'permission denied'):
            ht.Provisioner(self.profile, denied).receipt('1'*40)
        def mismatch(args, optional=False, **kwargs):
            if args[:4] == ['sudo', '-u', 'forge', '-H']:
                return 'aws-cli/2.0.0 synthetic'
            return fake(args, optional=optional, **kwargs)
        with self.assertRaisesRegex(ht.ProfileError, 'inconsistent'):
            ht.Provisioner(self.profile, mismatch).receipt('1'*40)
        self.assertEqual(ht.Provisioner(self.profile, fake).receipt('1'*40)['status'], 'passed')

    def test_retire_optional_package_preserves_others(self):
        optional=copy.deepcopy(self.profile['components'][0]); optional.update(id='optional-tool',package='ripgrep')
        before=copy.deepcopy(self.profile); before['components'].append(optional)
        ht.validate(before)
        fake=Fake(); engine=ht.Provisioner(self.profile,fake)
        engine.phase('base-packages')
        self.assertFalse(any('ripgrep' in x or 'remove' in x or 'autoremove' in x for x in fake.calls))

    def test_ssm_only_accepts_the_preinstalled_official_snap(self):
        c = component(self.profile, 'ssm')
        fake = Fake()
        receipt = ht.Provisioner(self.profile, fake).verify(c)
        self.assertEqual(receipt['version'], '3.3.4793.0')
        self.assertEqual(receipt['policy'], 'distribution')
        self.assertIn(SSM_PROBE, fake.calls)
        for deb, snap in [('loaded', 'loaded'), ('loaded', 'not-found'), ('not-found', 'not-found'),
                          ('not-found', 'masked'), (None, 'loaded')]:
            with self.subTest(deb=deb, snap=snap):
                fake = Fake()
                fake.units = {SSM_DEB: deb, SSM_SNAP: snap}
                with self.assertRaises(ht.ProfileError):
                    ht.Provisioner(self.profile, fake).install(c)
                self.assertTrue(all(args[:2] == ['systemctl', 'show'] for args in fake.calls))
        for change in [('aws-snap-publisher**', 'other**'), ('3.3.4793.0', '3.3.4794.0')]:
            with self.subTest(change=change):
                fake = Fake()
                fake.snap = fake.snap.replace(*change)
                with self.assertRaises(ht.ProfileError):
                    ht.Provisioner(self.profile, fake).install(c)
                self.assertTrue(all(args[:2] in (['systemctl', 'show'], ['snap', 'list']) or args == SSM_PROBE
                                    for args in fake.calls))

    def test_failed_final_verification_cannot_publish_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            state=Path(d); p=state/'profile.json'; p.write_text(json.dumps(self.profile))
            context=state/'context.json'; context.write_text(json.dumps({'deployment_revision':'1'*40}))
            (state/'host-tools.json').write_text('stale-success')
            with patch.object(ht,'STATE',state), patch.object(ht,'PROFILE',p), \
                 patch.object(ht,'CONTEXT',context), patch.object(ht,'check_target'), \
                 patch.object(ht,'__file__','/usr/local/libexec/gptclaw-host-tools'), \
                 patch.object(ht.os,'geteuid',return_value=0), \
                 patch('sys.argv',['host-tools','finish']), \
                 patch.object(ht.Provisioner,'verify',side_effect=ht.ProfileError('missing tool')):
                self.assertEqual(ht.main(),1)
            self.assertFalse((state/'host-tools.json').exists())
            self.assertFalse((state/'bootstrap-complete.json').exists())

    def test_receipt_complete_sanitized_and_failed_probe(self):
        fake=Fake(); engine=ht.Provisioner(self.profile,fake)
        receipt=engine.receipt('1'*40)
        self.assertEqual(len(receipt['components']),len(self.profile['components']))
        self.assertEqual(receipt['profile_digest'],ht.digest(self.profile))
        self.assertNotIn('source',json.dumps(receipt))
        fake.fail='--version'
        with self.assertRaises(ht.ProfileError): engine.receipt('1'*40)

    def test_atomic_interruption_and_invalidation_preserve_unrelated(self):
        with tempfile.TemporaryDirectory() as d:
            state=Path(d)
            for name in ('host-tools.json','bootstrap-complete.json','unrelated'):
                (state/name).write_text('old')
            ht.invalidate(state)
            self.assertEqual((state/'unrelated').read_text(),'old')
            with patch.object(ht.os,'replace',side_effect=OSError('synthetic interruption')):
                with self.assertRaises(OSError): ht.atomic(state/'host-tools.json',{'status':'passed'})
            self.assertFalse((state/'host-tools.json').exists())
            self.assertEqual(list(state.iterdir()),[state/'unrelated'])
            ht.atomic(state/'host-tools.json',{'status':'passed'})
            self.assertEqual((state/'host-tools.json').stat().st_mode & 0o777,0o644)

    def test_failed_cli_attempt_clears_stale_success_before_validation(self):
        with tempfile.TemporaryDirectory() as d:
            state=Path(d)
            profile=state/'profile.json'
            profile.write_text('{"schema_version":99}')
            for name in ('host-tools.json','bootstrap-complete.json'):
                (state/name).write_text('old-success')
            with patch.object(ht,'STATE',state), patch.object(ht,'PROFILE',profile), \
                 patch.object(ht,'__file__','/usr/local/libexec/gptclaw-host-tools'), \
                 patch.object(ht.os,'geteuid',return_value=0), \
                 patch('sys.argv',['host-tools','begin']), patch.object(ht,'run') as runner:
                self.assertEqual(ht.main(),1)
                runner.assert_not_called()
            self.assertFalse((state/'host-tools.json').exists())
            self.assertFalse((state/'bootstrap-complete.json').exists())

    def test_structural_schema_matches_baseline(self):
        import jsonschema
        schema=ht.load(ROOT/'infra/dev-host/host-tools.schema.json')
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.validate(BASE,schema)
        for change in ({'command': 'id'}, {'policy': 'channel'}, {'exception': {'expires_on': '2099-12-31'}}):
            p = copy.deepcopy(BASE)
            p['components'][0]['version'].update(change)
            with self.subTest(change=change), self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(p, schema)

    def test_checkout_cannot_provision(self):
        result=subprocess.run(['python3',str(HELPER),'begin'],capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('restricted',result.stdout)

    def test_forge_can_create_storage_beneath_local_parent(self):
        script = (ROOT/'infra/dev-host/templates/bootstrap-forge.sh.tftpl').read_text()
        phase = script.split('current_phase="forge-user"', 1)[1].split(
            'current_phase="project-volume"', 1)[0]
        ownership = {'/home/forge': ('forge', 'forge')}
        for line in phase.splitlines():
            args = shlex.split(line)
            if args[:2] != ['install', '-d']:
                continue
            owner = (args[args.index('-o') + 1], args[args.index('-g') + 1])
            targets = args[args.index('-m') + 2:]
            for target in targets:
                path = PurePosixPath(target)
                # GNU install creates implicit parents as its root caller;
                # -o/-g apply only to explicit directory operands.
                for parent in reversed(path.parents):
                    ownership.setdefault(str(parent), ('root', 'root'))
                ownership[str(path)] = owner
        self.assertEqual(ownership['/home/forge/.local'], ('forge', 'forge'),
                         'forge must own .local to create rootless engine storage')
        self.assertEqual(ownership['/home/forge/.local/bin'], ('forge', 'forge'))

    def test_bootstrap_invalidation_and_phase_order(self):
        s=(ROOT/'infra/dev-host/templates/bootstrap-forge.sh.tftpl').read_text()
        self.assertLess(s.index('rm -f /var/lib/gptclaw/bootstrap-complete.json'),s.index('command -v python3'))
        self.assertLess(s.index('phase base-packages'),s.index('current_phase="forge-user"'))
        self.assertLess(s.index('current_phase="host-policy"'),s.index('phase codex'))
        self.assertLess(s.index('host-tools finish'),s.index('mv /var/lib/gptclaw/.bootstrap-complete'))
        self.assertNotIn('apt-get install',s)
        self.assertNotIn('curl -fsSL',s)


if __name__=='__main__':
    unittest.main(verbosity=2)

"""Run the SPEC-055 registration and publication contracts with private synthetic fixtures."""
import copy
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import yaml

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "templates/production/v1"
sys.path.insert(0, str(KIT))
import enrol
import inventory
import launch
import publication
import registration
import release
sys.path.pop(0)

SHA = "a" * 40
REQUEST = "b" * 32
RECEIPT = "c" * 64
REPO = "operator/gptclaw"


class Registration(unittest.TestCase):
    def setUp(self):
        self.ledger = launch.read(KIT / "examples/enrolment-inventory.json")
        self.setup = launch.read(KIT / "examples/enrolment-setup.json")
        self.project = self.setup["project"]
        self.now = dt.datetime.now(dt.UTC)
        self.deadline = (self.now + dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.anchors = {r: dict(workspace_id="ws-" + r, state_version_id="sv-" + r)
                        for r in ("bootstrap", "foundation")}

    def packet(self, phase="publisher"):
        checks = dict.fromkeys(registration.required_evidence(phase), RECEIPT)
        with patch.object(enrol.access_window, "capture", return_value=self.anchors):
            return enrol.make_request(None, self.setup, self.ledger, phase, self.deadline, checks)

    def active(self):
        ledger = self.ledger
        for phase, change in [("publisher", self.project), ("connect", {}), ("permit", {"workspace_id": "ws-one"}),
                              ("registry", {}), ("activate", {})]:
            ledger = inventory.advance(ledger, phase, "alpha", change)
        return ledger

    def test_private_phase_packages_and_inventory(self):
        ledger = self.ledger
        for phase, key, change, adds, updates in [
            ("bootstrap-check", "", {}, 0, 0), ("foundation-check", "", {}, 0, 0),
            ("publisher", "alpha", self.project, 8, 0), ("connect", "alpha", {}, 11, 0),
            ("permit", "alpha", {"workspace_id": "ws-one"}, 0, 3),
            ("registry", "alpha", {}, 1, 1), ("activate", "alpha", {}, 21, 2),
        ]:
            root, ledger, archive, files, actions = inventory.package(ledger, phase, key, change, self.setup["account"])
            release.check_archive(archive, files)
            self.assertEqual(sum(v == "create" for v in actions.values()), adds)
            self.assertEqual(sum(v == "update" for v in actions.values()), updates)
            config = json.loads(files[root + "/deployment.auto.tfvars.json"])
            self.assertNotIn("github_tokens", config)
            self.assertNotIn("publisher_keys", config)
            self.assertNotIn("bootstrap_session", config)
            self.assertFalse(any("tests/" in k or k.endswith("override.tf") for k in files))
        self.assertEqual(len(inventory.assets(ledger, "bootstrap")), 54)
        self.assertEqual(len(inventory.assets(ledger, "foundation")), 3)

    def test_deferred_dns_keeps_registration_and_terraform_identical(self):
        bound = self.ledger
        deferred = dict(bound, parent_zone=None, zone_id=None)
        for phase, key, change in [
            ("bootstrap-check", "", {}), ("foundation-check", "", {}), ("github-issuer", "", {}),
            ("publisher", "alpha", self.project), ("connect", "alpha", {}),
            ("permit", "alpha", {"workspace_id": "ws-one"}), ("registry", "alpha", {}),
            ("activate", "alpha", {}),
        ]:
            with self.subTest(phase=phase):
                args = phase, key, change, self.setup["account"]
                root, bound, _, files, actions = inventory.package(bound, *args)
                other, deferred, archive, rendered, planned = inventory.package(deferred, *args)
                release.check_archive(archive, files)
                self.assertEqual((other, rendered, planned), (root, files, actions))
                self.assertEqual(deferred, dict(bound, parent_zone=None, zone_id=None))
                if key:
                    self.assertEqual(inventory.registration(bound, key), inventory.registration(deferred, key))

        # A request cannot drop an accepted zone by changing the private inventory.
        packet = self.packet()
        seal = launch.digest(self.ledger)
        packet["ledger"] = dict(self.ledger, parent_zone=None, zone_id=None)
        with self.assertRaisesRegex(launch.Blocked, "stale private registry"):
            registration.validate(packet, seal, dt.datetime.now(dt.UTC))

    def test_private_reservations_do_not_select_an_application_architecture(self):
        ledger = inventory.advance(dict(self.ledger, parent_zone=None, zone_id=None), "github-issuer", "", {})
        original = dict(self.project, peak=dict.fromkeys(self.project["peak"], 0))
        alternate = dict(self.project, domain="reserved", cidr="10.3.0.0/16")
        left = right = ledger
        for phase, change in [("publisher", None), ("connect", {}), ("permit", {"workspace_id": "ws-one"}),
                              ("registry", {}), ("activate", {})]:
            with self.subTest(phase=phase):
                account = self.setup["account"]
                root, left, _, files, actions = inventory.package(
                    left, phase, "alpha", original if change is None else change, account)
                other, right, _, rendered, planned = inventory.package(
                    right, phase, "alpha", alternate if change is None else change, account)
                self.assertNotEqual(launch.digest(left), launch.digest(right))
                self.assertEqual((other, rendered, planned), (root, files, actions))
        first, second = (inventory.registration(record, "alpha") for record in (left, right))
        self.assertEqual(first, second)
        self.assertEqual(publication.files(first, "deploy", SHA, REQUEST),
                         publication.files(second, "deploy", SHA, REQUEST))
        self.assertTrue({"cidr", "domain", "peak", "allocation_usd"}.isdisjoint(first))

    def test_dns_pair_and_project_label_are_explicit(self):
        for missing in ("parent_zone", "zone_id"):
            with self.subTest(missing=missing), self.assertRaises(launch.Blocked):
                inventory.validate({k: v for k, v in self.ledger.items() if k != missing})
        for invalid in [dict(parent_zone=None), dict(zone_id=None), dict(parent_zone="", zone_id=""),
                        dict(parent_zone=False, zone_id=False), dict(parent_zone="bad..zone"), dict(zone_id="bad")]:
            with self.subTest(invalid=invalid), self.assertRaises(launch.Blocked):
                inventory.validate(dict(self.ledger, **invalid))
        long_zone = ".".join(["a" * 62] * 4)
        with self.assertRaises(launch.Blocked):
            inventory.advance(dict(self.ledger, parent_zone=long_zone), "publisher", "alpha", self.project)
        deferred = dict(self.ledger, parent_zone=None, zone_id=None)
        for label in (None, "", "Bad", "a.b"):
            with self.subTest(label=label), self.assertRaises(launch.Blocked):
                inventory.advance(deferred, "publisher", "alpha", dict(self.project, domain=label))

    def test_github_issuer_only_once_without_project_or_private_github_inputs(self):
        seal = launch.digest(self.ledger)
        packet = self.packet("github-issuer")
        self.assertEqual((packet["selected"], packet["change"]), ("", {}))
        evidence = packet["evidence"]
        for field in ("bootstrap_no_change", "foundation_no_change"):
            bad = copy.deepcopy(packet)
            del bad["evidence"]["checks"][field]
            with self.assertRaises(launch.Blocked):
                registration.validate(bad, seal, dt.datetime.now(dt.UTC))
        for field, value in [("hcp_used", 490), ("release_sha", SHA), ("workspace_id", "ws-product"),
                             ("terminal_run", "run-product")]:
            with self.assertRaises(launch.Blocked):
                registration.validate(dict(packet, evidence=dict(evidence, **{field: value})), seal, dt.datetime.now(dt.UTC))
        evidence["hcp_used"] = 489  # Ten reserved plus the issuer exactly fill the account.
        managed = registration.validate(packet, seal, dt.datetime.now(dt.UTC))
        self.assertEqual(managed, dict(self.ledger, github_issuer="managed", generation=1))
        for ledger, key, change in [(managed, "", {}), (self.active(), "", {}), (self.ledger, "alpha", {}),
                                    (self.ledger, "", {"audience": "other"})]:
            with self.assertRaises(launch.Blocked):
                inventory.advance(ledger, "github-issuer", key, change)
        with self.assertRaises(launch.Blocked):
            inventory.validate(dict(managed, github_issuer="external"))
        client = Mock()
        client.api.return_value = {"data": {"id": "sv-bootstrap", "attributes": {"status": "finalized"},
                                            "relationships": {"run": {"data": {"id": "run-prior"}}}}}
        with patch.dict(os.environ), patch.object(registration.continuation, "execute") as execute:
            registration.execute(client, packet, "plan", "", REPO, SHA, seal)
        _, _, context, payload, files, expected = execute.call_args.args
        release.check_archive(payload, files)
        self.assertNotIn("bootstrap/aliases.tf.json", files)
        self.assertEqual(context["sensitive_inputs"], [])
        self.assertEqual(expected, {**dict.fromkeys(registration.continuation.BOOTSTRAP, "no-op"),
                                    registration.continuation.GITHUB_ISSUER: "create"})
        later = inventory.package(managed, "publisher", "alpha", self.project, self.setup["account"])
        self.assertEqual(later[-1][registration.continuation.GITHUB_ISSUER], "no-op")

    def test_account_only_cli_baselines_confirmation_and_clean_refresh(self):
        self.ledger.update(parent_zone=None, zone_id=None)
        settings = dict(self.setup, selected="", project={})
        seal = launch.digest(self.ledger)
        steps = []
        names = set()

        def gh(*args, data=None):
            nonlocal seal
            if args[:2] == ("variable", "set"):
                seal = args[-1]
            elif args[:2] == ("variable", "get"):
                return "true" if args[2] == "REGISTRATION_ENABLED" else seal
            elif args[:2] == ("secret", "set"):
                names.add(args[2])
            elif args[:2] == ("secret", "delete"):
                names.remove(args[2])
            else:
                self.fail("unexpected GitHub operation")

        def result(repo, operation, packet, sha, review=""):
            phase = packet["phase"]
            steps.append((phase, operation))
            if phase == "github-issuer":
                if operation == "plan":
                    return "review-required", RECEIPT
                self.assertEqual(review, RECEIPT)
                return "deployed-unverified", RECEIPT
            self.assertEqual(operation, "plan")
            return "no-change", launch.digest(packet)

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(enrol, "gh", side_effect=gh),
            patch.object(enrol.access_window, "capture", return_value=self.anchors),
            patch.object(enrol.access_window, "check", side_effect=[set()] + [
                name for _ in range(4) for name in ({registration.TOKEN}, enrol.access_window.NAMES, {registration.TOKEN})
            ]),
            patch.object(enrol.access_window, "window") as window,
            patch.object(enrol, "result", side_effect=result),
            patch.object(enrol, "api", return_value={"sha": SHA}),
            patch.object(enrol, "repository") as product,
            patch("builtins.print"),
            patch("builtins.input", side_effect=["github-issuer", "APPLY", "ACCEPT"]),
        ):
            folder = Path(directory)
            (folder / "setup.json").write_bytes(publication.encode(settings))
            (folder / "inventory.json").write_bytes(publication.encode(self.ledger))
            for operation in ("preflight", "register"):
                with patch.object(sys, "argv", ["enrol.py", operation, directory, REPO]):
                    enrol.main()
            window.assert_called_once_with(REPO, initial_account=(self.ledger["organization"], self.ledger["account_id"]))
            self.assertEqual(steps, [("bootstrap-check", "plan"), ("foundation-check", "plan"),
                                     ("github-issuer", "plan"), ("github-issuer", "apply"), ("bootstrap-check", "plan")])
            product.assert_not_called()
            self.assertEqual(names, set())
            self.assertFalse(list(folder.glob("export-*")))
            updated = launch.read(folder / "inventory.json")
            self.assertEqual(updated, dict(self.ledger, generation=1, github_issuer="managed"))
            self.assertEqual(seal, launch.digest(updated))

    def test_registry_limits_and_no_skipping(self):
        for change in [
            dict(cidr="10.1.0.0/16"), dict(cidr="10.2.0.0/24"), dict(cidr="10.2.0.3/16"),
            dict(allocation_usd=101), dict(peak=dict(self.project["peak"], rds=6)),
            dict(peak={"mail": 1}), dict(peak=dict(self.project["peak"], compute=True)),
            dict(domain="Bad"), dict(repository="gptclaw"), dict(extra="unreviewed"),
            dict(publisher_workflow="owner/gptclaw/.github/workflows/enrolment-publish.yml@main"),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                inventory.advance(self.ledger, "publisher", "alpha", dict(self.project, **change))
        for phase, key, change in [("publisher", "retired", self.project), ("activate", "alpha", {}),
                                   ("registry", "alpha", {}), ("foundation-check", "alpha", {})]:
            with self.assertRaises(ValueError):
                inventory.advance(self.ledger, phase, key, change)

    def test_second_project_cannot_reuse_an_allocation(self):
        first = self.active()
        second = dict(self.project, repository="other", repository_id=125, cidr="10.3.0.0/16",
                      domain="beta", installation_id=611, publisher_app_id=571,
                      subject="repo:operator/other:ref:refs/heads/main")
        root, updated, _, files, actions = inventory.package(first, "publisher", "beta", second, self.setup["account"])
        self.assertEqual(updated["projects"]["alpha"], first["projects"]["alpha"])
        self.assertTrue(all(actions[k] == "no-op" for k in inventory.assets(first, root)))
        aliases = json.loads(files["bootstrap/aliases.tf.json"])["provider"]["github"]
        self.assertEqual([x["alias"] for x in aliases], ["repo_alpha", "repo_beta"])
        self.assertNotEqual(aliases[0]["token"], aliases[1]["token"])
        deferred = dict(first, parent_zone=None, zone_id=None)
        inventory.advance(deferred, "publisher", "beta", second)
        with self.assertRaisesRegex(launch.Blocked, "duplicate"):
            inventory.advance(deferred, "publisher", "beta", dict(second, domain=self.project["domain"]))
        for field in ["repository", "repository_id", "domain", "cidr", "installation_id", "publisher_app_id"]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                inventory.advance(first, "publisher", "beta", dict(second, **{field: self.project[field]}))

    def test_request_version_age_ledger_and_headroom(self):
        packet = self.packet()
        seal = launch.digest(self.ledger)
        self.assertEqual(registration.validate(packet, seal, self.now + dt.timedelta(seconds=1))["generation"], 1)
        for key, value in [("expires_at", "2001-01-01T00:00:00Z"), ("request_id", ""), ("version", True),
                           ("ledger", dict(self.ledger, generation=1))]:
            with self.assertRaises(ValueError):
                registration.validate(dict(packet, **{key: value}), seal, dt.datetime.now(dt.UTC))
        for key, value in [("hcp_used", 460), ("observed_at", "2001-01-01T00:00:00Z"), ("checks", {})]:
            changed = dict(packet, evidence=dict(packet["evidence"], **{key: value}))
            with self.assertRaises(ValueError):
                registration.validate(changed, seal, dt.datetime.now(dt.UTC))

    def test_automatic_lookup_and_confirmation_is_bound_to_review(self):
        packet = self.packet()
        client = Mock()
        client.api.return_value = {"data": {"id": "sv-bootstrap", "attributes": {"status": "finalized"},
                                            "relationships": {"run": {"data": {"id": "run-prior"}}}}}
        with patch.object(registration.continuation, "resolve_run_id", return_value="run-picked"), \
                patch.object(registration.continuation, "execute") as execute, \
                patch.object(release, "current_main"):
            execute.return_value = {"status": "review-required", "receipt_sha256": RECEIPT}
            for review in ("", "d" * 64):
                with self.assertRaises(ValueError):
                    registration.execute(client, packet, "apply", review, REPO, SHA, launch.digest(self.ledger))
            self.assertEqual([c.args[1] for c in execute.call_args_list], ["observe"])
            registration.execute(client, packet, "apply", RECEIPT, REPO, SHA, launch.digest(self.ledger))
            self.assertEqual(execute.call_args.args[1], "apply")
            self.assertEqual(execute.call_args.kwargs, {"rid": "run-picked", "review": RECEIPT})
            self.assertEqual(execute.call_args.args[2]["sensitive_inputs"],
                             ["TF_VAR_github_tokens", "TF_VAR_publisher_keys"])

    def test_export_is_minimal_and_not_an_application_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                enrol.private(ROOT)
            dest = enrol.export(root, self.active(), "alpha")
            exported = launch.read(dest / "environments/production/enrolment.json")
            publication.validate(exported)
            self.assertEqual({"main.tf", ".terraform.lock.hcl"},
                             {p.name for p in (dest / "enrolment/product").iterdir()})
            self.assertFalse((dest / "product").exists())
            text = json.dumps(exported)
            for private in ("administrator_arn", "alert_email", "allocation_usd", "capacity", "notification_user_id"):
                self.assertNotIn(private, text)
            self.assertIn(exported["publisher_workflow"], (dest / ".github/workflows/enrolment-deploy.yml").read_text())

    def test_receipt_must_be_terminal_exact_and_unique(self):
        reg = inventory.registration(self.active(), "alpha")
        url = "https://app.terraform.io/app/Example/workspaces/alpha-production/runs/run-one"
        row = {"url": f"https://api.github.com/repos/operator/example/statuses/{SHA}",
               "target_url": url, "creator": {"type": "Bot", "id": reg["hcp_bot_id"]},
               "state": "success", "description": "Applied"}
        def receipt(rows):
            return publication.receipt(reg, SHA, lambda path:
                                       {"total_count": 0, "check_runs": []} if "check-runs" in path else rows)
        self.assertEqual(receipt([row]), ("run-one", "applied"))
        for changed in [dict(description="Plan succeeded"), dict(target_url=url + "/other"),
                        dict(url=row["url"][:-1] + "b"),
                        dict(creator={"type": "User", "id": reg["hcp_bot_id"]}), dict(state="failure")]:
            try:
                outcome = receipt([dict(row, **changed)])
            except ValueError:
                continue
            self.assertIsNone(outcome)
        self.assertEqual(receipt([row, dict(row, state="pending", description="Planning")]), ("run-one", "applied"))
        for outcome in ("failure", "error"):
            with self.assertRaises(ValueError):
                receipt([dict(row, state=outcome, description="Apply errored"), row])
        check = {"app": {"id": reg["hcp_app_id"]}, "head_sha": SHA, "details_url": url,
                 "status": "completed", "conclusion": "cancelled", "output": {"title": "Run cancelled"}}
        with self.assertRaises(ValueError):
            publication.receipt(reg, SHA, lambda path: {"total_count": 1, "check_runs": [check]}
                                if "check-runs" in path else [row])
        with self.assertRaises(ValueError):
            receipt([row, row])
        with self.assertRaises(ValueError):
            receipt([dict(row, description="errored")])

    def test_push_selects_create_then_update_and_refresh_only_preserves_tag(self):
        reg = inventory.registration(self.active(), "alpha")
        with patch.object(publication, "previous", return_value=("registered", REQUEST, "")):
            self.assertEqual(publication.effective(reg, SHA, "d" * 40, None)["revision"], "")
        with patch.object(publication, "previous", return_value=("deploy", REQUEST, "e" * 40)):
            self.assertEqual(publication.effective(reg, SHA, "d" * 40, None)["revision"], SHA)
            refresh = dict(reg, revision="refresh")
            self.assertEqual(publication.operation(refresh), "refresh")
            self.assertEqual(publication.effective(refresh, SHA, "d" * 40, None)["revision"], "e" * 40)

    def test_read_only_session_and_readback_reject_sibling(self):
        reg = inventory.registration(self.active(), "alpha")
        session = "arn:aws:sts::111122223333:assumed-role/read-alpha-production/readback-10"
        arn = "arn:aws:logs:us-east-1:111122223333:log-group:/ecs/alpha-production"
        group = {"logGroupName": "/ecs/alpha-production", "arn": arn + ":*", "creationTime": 1, "retentionInDays": 30}
        tags = {"Environment": "production", "Project": "alpha", "Workload": "alpha-production", "ManagedBy": "Terraform"}
        with patch.dict(os.environ, GITHUB_RUN_ID="10"):
            for values in [[{"Arn": "other"}], [{"Arn": session}, {"logGroups": []}],
                           [{"Arn": session}, {"logGroups": [group]}, {"tags": dict(tags, Revision=SHA)}]]:
                with self.assertRaises(ValueError):
                    publication.readback(reg, SHA, Mock(side_effect=values))
            result = publication.readback(reg, SHA, Mock(side_effect=[
                {"Arn": session}, {"logGroups": [group]}, {"tags": tags}]))
            self.assertEqual(result["identity"], arn)

    def test_acceptance_resumes_only_the_exact_interrupted_proposal(self):
        packet = self.packet()
        after = inventory.advance(self.ledger, "publisher", "alpha", self.project)
        old, new = launch.digest(self.ledger), launch.digest(after)
        with tempfile.TemporaryDirectory() as directory, patch.object(enrol, "gh") as gh:
            folder = Path(directory)
            state = folder / "inventory.json"
            state.write_bytes(publication.encode(self.ledger))
            proposal = folder / ("proposed-" + packet["request_id"] + ".json")
            with patch.object(enrol, "pin", return_value=old), patch("builtins.input", side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    enrol.accepted(folder, REPO, packet, after)
                self.assertEqual(launch.read(proposal), after)
                with self.assertRaises(ValueError):
                    enrol.accepted(folder, REPO, packet, self.active())
                gh.assert_not_called()
            with patch.object(enrol, "pin", side_effect=[old, old, new]), patch("builtins.input", return_value="ACCEPT"):
                enrol.accepted(folder, REPO, packet, after)
            gh.assert_called_once()
            self.assertEqual(launch.read(state), after)
            self.assertFalse(proposal.exists())

    def test_guided_setup_switches_credentials_and_completes_all_stages(self):
        steps = []
        prompts = []
        choices = iter(["publisher", "", "connect", "initialize", "permit", "registry", "activate", "close"])

        def choose(prompt):
            prompts.append(prompt)
            return next(choices)

        def run(folder, repo, packet, sha):
            phase = packet["phase"]
            steps.append(phase)
            current = launch.read(folder / "inventory.json")
            self.assertEqual(packet["ledger"], current)
            updated = registration.validate(packet, launch.digest(current), dt.datetime.now(dt.UTC))
            if phase == "publisher":
                self.assertIn("TF_VAR_publisher_keys", prompts[-1])
            if phase == "permit":
                self.assertEqual(packet["evidence"]["terminal_run"], "run-registered")
            (folder / "inventory.json").write_bytes(publication.encode(updated))
            return RECEIPT

        def tip(reg, phase):
            publication.validate(reg)
            return SHA, "" if phase in {"connect", "initialize"} else "run-registered"

        with tempfile.TemporaryDirectory() as directory, patch.object(enrol, "run_step", side_effect=run), \
                patch.object(enrol.access_window, "window") as window, \
                patch.object(enrol.access_window, "check", return_value=set()), \
                patch.object(enrol.access_window, "capture", return_value=self.anchors), \
                patch.object(enrol, "pin", return_value=launch.digest(self.ledger)), \
                patch.object(enrol, "gh", return_value="true"), patch.object(enrol, "product_review", side_effect=tip), \
                patch.object(enrol, "api", return_value={"sha": SHA}), patch("builtins.print"), \
                patch("builtins.input", side_effect=choose):
            folder = Path(directory)
            window.return_value.__enter__.return_value.api.return_value = {"data": {"id": "ws-one"}}
            (folder / "setup.json").write_bytes(publication.encode(self.setup))
            (folder / "inventory.json").write_bytes(publication.encode(self.ledger))
            enrol.register(folder, REPO)
            self.assertEqual(steps, ["bootstrap-check", "foundation-check", "publisher", "connect",
                                     "initialize", "permit", "registry", "activate"])
            self.assertEqual(launch.read(folder / "inventory.json"), self.active())
            self.assertEqual({p.name for p in folder.glob("export-*")},
                             {"export-provisional-1", "export-connected-2", "export-active-5"})
            for stage in ["export-provisional-1", "export-connected-2"]:
                root = folder / stage / "enrolment/product"
                self.assertEqual([p.name for p in root.iterdir()], ["main.tf"])
                self.assertEqual((root / "main.tf").read_bytes(), (KIT / "enrolment/inert/main.tf").read_bytes())
                self.assertFalse((folder / stage / "product").exists())
            # Export recovery never overwrites a directory from a previous attempt.
            repeated = enrol.export(folder, self.active(), "alpha")
            self.assertNotEqual(repeated, folder / "export-active-5")
            self.assertEqual((repeated / "enrolment/product/main.tf").read_bytes(),
                             (folder / "export-active-5/enrolment/product/main.tf").read_bytes())

    def test_controller_has_one_account_lock_and_no_product_secrets(self):
        controller = yaml.load((ROOT / ".github/workflows/foundation-registration.yml").read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(list(controller["on"]), ["workflow_dispatch"])
        self.assertEqual(controller["permissions"], {"contents": "read"})
        self.assertEqual(controller["concurrency"]["group"], "terraform-account-foundation")
        self.assertEqual(controller["jobs"]["registration"]["environment"], registration.ENVIRONMENT)
        self.assertNotIn("INITIAL_HCP_TOKEN", str(controller))
        self.assertNotIn("TF_VAR_bootstrap_session", str(controller))

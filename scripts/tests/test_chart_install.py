# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of the pure parts of the chart install check."""

import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import chart_install  # noqa: E402

KUBECONFIG = "/tmp/kubeconfig"


class Layouts(unittest.TestCase):
    def test_both_layouts_have_a_values_file_that_exists(self) -> None:
        for values, _ in chart_install.LAYOUTS.values():
            self.assertTrue((chart_install.CHART / "ci" / values).is_file(), values)

    def test_every_layout_asks_both_sites(self) -> None:
        for _, expectations in chart_install.LAYOUTS.values():
            self.assertEqual({e.component for e in expectations}, {"landing", "docs"})


class Workflow(unittest.TestCase):
    def test_the_ci_job_runs_the_cluster_on_docker(self) -> None:
        # The default engine is podman, rootless on the runner: k3s stops right after its start.
        text = (ROOT / ".github" / "workflows" / "check.yaml").read_text(encoding="utf-8")
        job = re.search(r"^  chart-install:\n((?:    .*\n|\n)+)", text, re.MULTILINE)
        assert job is not None
        self.assertIn("      ENGINE: docker\n", job.group(1))


class NegativeCase(unittest.TestCase):
    def test_the_patch_points_the_service_at_a_port_without_a_listener(self) -> None:
        command = chart_install.break_service_command(KUBECONFIG, "landing")
        self.assertIn(chart_install.service_name("landing"), command)
        self.assertIn(f'"targetPort":{chart_install.WRONG_PORT}', command[-1])
        self.assertNotEqual(chart_install.WRONG_PORT, 3000)


class Diagnosis(unittest.TestCase):
    def test_a_failed_test_prints_the_pods_their_description_and_their_logs(self) -> None:
        commands = [" ".join(c) for c in chart_install.diagnostic_commands(KUBECONFIG, "ns")]
        self.assertTrue(any(c.endswith("get pods --output wide") for c in commands))
        self.assertTrue(any("describe pods" in c for c in commands))
        self.assertTrue(any("logs" in c and "--all-containers" in c for c in commands))
        self.assertTrue(any("get events" in c for c in commands))
        self.assertTrue(all("--namespace ns" in c for c in commands))


class Commands(unittest.TestCase):
    def test_the_install_uses_the_local_images_and_never_pulls(self) -> None:
        command = chart_install.install_command(KUBECONFIG, "hosts-values.yaml")
        self.assertIn("landing.imagePullPolicy=Never", command)
        self.assertIn("docs.imageTag=local", command)
        self.assertIn("landing.imageRepository=localhost/audio-router-landing", command)

    def test_the_install_leaves_out_the_httproutes_that_the_cluster_cannot_hold(self) -> None:
        command = chart_install.install_command(KUBECONFIG, "hosts-values.yaml")
        self.assertIn("httpRouteEnabled=false", command)

    def test_the_site_images_are_built_on_the_published_base(self) -> None:
        commands = chart_install.build_commands("podman")
        self.assertEqual(len(commands), 2)
        self.assertFalse(any("--build-arg" in command for command in commands))


class Cluster(unittest.TestCase):
    def test_the_k3s_image_is_pinned_by_tag_and_digest(self) -> None:
        pattern = r"^rancher/k3s:v\d+\.\d+\.\d+-k3s\d+@sha256:[a-f0-9]{64}$"
        self.assertRegex(chart_install.K3S_IMAGE, pattern)

    def test_the_k3s_tag_is_the_kubernetes_version_of_kubectl(self) -> None:
        mise = (ROOT / "mise.toml").read_text(encoding="utf-8")
        match = re.search(r'^kubectl = "([^"]+)"', mise, re.MULTILINE)
        assert match is not None
        self.assertIn(f":v{match.group(1)}-k3s", chart_install.K3S_IMAGE)

    def test_the_cluster_is_privileged_local_and_enforces_the_policy(self) -> None:
        command = chart_install.cluster_command("docker", "n", 4242)
        self.assertIn("--privileged", command)
        self.assertIn("127.0.0.1:4242:6443", command)
        self.assertEqual([c for c in command if c.startswith("127.0.0.1")], ["127.0.0.1:4242:6443"])
        for component in ("traefik", "servicelb", "metrics-server"):
            self.assertIn(f"--disable={component}", command)
        self.assertNotIn("--disable-network-policy", command)

    def test_the_cluster_name_holds_the_process_id(self) -> None:
        self.assertEqual(chart_install.cluster_name(7), "audio-router-chart-7")

    def test_docker_saves_the_platform_of_the_machine(self) -> None:
        save = chart_install.save_command
        self.assertEqual(
            save("docker", "img", "a.tar", "x86_64"),
            ["docker", "save", "--output", "a.tar", "--platform", "linux/amd64", "img"],
        )
        self.assertIn("linux/arm64", save("docker", "img", "a.tar", "aarch64"))
        self.assertEqual(
            save("podman", "img", "a.tar", "x86_64"), ["podman", "save", "--output", "a.tar", "img"]
        )

    def test_the_kubeconfig_gets_the_published_port(self) -> None:
        raw = "server: https://127.0.0.1:6443\n"
        text = chart_install.kubeconfig_text(raw, 5555)
        self.assertEqual(text, "server: https://127.0.0.1:5555\n")


class Kubeconfig(unittest.TestCase):
    def test_every_command_names_the_kubeconfig(self) -> None:
        commands = [
            chart_install.install_command(KUBECONFIG, "hosts-values.yaml"),
            *chart_install.diagnostic_commands(KUBECONFIG, "ns"),
            chart_install.break_service_command(KUBECONFIG, "landing"),
            chart_install.policy_probe_command(KUBECONFIG, "img"),
        ]
        for command in commands:
            index = command.index("--kubeconfig")
            self.assertEqual(command[index + 1], KUBECONFIG)


class Policy(unittest.TestCase):
    def test_the_install_turns_the_network_policy_on(self) -> None:
        command = chart_install.install_command(KUBECONFIG, "hosts-values.yaml")
        self.assertIn("networkPolicyEnabled=true", command)

    def test_the_probe_runs_in_the_default_namespace_and_requests_both_ports(self) -> None:
        command = chart_install.policy_probe_command(KUBECONFIG, "img")
        self.assertEqual(command[command.index("--namespace") + 1], "default")
        self.assertIn("img", command)
        self.assertIn(":3000/healthz", command[-1])
        self.assertIn("-metrics.audio-router:9091/metrics", command[-1])

    def test_changing_only_the_digest_or_tag_updates_the_probe_command(self) -> None:
        digest = "a" * 64
        updated_digest = "b" * 64
        values = (
            "testImage:\n  repository: registry.example:5000/curlimages/curl\n"
            "  # The Helm test tag.\n"
            f'  tag: "8.24.0"\n  digest: "sha256:{digest}"\n'
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(chart_install, "CHART", Path(tmp)),
            patch.object(chart_install, "LAYOUTS", {"one-host": ("one-host-values.yaml", [])}),
            patch.object(chart_install, "start_cluster", return_value=KUBECONFIG),
            patch.object(chart_install, "port_forward", return_value=contextlib.nullcontext(0)),
            patch.object(chart_install, "check_negative", return_value=[]),
            patch.object(chart_install, "run", return_value="http: open\nmetrics: blocked") as run,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            for content, tag, expected_digest in (
                (values, "8.24.0", digest),
                (values.replace(digest, updated_digest), "8.24.0", updated_digest),
                (values.replace("8.24.0", "8.25.0"), "8.25.0", digest),
            ):
                with self.subTest(tag=tag, digest=expected_digest):
                    (Path(tmp) / "values.yaml").write_text(content, encoding="utf-8")
                    run.reset_mock()
                    self.assertEqual(chart_install.main([]), 0)
                    [command] = [
                        call.args[0] for call in run.call_args_list if "--image" in call.args[0]
                    ]
                    self.assertEqual(
                        command[command.index("--image") + 1],
                        f"registry.example:5000/curlimages/curl:{tag}@sha256:{expected_digest}",
                    )
                    self.assertIn(":3000/healthz", command[-1])
                    self.assertIn("-metrics.audio-router:9091/metrics", command[-1])

    def test_invalid_pins_fail_before_running_commands(self) -> None:
        prefix = '# Helm image\ntestImage:\n  repository: curlimages/curl\n  tag: "8.24.0"\n'
        digest = "a" * 64
        pinned = prefix + f'  digest: "sha256:{digest}"\n'
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(chart_install, "CHART", Path(tmp)),
            patch.object(chart_install, "run") as run,
        ):
            for contents, field, line in (
                (pinned.replace("curlimages/curl", "curlimages//curl"), "repository", 3),
                (pinned.replace("curlimages/curl", "curlimages/curl:8"), "repository", 3),
                (pinned.replace("8.24.0", "invalid:tag"), "tag", 4),
                (pinned.replace("8.24.0", ""), "tag", 4),
                (prefix + f'otherImage:\n  digest: "sha256:{digest}"\n', "digest", 2),
                (pinned.replace("sha256:", "sha256:sha256:"), "digest", 5),
                ("# Helm image\ntestImage:", "repository", 2),
            ):
                with (
                    self.subTest(contents=contents),
                    contextlib.redirect_stderr(io.StringIO()) as err,
                ):
                    values = Path(tmp) / "values.yaml"
                    values.write_text(contents, encoding="utf-8")
                    self.assertEqual(chart_install.main([]), 1)
                    self.assertIn(f"{values}:{line}: testImage.{field}", err.getvalue())
                    run.assert_not_called()

    def test_an_open_site_and_blocked_metrics_are_no_finding(self) -> None:
        self.assertEqual(chart_install.policy_findings("http: open\nmetrics: blocked\n"), [])

    def test_open_metrics_are_a_finding(self) -> None:
        findings = chart_install.policy_findings("http: open\nmetrics: open\n")
        self.assertEqual(len(findings), 1)
        self.assertIn("blocks nothing", findings[0])

    def test_a_blocked_site_is_a_finding(self) -> None:
        findings = chart_install.policy_findings("http: blocked\nmetrics: blocked\n")
        self.assertEqual(len(findings), 1)
        self.assertIn("cannot reach the site", findings[0])

    def test_a_missing_metrics_line_is_not_taken_for_a_policy_that_blocks_nothing(self) -> None:
        findings = chart_install.policy_findings("http: open\n")
        self.assertEqual(len(findings), 1)
        self.assertNotIn("blocks nothing", findings[0])

    def test_no_output_is_a_finding(self) -> None:
        self.assertEqual(len(chart_install.policy_findings("")), 1)


class Missing(unittest.TestCase):
    def test_an_answer_without_the_text_is_reported(self) -> None:
        expectation = chart_install.Expectation("docs", "/x", "https://example.com/x")
        self.assertEqual(len(chart_install.missing([expectation], {expectation: "nothing"})), 1)
        self.assertEqual(
            chart_install.missing([expectation], {expectation: "see https://example.com/x"}), []
        )
        self.assertEqual(len(chart_install.missing([expectation], {})), 1)


if __name__ == "__main__":
    unittest.main()

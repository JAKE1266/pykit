"""子网计算核心与 CLI 端到端测试(已知网络锚定)。"""

import contextlib
import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from pykit.ipcalc_network import contains, network_info, split_network
from pykit.commands.ipcalc import main


class NetworkInfoTest(unittest.TestCase):
    def test_v4_classic(self):
        info = network_info("192.168.1.0/24")
        self.assertEqual(info["cidr"], "192.168.1.0/24")
        self.assertEqual(info["network"], "192.168.1.0")
        self.assertEqual(info["broadcast"], "192.168.1.255")
        self.assertEqual(info["netmask"], "255.255.255.0")
        self.assertEqual(info["hostmask"], "0.0.0.255")
        self.assertEqual(info["usable_hosts"], 254)
        self.assertEqual(info["first_host"], "192.168.1.1")
        self.assertEqual(info["last_host"], "192.168.1.254")
        self.assertTrue(info["is_private"])

    def test_host_bits_normalized(self):
        info = network_info("192.168.1.5/24")
        self.assertEqual(info["cidr"], "192.168.1.0/24")  # 自动归一化

    def test_slash31(self):
        info = network_info("10.0.0.0/31")
        self.assertEqual(info["usable_hosts"], 2)
        self.assertEqual(info["first_host"], "10.0.0.0")
        self.assertEqual(info["last_host"], "10.0.0.1")

    def test_slash32(self):
        info = network_info("10.0.0.1/32")
        self.assertEqual(info["usable_hosts"], 1)
        self.assertEqual(info["first_host"], "10.0.0.1")
        self.assertEqual(info["last_host"], "10.0.0.1")

    def test_ipv6(self):
        info = network_info("2001:db8::/32")
        self.assertEqual(info["version"], 6)
        self.assertEqual(info["network"], "2001:db8::")
        self.assertEqual(info["prefix"], 32)

    def test_public_network(self):
        self.assertFalse(network_info("8.8.8.0/24")["is_private"])

    def test_invalid_cidr(self):
        with self.assertRaises(ValueError):
            network_info("not-a-network")
        with self.assertRaises(TypeError):
            network_info(None)


class SplitTest(unittest.TestCase):
    def test_split_count_and_first(self):
        subnets = split_network("10.0.0.0/8", 12)
        self.assertEqual(len(subnets), 16)
        self.assertEqual(subnets[0], "10.0.0.0/12")
        self.assertEqual(subnets[-1], "10.240.0.0/12")

    def test_split_by_two(self):
        subnets = split_network("192.168.1.0/24", 26)
        self.assertEqual(len(subnets), 4)
        self.assertEqual(subnets[0], "192.168.1.0/26")

    def test_validation(self):
        with self.assertRaises(ValueError):
            split_network("192.168.1.0/24", 24)   # 不变小
        with self.assertRaises(ValueError):
            split_network("192.168.1.0/24", 20)   # 不变小
        with self.assertRaises(ValueError):
            split_network("10.0.0.0/8", 40)       # 超过 v4 上限
        with self.assertRaises(ValueError):
            split_network("10.0.0.0/8", 21)       # 8192 个子网,超上限


class ContainsTest(unittest.TestCase):
    def test_contains(self):
        self.assertTrue(contains("192.168.1.0/24", "192.168.1.55"))
        self.assertFalse(contains("192.168.1.0/24", "192.168.2.1"))
        self.assertTrue(contains("10.0.0.0/8", "10.255.255.255"))

    def test_version_mismatch(self):
        with self.assertRaises(ValueError):
            contains("192.168.1.0/24", "2001:db8::1")


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            code = main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_human_report(self):
        code, out, err = self.run_cli("192.168.1.0/24")
        self.assertEqual(code, 0, err)
        for marker in ("网络地址", "广播地址", "可用主机", "254", "192.168.1.255"):
            self.assertIn(marker, out)

    def test_json_output(self):
        code, out, _ = self.run_cli("192.168.1.0/24", "--json")
        self.assertEqual(code, 0)
        info = json.loads(out)
        self.assertEqual(info["usable_hosts"], 254)
        self.assertEqual(info["prefix"], 24)

    def test_split_option(self):
        code, out, _ = self.run_cli("192.168.1.0/24", "--split", "26")
        self.assertEqual(code, 0)
        self.assertIn("192.168.1.0/26", out)
        self.assertIn("共 4 个", out)

    def test_split_limit(self):
        code, out, _ = self.run_cli("10.0.0.0/8", "--split", "12",
                                    "--limit", "3")
        self.assertEqual(code, 0)
        self.assertIn("其余 13 个未显示", out)

    def test_contains_option(self):
        code, out, _ = self.run_cli("192.168.1.0/24",
                                    "--contains", "192.168.1.55")
        self.assertEqual(code, 0)
        self.assertIn("是", out)
        code, out, _ = self.run_cli("192.168.1.0/24",
                                    "--contains", "192.168.2.1")
        self.assertIn("否", out)

    def test_contains_version_mismatch(self):
        code, out, _ = self.run_cli("192.168.1.0/24",
                                    "--contains", "2001:db8::1")
        self.assertEqual(code, 0)
        self.assertIn("版本不匹配", out)

    def test_invalid_cidr_exit(self):
        code, _, err = self.run_cli("not-a-network")
        self.assertEqual(code, 1)
        self.assertIn("错误", err)

    def test_split_guard(self):
        code, _, err = self.run_cli("10.0.0.0/8", "--split", "32")
        self.assertEqual(code, 1)
        self.assertIn("超过上限", err)

    def test_help_under_cp1252(self):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        env["PYTHONIOENCODING"] = "cp1252:strict"
        env["PYTHONUTF8"] = "0"
        result = subprocess.run(
            [sys.executable, "-m", "pykit", "ipcalc", "--help"], env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        self.assertIn("零依赖", result.stdout.decode("utf-8"))

    def test_json_under_cp1252(self):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        env["PYTHONIOENCODING"] = "cp1252:strict"
        env["PYTHONUTF8"] = "0"
        result = subprocess.run(
            [sys.executable, "-m", "pykit", "ipcalc", "192.168.1.0/24", "--json"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        self.assertEqual(json.loads(result.stdout.decode("utf-8"))["usable_hosts"], 254)


class VendoredLayoutTest(unittest.TestCase):
    def test_cjktable_lives_inside_the_package(self):
        """cjktable 以私有副本内嵌在 pykit 包内(与 wordwrap 共享同一份),不占顶层包名。"""
        src = Path(__file__).resolve().parents[1] / "src"
        self.assertFalse((src / "cjktable").exists(), "cjktable 不应再占用顶层包名")
        self.assertTrue(
            (src / "pykit" / "_vendor" / "cjktable" / "core.py").is_file(),
            "cjktable 应内嵌在 pykit/_vendor 下",
        )


if __name__ == "__main__":
    unittest.main()

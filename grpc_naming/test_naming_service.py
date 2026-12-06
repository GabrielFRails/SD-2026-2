"""Testes unitarios e de integracao multiprocesso para ASR11 (gRPC + Naming Service)."""

from __future__ import annotations

from concurrent import futures
import signal
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path

import client
import const
import naming_server

const.ensure_generated_on_path()

import grpc


BASE_DIR = Path(__file__).resolve().parent


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_for_port(host: str, port: int, timeout: float = 8.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.2)
            if s.connect_ex((host, port)) == 0:
                return
        time.sleep(0.05)
    raise TimeoutError(f"Porta {host}:{port} nao abriu em {timeout}s")


def _wait_for_lookup(
    ns: client.NamingDirectoryClient,
    service_name: str,
    expected_port: str | None = None,
    timeout: float = 8.0,
) -> tuple[str, str]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            ip, port = ns.lookup(service_name)
            if ip and port and (expected_port is None or port == expected_port):
                return ip, port
        except grpc.RpcError:
            pass
        time.sleep(0.1)
    raise TimeoutError(f"Servico '{service_name}' nao apareceu no Servico de Nomes.")


class TestNamingServiceOperations(unittest.TestCase):
    """Valida Bind, Lookup, Rebind, Unbind e casos de borda do Servico de Nomes."""

    def setUp(self) -> None:
        self.port = str(_free_port())
        self.server = naming_server.create_server("127.0.0.1", self.port)
        self.server.start()
        self.ns = client.NamingDirectoryClient("127.0.0.1", self.port)

    def tearDown(self) -> None:
        self.server.stop(grace=1).wait()

    def test_bind_lookup_rebind_unbind_lifecycle(self) -> None:
        # Lookup inicial vazio
        self.assertEqual(self.ns.lookup("AppSvc"), ("", ""))

        # Bind novo
        self.assertEqual(self.ns.bind("AppSvc", "10.0.0.1", "5001"), "OK")
        self.assertEqual(self.ns.lookup("AppSvc"), ("10.0.0.1", "5001"))

        # Bind duplicado deve retornar NOK sem sobrescrever
        self.assertEqual(self.ns.bind("AppSvc", "10.0.0.9", "9999"), "NOK")
        self.assertEqual(self.ns.lookup("AppSvc"), ("10.0.0.1", "5001"))

        # Rebind atualiza endereco
        self.assertEqual(self.ns.rebind("AppSvc", "10.0.0.2", "5002"), "OK")
        self.assertEqual(self.ns.lookup("AppSvc"), ("10.0.0.2", "5002"))

        # Unbind remove registro
        self.assertEqual(self.ns.unbind("AppSvc"), "OK")
        self.assertEqual(self.ns.lookup("AppSvc"), ("", ""))

        # Unbind ou Rebind em nome ausente retorna NOK
        self.assertEqual(self.ns.unbind("AppSvc"), "NOK")
        self.assertEqual(self.ns.rebind("AppSvc", "10.0.0.3", "5003"), "NOK")

    def test_empty_fields_rejected(self) -> None:
        self.assertEqual(self.ns.bind("", "127.0.0.1", "5000"), "NOK")
        self.assertEqual(self.ns.bind("Svc", "", "5000"), "NOK")
        self.assertEqual(self.ns.bind("Svc", "127.0.0.1", ""), "NOK")

    def test_concurrent_operations(self) -> None:
        def worker(idx: int) -> None:
            name = f"WorkerSvc-{idx}"
            self.assertEqual(self.ns.bind(name, "127.0.0.1", str(6000 + idx)), "OK")
            self.assertEqual(self.ns.lookup(name), ("127.0.0.1", str(6000 + idx)))
            self.assertEqual(self.ns.rebind(name, "127.0.0.1", str(7000 + idx)), "OK")
            self.assertEqual(self.ns.lookup(name), ("127.0.0.1", str(7000 + idx)))
            self.assertEqual(self.ns.unbind(name), "OK")

        with futures.ThreadPoolExecutor(max_workers=8) as pool:
            futs = [pool.submit(worker, i) for i in range(20)]
            for fut in futs:
                fut.result()


class TestMultiProcessEndToEnd(unittest.TestCase):
    """Testa 3 processos independentes (Naming + 2 Servicos) + Cliente."""

    def setUp(self) -> None:
        self.procs: list[subprocess.Popen] = []
        self.ns_port = _free_port()
        self.conv_port = _free_port()
        self.calc_port = _free_port()

        self.ns_proc = self._start_proc(
            "naming_server.py", "--bind", "127.0.0.1", "--port", str(self.ns_port)
        )
        _wait_for_port("127.0.0.1", self.ns_port)
        self.ns = client.NamingDirectoryClient("127.0.0.1", str(self.ns_port))

        self.conv_proc = self._start_proc(
            "unit_converter_server.py",
            "--bind",
            "127.0.0.1",
            "--port",
            str(self.conv_port),
            "--ns-host",
            "127.0.0.1",
            "--ns-port",
            str(self.ns_port),
        )
        self.calc_proc = self._start_proc(
            "calculator_server.py",
            "--bind",
            "127.0.0.1",
            "--port",
            str(self.calc_port),
            "--ns-host",
            "127.0.0.1",
            "--ns-port",
            str(self.ns_port),
        )

        _wait_for_lookup(self.ns, const.UNIT_CONVERTER_SERVICE_NAME, str(self.conv_port))
        _wait_for_lookup(self.ns, const.CALCULATOR_SERVICE_NAME, str(self.calc_port))

    def _start_proc(self, script: str, *args: str) -> subprocess.Popen:
        proc = subprocess.Popen(
            [sys.executable, str(BASE_DIR / script), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.procs.append(proc)
        return proc

    def _stop_proc(self, proc: subprocess.Popen) -> None:
        if proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        if proc.stdout is not None:
            proc.stdout.close()
        if proc.stderr is not None:
            proc.stderr.close()

    def tearDown(self) -> None:
        for proc in reversed(self.procs):
            self._stop_proc(proc)

    def test_remote_services_discovery_and_calls(self) -> None:
        # Conversor de unidades
        target, resp = client.call_convert(self.ns, 100.0, "C", "F")
        self.assertEqual(target, f"127.0.0.1:{self.conv_port}")
        self.assertAlmostEqual(resp.converted_value, 212.0, places=5)
        self.assertEqual(resp.category, "temperature")

        _, resp_km = client.call_convert(self.ns, 10.0, "km", "m")
        self.assertAlmostEqual(resp_km.converted_value, 10000.0, places=5)

        _, resp_data = client.call_convert(self.ns, 2.0, "GB", "MB")
        self.assertAlmostEqual(resp_data.converted_value, 2048.0, places=5)

        _, batch = client.call_convert_batch(
            self.ns, [(32.0, "F", "C"), (1.0, "h", "s")]
        )
        self.assertEqual(len(batch.results), 2)
        self.assertAlmostEqual(batch.results[0].converted_value, 0.0, places=5)
        self.assertAlmostEqual(batch.results[1].converted_value, 3600.0, places=5)

        # Erros de conversao
        with self.assertRaises(grpc.RpcError) as ctx:
            client.call_convert(self.ns, 10.0, "km", "kg")
        self.assertEqual(ctx.exception.code(), grpc.StatusCode.INVALID_ARGUMENT)

        with self.assertRaises(grpc.RpcError) as ctx:
            client.call_convert(self.ns, -500.0, "C", "K")
        self.assertEqual(ctx.exception.code(), grpc.StatusCode.INVALID_ARGUMENT)

        # Calculadora e estatistica
        calc_target, add_resp = client.call_calculate(self.ns, "add", 12, 30)
        self.assertEqual(calc_target, f"127.0.0.1:{self.calc_port}")
        self.assertAlmostEqual(add_resp.result, 42.0, places=5)

        _, sqrt_resp = client.call_calculate(self.ns, "sqrt", 81)
        self.assertAlmostEqual(sqrt_resp.result, 9.0, places=5)

        _, stats_resp = client.call_statistics(self.ns, [10.0, 20.0, 30.0, 40.0])
        self.assertEqual(stats_resp.count, 4)
        self.assertAlmostEqual(stats_resp.sum, 100.0, places=5)
        self.assertAlmostEqual(stats_resp.mean, 25.0, places=5)
        self.assertAlmostEqual(stats_resp.median, 25.0, places=5)
        self.assertAlmostEqual(stats_resp.min, 10.0, places=5)
        self.assertAlmostEqual(stats_resp.max, 40.0, places=5)

        with self.assertRaises(grpc.RpcError) as ctx:
            client.call_calculate(self.ns, "div", 10, 0)
        self.assertEqual(ctx.exception.code(), grpc.StatusCode.INVALID_ARGUMENT)

    def test_client_demo_cli(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(BASE_DIR / "client.py"),
                "--ns-host",
                "127.0.0.1",
                "--ns-port",
                str(self.ns_port),
                "--demo",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn("100 C = 212 F", result.stdout)
        self.assertIn("15 + 27 = 42", result.stdout)
        self.assertIn("Demonstracao concluida com sucesso!", result.stdout)

    def test_rebind_on_migration_and_unbind_on_shutdown(self) -> None:
        # Sobe nova instancia do conversor em outra porta -> dispara Rebind automaticamente
        new_port = _free_port()
        migrated_proc = self._start_proc(
            "unit_converter_server.py",
            "--bind",
            "127.0.0.1",
            "--port",
            str(new_port),
            "--ns-host",
            "127.0.0.1",
            "--ns-port",
            str(self.ns_port),
        )
        _wait_for_lookup(self.ns, const.UNIT_CONVERTER_SERVICE_NAME, str(new_port))

        target, resp = client.call_convert(self.ns, 0.0, "C", "F")
        self.assertEqual(target, f"127.0.0.1:{new_port}")
        self.assertAlmostEqual(resp.converted_value, 32.0, places=5)

        # Encerra o servidor migrado -> dispara Unbind automaticamente
        self._stop_proc(migrated_proc)
        self.assertEqual(self.ns.lookup(const.UNIT_CONVERTER_SERVICE_NAME), ("", ""))


if __name__ == "__main__":
    unittest.main(verbosity=2)

import socket
import ssl
import unittest
from unittest.mock import Mock
from scripts.ulusal_dns_tls_tani import inspect_host

def answer(ip):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))]

class DiagnosticTests(unittest.TestCase):
    def test_nxdomain_and_temporary_are_distinct(self):
        for code, label in ((socket.EAI_NONAME,"DNS_NAME_NOT_FOUND"),(socket.EAI_AGAIN,"DNS_TEMPORARY_FAILURE")):
            connect=Mock()
            resolver=Mock(side_effect=socket.gaierror(code,"fixture"))
            self.assertEqual(inspect_host("example.com",resolver,connect)["dns"],label)
            connect.assert_not_called()
    def test_private_answer_refused(self):
        c=Mock(); self.assertEqual(inspect_host("example.com",Mock(return_value=answer("127.0.0.1")),c)["dns"],"NONPUBLIC_OR_EMPTY_ANSWER")
        c.assert_not_called()
    def test_verified_tls_without_http(self):
        from unittest.mock import MagicMock
        connection=MagicMock(); context=MagicMock()
        result=inspect_host("example.com",Mock(return_value=answer("8.8.8.8")),connection,Mock(return_value=context))
        self.assertEqual(result["tls"],"CERTIFICATE_VALID")
        context.wrap_socket.assert_called_once_with(connection.return_value.__enter__.return_value,server_hostname="example.com")
        connection.return_value.__enter__.return_value.send.assert_not_called()
    def test_invalid_cert_and_connection(self):
        from unittest.mock import MagicMock
        connection=MagicMock(); context=MagicMock()
        e=ssl.SSLCertVerificationError(1,"mismatch")
        e.verify_code=62; e.verify_message="Hostname mismatch"
        context.wrap_socket.side_effect=e
        self.assertEqual(inspect_host("example.com",Mock(return_value=answer("8.8.8.8")),connection,Mock(return_value=context))["tls"],"CERTIFICATE_INVALID")
        self.assertEqual(inspect_host("example.com",Mock(return_value=answer("8.8.8.8")),Mock(side_effect=TimeoutError()))["tls"],"CONNECTION_UNAVAILABLE")

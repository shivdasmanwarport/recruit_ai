import base64
import logging
import os
import re
import smtplib
import socket
import ssl
import urllib.request
from email.message import EmailMessage
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class EmailNotConfigured(Exception):
    """SMTP settings are missing."""


class EmailDeliveryError(Exception):
    """The SMTP server rejected or failed to deliver the message."""


def _proxy_for(host: str) -> str | None:
    """Proxy URL from the environment, unless the host is excluded by no_proxy."""

    proxies = urllib.request.getproxies()
    proxy = proxies.get("https") or proxies.get("http") or proxies.get("all")

    if not proxy or urllib.request.proxy_bypass(host):
        return None

    return proxy


def _open_tunnel(proxy_url: str, host: str, port: int, timeout: float) -> socket.socket:
    """Open a TCP tunnel to host:port through an HTTP proxy using CONNECT."""

    proxy = urlparse(proxy_url if "://" in proxy_url else f"http://{proxy_url}")

    sock = socket.create_connection(
        (proxy.hostname, proxy.port or 8080),
        timeout,
    )

    request = f"CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n"

    if proxy.username:
        credentials = f"{unquote(proxy.username)}:{unquote(proxy.password or '')}"
        token = base64.b64encode(credentials.encode()).decode()
        request += f"Proxy-Authorization: Basic {token}\r\n"

    sock.sendall((request + "\r\n").encode())

    # Read byte by byte so the server's SMTP banner is not consumed with the headers.
    response = b""
    while not response.endswith(b"\r\n\r\n") and len(response) < 65536:
        byte = sock.recv(1)
        if not byte:
            break
        response += byte

    status = response.split(b"\r\n", 1)[0].decode(errors="replace")

    if not re.match(r"HTTP/\d(\.\d)? 2\d\d", status):
        sock.close()
        raise OSError(f"Proxy refused the connection to {host}:{port} ({status or 'no response'})")

    return sock


class _ProxiedSMTP(smtplib.SMTP):
    def __init__(self, *args, proxy: str, **kwargs):
        self._proxy = proxy
        super().__init__(*args, **kwargs)

    def _get_socket(self, host, port, timeout):
        return _open_tunnel(self._proxy, host, port, timeout)


class _ProxiedSMTP_SSL(smtplib.SMTP_SSL):
    def __init__(self, *args, proxy: str, **kwargs):
        self._proxy = proxy
        super().__init__(*args, **kwargs)

    def _get_socket(self, host, port, timeout):
        sock = _open_tunnel(self._proxy, host, port, timeout)
        return self.context.wrap_socket(sock, server_hostname=host)


def is_configured() -> bool:
    return bool(os.getenv("SMTP_HOST") and _sender())


def _sender() -> str | None:
    return os.getenv("SMTP_FROM") or os.getenv("SMTP_USERNAME")


def deliver_email(recipient: str, subject: str, body: str) -> None:
    host = os.getenv("SMTP_HOST")
    sender = _sender()

    if not host or not sender:
        raise EmailNotConfigured(
            "Email is not configured. Set SMTP_HOST, SMTP_PORT, "
            "SMTP_USERNAME, SMTP_PASSWORD and SMTP_FROM in .env."
        )

    port = int(os.getenv("SMTP_PORT", "587"))
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD", "")

    # EmailMessage rejects CR/LF in headers, which blocks header injection.
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)

    context = ssl.create_default_context()
    proxy = _proxy_for(host)

    try:
        if port == 465:
            if proxy:
                smtp = _ProxiedSMTP_SSL(host, port, timeout=20, context=context, proxy=proxy)
            else:
                smtp = smtplib.SMTP_SSL(host, port, timeout=20, context=context)
        elif proxy:
            smtp = _ProxiedSMTP(host, port, timeout=20, proxy=proxy)
        else:
            smtp = smtplib.SMTP(host, port, timeout=20)

        with smtp:
            if port != 465 and os.getenv("SMTP_STARTTLS", "true").lower() != "false":
                smtp.starttls(context=context)

            if username:
                smtp.login(username, password)

            smtp.send_message(message)

    except (smtplib.SMTPException, OSError) as e:
        logger.error("Email delivery to %s failed: %s", recipient, e)
        raise EmailDeliveryError(f"Could not send the email: {e}") from e

    logger.info("Email sent to=%s subject=%r", recipient, subject)

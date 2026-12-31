"""The emails to guests and to the front desk: one look, as HTML and as plain text, and the sending."""

import os
import smtplib
import ssl
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import parseaddr
from html import escape

import structlog

log = structlog.get_logger()


def letter(hotel, title: str, hello: str, words: list[str], rows=(), after=(), buttons=()) -> tuple[str, str]:
    """(plain text, HTML). hotel = Contact with its name (api/website.py); an empty setting leaves its line out.
    Everything typed by a person is escaped here, so it can never become HTML."""
    rows = [(k, str(v)) for k, v in rows if v not in (None, "")]
    foot = [hotel.name, *(f"{k}: {v}" for k, v in (("Address", hotel.address), ("Phone", hotel.phone), ("Email", hotel.email)) if v)]
    plain = "\n\n".join([hello, title + ".", *words, *(["\n".join(f"{k}: {v}" for k, v in rows)] if rows else []), *after,
                         *(f"{label}:\n{url}" for label, url in buttons), "\n".join(foot)]) + "\n"  # fmt: skip

    def p(s: str) -> str:
        return f'<p style="margin:0 0 16px;white-space:pre-line">{escape(s)}</p>'

    cells = "".join(f'<tr><td style="padding:8px 12px 8px 0;border-bottom:1px solid #eadfcd;color:#6b5a45;vertical-align:top;width:40%">{escape(k)}</td>'
                    f'<td style="padding:8px 0;border-bottom:1px solid #eadfcd;font-weight:bold;white-space:pre-line;word-break:break-word">{escape(v)}</td></tr>'
                    for k, v in rows)  # fmt: skip
    links = "".join(f'<p style="margin:0 0 16px"><a href="{escape(url)}" style="display:inline-block;padding:14px 24px;border-radius:6px;'
                    f'background:#7a4f12;color:#ffffff;font-weight:bold;text-decoration:none">{escape(label)}</a></p>' for label, url in buttons)  # fmt: skip
    html = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{escape(title)}</title></head><body style="margin:0;background:#f6f0e6">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:16px 8px">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#ffffff;'
        'font:16px/1.5 Arial,Helvetica,sans-serif;color:#2b2118;text-align:left">'
        f'<tr><td style="padding:20px 24px;background:#2b2118;color:#ffffff;font:bold 22px Georgia,serif">{escape(hotel.name)}</td></tr>'
        f'<tr><td style="padding:24px"><h1 style="margin:0 0 16px;font:bold 22px/1.3 Georgia,serif">{escape(title)}</h1>{p(hello)}{"".join(map(p, words))}'
        + (f'<table width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 20px;font-size:16px">{cells}</table>' if rows else "")
        + f'{"".join(map(p, after))}{links}</td></tr>'
        f'<tr><td style="padding:16px 24px;background:#f1e8da;font-size:14px;white-space:pre-line">{escape(chr(10).join(foot))}</td></tr>'
        "</table></td></tr></table></body></html>"
    )
    return plain, html


def deliver(to: str, subject: str, body: tuple[str, str], hotel: str, ref: str, reply_to: str | None = None) -> bool:
    """Sends one email. False = it did not go out; only the kind of error is logged, its text may hold the address."""
    try:
        msg = EmailMessage()
        sender = parseaddr(os.environ.get("HK_SMTP_FROM", ""))[1] or "hotel@example.test"
        msg["Subject"], msg["From"], msg["To"] = subject, Address(hotel, addr_spec=sender), to
        if reply_to:
            msg["Reply-To"] = reply_to
        msg.set_content(body[0])
        msg.add_alternative(body[1], subtype="html")
        host, port, user = os.environ["HK_SMTP_HOST"], int(os.environ.get("HK_SMTP_PORT") or 587), os.environ.get("HK_SMTP_USER")
        tls = ssl.create_default_context()
        with smtplib.SMTP_SSL(host, port, timeout=10, context=tls) if port == 465 else smtplib.SMTP(host, port, timeout=10) as s:
            if user:
                if port != 465:
                    s.starttls(context=tls)  # never send the password in the open
                s.login(user, os.environ.get("HK_SMTP_PASSWORD", ""))
            s.send_message(msg, to_addrs=[to])
        return True
    except Exception as e:  # any mail trouble: the booking or message stays
        log.warning("website_mail_failed", website_request=ref, error=type(e).__name__)
        return False

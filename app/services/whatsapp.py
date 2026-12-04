"""Fonnte integration for sending paid-order receipts."""

from datetime import datetime, timedelta, timezone
import json
import logging
import re
import textwrap
import unicodedata
import uuid
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import current_app
from sqlalchemy import or_, update

from app.extensions import db
from app.models.order import Order


logger = logging.getLogger(__name__)


class WhatsAppDeliveryError(Exception):
    """Raised when a configured WhatsApp provider cannot accept a receipt."""


def send_whatsapp_receipt(order: Order) -> None:
    """Send a PDF order receipt to the buyer using the configured Fonnte account."""
    token = current_app.config.get('FONNTE_TOKEN')
    if not token:
        raise WhatsAppDeliveryError('FONNTE_TOKEN is not configured.')

    target = _normalize_phone(order.phone)
    message = '\n'.join([
        f'Struk pembayaran pesanan #{order.id}',
        'Detail pesanan terlampir dalam file PDF.',
    ])
    filename = f'struk-pesanan-{order.id}.pdf'
    boundary = f'----school-store-{uuid.uuid4().hex}'
    payload = bytearray()
    for field_name, value in (('target', target), ('message', message)):
        payload.extend(
            f'--{boundary}\r\n'
            f'Content-Disposition: form-data; name="{field_name}"\r\n\r\n'
            f'{value}\r\n'.encode('utf-8')
        )
    payload.extend(
        f'--{boundary}\r\n'
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        'Content-Type: application/pdf\r\n\r\n'.encode('ascii')
    )
    payload.extend(_build_receipt_pdf(order))
    payload.extend(f'\r\n--{boundary}--\r\n'.encode('ascii'))

    request = Request(
        current_app.config['FONNTE_API_URL'],
        data=bytes(payload),
        headers={
            'Authorization': token,
            'Content-Type': f'multipart/form-data; boundary={boundary}',
            'Accept': 'application/json',
        },
        method='POST',
    )

    try:
        with urlopen(request, timeout=10) as response:
            result = response.read().decode('utf-8')
    except HTTPError as exc:
        logger.warning('Fonnte send request returned HTTP %s.', exc.code)
        raise WhatsAppDeliveryError('Fonnte rejected the receipt message.') from exc
    except (URLError, TimeoutError, OSError) as exc:
        logger.warning('Fonnte send request could not be completed: %s', exc)
        raise WhatsAppDeliveryError('Fonnte is temporarily unavailable.') from exc

    try:
        response_data = json.loads(result)
    except json.JSONDecodeError as exc:
        raise WhatsAppDeliveryError('Fonnte returned an invalid response.') from exc
    if not isinstance(response_data, dict) or response_data.get('status') is not True:
        logger.warning('Fonnte returned an unsuccessful receipt response.')
        raise WhatsAppDeliveryError('Fonnte did not accept the receipt message.')


def _build_receipt_pdf(order: Order) -> bytes:
    """Build a compact, dependency-free PDF receipt for a paid order."""
    item_lines = [
        f'{item.product.name if item.product else "Produk"} x {item.quantity}: '
        f'Rp {int(item.subtotal):,}'.replace(',', '.')
        for item in order.items
    ]
    lines = [
        'SIJA Store - Struk Pembayaran',
        f'Pesanan: #{order.id}',
        f'Tanggal: {order.created_at.strftime("%d-%m-%Y %H:%M")}',
        f'Nama: {order.full_name or "-"}',
        f'Nomor HP: {order.phone or "-"}',
        '',
        'Rincian:',
        *item_lines,
        f'Total bayar: Rp {int(order.total_amount):,}'.replace(',', '.'),
        'Status: LUNAS',
    ]
    wrapped_lines = [
        line
        for value in lines
        for line in _wrap_pdf_text(value)
    ]
    page_lines = [
        wrapped_lines[index:index + 52]
        for index in range(0, len(wrapped_lines), 52)
    ] or [[]]

    objects = {
        1: b'<< /Type /Catalog /Pages 2 0 R >>',
        3: b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>',
    }
    page_ids = []
    for page_number, current_lines in enumerate(page_lines):
        content_id = 4 + page_number * 2
        page_id = content_id + 1
        page_ids.append(page_id)
        commands = ['BT', '/F1 10 Tf', '50 790 Td', '14 TL']
        for index, line in enumerate(current_lines):
            if index:
                commands.append('T*')
            commands.append(f'({_escape_pdf_text(line)}) Tj')
        commands.append('ET')
        stream = '\n'.join(commands).encode('ascii')
        objects[content_id] = (
            f'<< /Length {len(stream)} >>\nstream\n'.encode('ascii')
            + stream
            + b'\nendstream'
        )
        objects[page_id] = (
            f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] '
            f'/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>'
        ).encode('ascii')

    kids = ' '.join(f'{page_id} 0 R' for page_id in page_ids)
    objects[2] = f'<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>'.encode('ascii')

    pdf = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
    offsets = [0] * (max(objects) + 1)
    for object_id in range(1, len(offsets)):
        offsets[object_id] = len(pdf)
        pdf.extend(f'{object_id} 0 obj\n'.encode('ascii'))
        pdf.extend(objects[object_id])
        pdf.extend(b'\nendobj\n')

    xref_offset = len(pdf)
    pdf.extend(f'xref\n0 {len(offsets)}\n'.encode('ascii'))
    pdf.extend(b'0000000000 65535 f \n')
    for offset in offsets[1:]:
        pdf.extend(f'{offset:010d} 00000 n \n'.encode('ascii'))
    pdf.extend(
        f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n'
        f'startxref\n{xref_offset}\n%%EOF\n'.encode('ascii')
    )
    return bytes(pdf)


def _wrap_pdf_text(value: str) -> list[str]:
    normalized = unicodedata.normalize('NFKD', str(value))
    ascii_text = normalized.encode('ascii', 'replace').decode('ascii')
    return textwrap.wrap(
        ' '.join(ascii_text.split()),
        width=82,
        break_long_words=True,
        break_on_hyphens=False,
    ) or ['']


def _escape_pdf_text(value: str) -> str:
    return value.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def deliver_whatsapp_receipt(order_id: int) -> bool:
    """Claim, send, and record a receipt once; failed attempts remain retryable."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    claim = db.session.execute(
        update(Order)
        .where(
            Order.id == order_id,
            Order.payment_status == Order.PAYMENT_PAID,
            Order.whatsapp_receipt_sent_at.is_(None),
            or_(
                Order.whatsapp_receipt_claimed_at.is_(None),
                Order.whatsapp_receipt_claimed_at < now - timedelta(minutes=5),
            ),
        )
        .values(whatsapp_receipt_claimed_at=now)
        .execution_options(synchronize_session=False)
    )
    db.session.commit()
    if claim.rowcount != 1:
        return False

    order = db.session.get(Order, order_id, populate_existing=True)
    try:
        send_whatsapp_receipt(order)
    except WhatsAppDeliveryError:
        db.session.execute(
            update(Order)
            .where(
                Order.id == order_id,
                Order.whatsapp_receipt_claimed_at == now,
                Order.whatsapp_receipt_sent_at.is_(None),
            )
            .values(whatsapp_receipt_claimed_at=None)
        )
        db.session.commit()
        raise

    db.session.execute(
        update(Order)
        .where(
            Order.id == order_id,
            Order.whatsapp_receipt_claimed_at == now,
            Order.whatsapp_receipt_sent_at.is_(None),
        )
        .values(
            whatsapp_receipt_sent_at=datetime.now(timezone.utc).replace(tzinfo=None),
            whatsapp_receipt_claimed_at=None,
        )
    )
    db.session.commit()
    return True


def _normalize_phone(phone: str | None) -> str:
    digits = re.sub(r'\D', '', phone or '')
    if digits.startswith('00'):
        digits = digits[2:]
    elif digits.startswith('0'):
        digits = f'62{digits[1:]}'
    elif digits.startswith('8'):
        digits = f'62{digits}'
    if not 8 <= len(digits) <= 15:
        raise WhatsAppDeliveryError('Buyer phone number is invalid for WhatsApp delivery.')
    return digits

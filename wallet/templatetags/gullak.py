"""Template helpers shared by every app: rupee formatting, direction signs."""
from decimal import Decimal, InvalidOperation

from django import template
from django.utils.safestring import mark_safe

register = template.Library()

INCOMING = {'income', 'borrow'}
OUTGOING = {'expense', 'lend'}


def _indian_grouping(whole: str) -> str:
    """1234567 -> 12,34,567 — the grouping people here actually read."""
    if len(whole) <= 3:
        return whole
    head, tail = whole[:-3], whole[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ','.join(parts + [tail])


@register.filter
def rupees(value, show_symbol=True):
    """₹1,23,456.78. Falls back to a plain dash when there is no number."""
    if value is None or value == '':
        return '—'
    try:
        amount = Decimal(str(value)).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        return str(value)
    sign = '-' if amount < 0 else ''
    whole, _, fraction = str(abs(amount)).partition('.')
    formatted = f'{_indian_grouping(whole)}.{fraction or "00"}'
    return f'{sign}₹{formatted}' if show_symbol else f'{sign}{formatted}'


@register.filter
def rupees_plain(value):
    return rupees(value, show_symbol=False)


@register.filter
def direction_sign(txn_type):
    if txn_type in INCOMING:
        return '+'
    if txn_type in OUTGOING:
        return '−'
    return ''


@register.filter
def direction_class(txn_type):
    if txn_type in INCOMING:
        return 'text-mint'
    if txn_type in OUTGOING:
        return 'text-chili'
    return 'text-paper'


@register.filter
def percent_of(part, whole):
    """Bar widths, clamped so a value over target never overflows its track."""
    try:
        part = Decimal(str(part))
        whole = Decimal(str(whole))
    except (InvalidOperation, ValueError):
        return 0
    if whole <= 0:
        return 0
    return min(100, round(float(part / whole) * 100, 1))


@register.filter
def initials(user):
    name = (user.get_full_name() or user.username or '').strip()
    parts = [p for p in name.split() if p]
    if not parts:
        return '?'
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


@register.filter
def display_name(user):
    return user.get_full_name() or user.username


@register.simple_tag
def field_errors(field):
    if not field.errors:
        return ''
    return mark_safe(
        '<p class="mt-1.5 text-sm text-chili">' + ' '.join(str(e) for e in field.errors) + '</p>'
    )

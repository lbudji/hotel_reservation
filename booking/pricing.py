from decimal import Decimal


MONEY_QUANT = Decimal('0.01')
TAX_RATE = Decimal('0.10')
SERVICE_FEE_RATE = Decimal('0.12')


def quantize_money(amount):
    return amount.quantize(MONEY_QUANT)


def calculate_booking_totals(room_type, nights, requested_rooms):
    subtotal = quantize_money(room_type.price_per_night * nights * requested_rooms)
    tax_amount = quantize_money(subtotal * TAX_RATE)
    grand_total = quantize_money(subtotal + tax_amount)
    return subtotal, tax_amount, grand_total


def calculate_checkout_totals(room, nights):
    subtotal = quantize_money(room.price * nights)
    service_fee = quantize_money(subtotal * SERVICE_FEE_RATE)
    total = quantize_money(subtotal + service_fee)
    return subtotal, service_fee, total

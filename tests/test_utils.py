import time
from utils import pad, unpad, encrypt_message, decrypt_message_with_key, AES_KEY, generate_ticket, is_ticket_expired


def test_pad_unpad():
    original = b"hello"
    padded = pad(original)
    assert len(padded) % 16 == 0
    assert unpad(padded) == original


def test_encrypt_decrypt_roundtrip():
    message = "This is a test message."
    encrypted = encrypt_message(message)
    decrypted = decrypt_message_with_key(encrypted, AES_KEY)
    assert decrypted == message


def test_ticket_and_ttl():
    t = generate_ticket()
    assert 'ticket' in t and 'issued_at' in t
    assert not is_ticket_expired(t['issued_at'], ttl_seconds=10)
    assert is_ticket_expired(t['issued_at'] - 3600, ttl_seconds=10)

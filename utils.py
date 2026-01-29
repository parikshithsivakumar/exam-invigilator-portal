# utils.py
# This file should be placed in the same directory as app.py

from Crypto.Cipher import AES
import base64
import os
import uuid
import time
import random # Not used in current functions but kept from original

# AES Key (must be 16, 24, or 32 bytes for AES-128, AES-192, or AES-256)
# IMPORTANT: Keep this key secure. For production, set AES_KEY_HEX as an environment variable (hex-encoded key) or use a secrets manager.
aes_key_hex = os.environ.get('AES_KEY_HEX')
if aes_key_hex:
    AES_KEY = bytes.fromhex(aes_key_hex)
else:
    # Fallback to a default for development only. DO NOT use this in production.
    AES_KEY = b'SixteenByteKey!!SixteenByteKey!!'
    print("WARNING: AES_KEY_HEX not set; using insecure default AES_KEY. Set AES_KEY_HEX env var (hex-encoded) for production.")

if len(AES_KEY) not in [16, 24, 32]:
    raise ValueError("AES_KEY must be 16, 24, or 32 bytes long.")

# --- Shamir Secret Sharing (Simplified Placeholder) ---
# This is a simplified placeholder. For real security, use a robust Shamir's Secret Sharing library.
def split_key(key: bytes, num_shares: int = 3, threshold: int = 2):
    """
    Simplified key splitting. This is NOT cryptographically secure Shamir's Secret Sharing.
    It splits the key into parts and requires 'threshold' parts to reconstruct.
    This version just splits into N parts and any two can be XORed with the third part (original key)
    to get the other. This is a conceptual placeholder.
    """
    if threshold > num_shares:
        raise ValueError("Threshold cannot be greater than the number of shares.")

    # For this placeholder, we'll create `num_shares` parts.
    # The "combine" function will be specific to how these are split.
    # This is a very basic split, not true SSS.
    shares = []
    if num_shares == 3 and threshold == 2: # Specific to the original example's logic
        part1 = os.urandom(len(key))
        part2 = os.urandom(len(key))
        # part3 = key XOR part1 XOR part2
        part3 = bytes(k ^ p1 ^ p2 for k, p1, p2 in zip(key, part1, part2))
        shares = [part1.hex(), part2.hex(), part3.hex()]
    else: # Generic (but still insecure) split if parameters differ
        for _ in range(num_shares -1):
            shares.append(os.urandom(len(key)).hex())
        # Calculate the last share to be dependent on others and the key
        # This is still not SSS.
        # For simplicity, if not 3/2, just return random bytes as placeholders
        # and the combine function will just use the AES_KEY directly.
        if not shares: # if num_shares is 1
             shares.append(key.hex())
        else: # if num_shares > 1 and not the 3/2 case
            # Create a dummy last share
            last_share_material = key
            for share_hex in shares:
                last_share_material = bytes(a^b for a,b in zip(last_share_material, bytes.fromhex(share_hex)))
            shares.append(last_share_material.hex())


    return shares

SHARES = split_key(AES_KEY, num_shares=3, threshold=2)

def combine_shares(share1_hex: str, share2_hex: str):
    """
    Combines two shares to recover the AES key.
    This function is specific to the simplified 3-share split where Key = S1^S2^S3.
    Given S1 and S2, we need S3. Since S3 is (Key^S1^S2),
    and we don't have direct access to other shares here besides the two inputs,
    this function, as in the original, will directly return AES_KEY.
    This implies the shares are more for a conceptual demonstration of requiring multiple factors
    rather than a true cryptographic reconstruction from partial data without the original key.

    If a true SSS was implemented, this function would take `threshold` number of shares
    and reconstruct the key without needing `AES_KEY` to be available here.
    """
    s1 = bytes.fromhex(share1_hex)
    s2 = bytes.fromhex(share2_hex)

    # Placeholder logic: In a real SSS, you'd combine shares mathematically.
    # Here, we simulate that if two valid-looking hex strings are provided,
    # we assume they are "correct" and return the master key.
    # This is a significant security simplification.
    if len(s1) != len(AES_KEY) or len(s2) != len(AES_KEY):
        # Basic validation for hex string length, assuming they should match key length
        # This isn't a proper check of share validity.
        raise ValueError("Provided shares are not of the expected length or format.")

    # In the original Gradio app's utils.py, combine_shares directly returned AES_KEY.
    # We maintain that behavior here for consistency with the provided code's apparent intent.
    # A real system would derive the key *from* the shares.
    return AES_KEY


# --- Encryption/Decryption Logic ---
def pad(data: bytes, block_size: int = AES.block_size) -> bytes:
    """Pads data to be a multiple of block_size."""
    padding_len = block_size - len(data) % block_size
    padding = bytes([padding_len]) * padding_len # PKCS#7 padding
    return data + padding

def unpad(data: bytes) -> bytes:
    """Removes PKCS#7 padding."""
    padding_len = data[-1]
    if padding_len > len(data) or padding_len == 0:
        raise ValueError("Invalid padding.")
    for byte in data[-padding_len:]:
        if byte != padding_len:
            raise ValueError("Invalid padding byte.")
    return data[:-padding_len]

def encrypt_message(message: str) -> str:
    """Encrypts a message using AES CBC mode."""
    key = AES_KEY # Use the global AES_KEY
    message_bytes = message.encode('utf-8')
    padded_message = pad(message_bytes)
    
    iv = os.urandom(AES.block_size) # Generate a random IV for each encryption
    cipher = AES.new(key, AES.MODE_CBC, iv)
    
    encrypted_bytes = cipher.encrypt(padded_message)
    # Prepend IV to the ciphertext for use during decryption
    return base64.urlsafe_b64encode(iv + encrypted_bytes).decode('utf-8')

def decrypt_message_with_key(encrypted_b64: str, key: bytes) -> str:
    """Decrypts a message using AES CBC mode with a provided key."""
    try:
        encrypted_data_with_iv = base64.urlsafe_b64decode(encrypted_b64)
    except base64.binascii.Error as e:
        raise ValueError(f"Base64 decoding failed: {e}")

    if len(encrypted_data_with_iv) < AES.block_size:
        raise ValueError("Encrypted data is too short to contain IV.")

    iv = encrypted_data_with_iv[:AES.block_size]
    encrypted_bytes = encrypted_data_with_iv[AES.block_size:]
    
    cipher = AES.new(key, AES.MODE_CBC, iv)
    
    try:
        decrypted_padded_bytes = cipher.decrypt(encrypted_bytes)
        decrypted_bytes = unpad(decrypted_padded_bytes)
    except ValueError as e: # Catches padding errors
        raise ValueError(f"Decryption failed, likely incorrect key or corrupted data: {e}")
    
    return decrypted_bytes.decode('utf-8')

# --- Ticket Logic ---
def generate_ticket():
    """Generates a unique ticket with a timestamp."""
    return {
        "ticket": str(uuid.uuid4()),
        "issued_at": int(time.time())
    }

def is_ticket_expired(ticket_timestamp: int, ttl_seconds: int = 60) -> bool: # 5 minutes default TTL
    """Checks if a ticket is expired."""
    return (int(time.time()) - ticket_timestamp) > ttl_seconds

# --- Share File Generation (Optional, for invigilator reference) ---
def save_invigilator_shares_to_file(filename="invigilator_shares.txt"):
    """Saves the generated AES key shares to a text file for invigilators."""
    try:
        with open(filename, "w") as f:
            f.write("🔐 Invigilator AES Key Shares (for system recovery or manual verification reference)\n")
            f.write("   WARNING: Keep these shares secure and separate. This file is for reference.\n")
            f.write(f"   AES Key Length: {len(AES_KEY)*8}-bit\n")
            f.write(f"   Shares generated: {len(SHARES)}, Threshold conceptually: 2 (for this simplified version)\n\n")
            for i, share_hex in enumerate(SHARES, 1):
                f.write(f"Share {i}: {share_hex}\n")
        print(f"Invigilator shares saved to {filename}")
    except IOError as e:
        print(f"Error saving shares to file: {e}")

# Only save shares when run directly. Avoid side-effects on import.
if __name__ == "__main__":
    save_invigilator_shares_to_file()


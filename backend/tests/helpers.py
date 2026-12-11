import cv2
import numpy as np


def qr_png(text):
    """Make a QR code PNG (bytes) containing text, for tests."""
    enc = cv2.QRCodeEncoder.create()
    img = enc.encode(text)
    img = cv2.resize(img, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)
    img = cv2.copyMakeBorder(img, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
    return cv2.imencode(".png", img)[1].tobytes()


def blank_png():
    return cv2.imencode(".png", np.full((200, 200, 3), 255, np.uint8))[1].tobytes()

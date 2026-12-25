"""How watched-2027.png was made: Ian's own watched-2017.png already has a 7 in the ticket's lettering, so it is copied
into the 6's place on watched-2026.png.  Run from the repo root: python3 spinegen/ticket_seven.py"""
import cv2, numpy as np
from PIL import Image
a = np.array(Image.open('watched-2026.png').convert('RGBA')).astype(np.float32)
b = np.array(Image.open('watched-2017.png').convert('RGBA')).astype(np.float32)
B, Y = np.array([35, 59, 172.]), np.array([241, 194, 5.])


def glyph(im, x, y):
    """soft mask of the yellow piece at (x, y)"""
    t = np.clip(((im[..., :3] - B) @ (Y - B)) / ((Y - B) @ (Y - B)), 0, 1)
    n, lab = cv2.connectedComponents((t > .35).astype(np.uint8))
    return t * cv2.dilate((lab == lab[y, x]).astype(np.uint8), np.ones((5, 5), np.uint8))


six, seven = glyph(a, 712, 300), glyph(b, 740, 250)
seven = cv2.warpAffine(seven, np.float32([[1, 0, 11], [0, 1, -.4]]), (a.shape[1], a.shape[0]), flags=cv2.INTER_CUBIC)
wipe = cv2.GaussianBlur(cv2.dilate((six > .05).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32), (0, 0), .7)[..., None]
blue = np.median(a[290:330, 420:480, :3].reshape(-1, 3), 0); yel = np.median(a[500:520, 300:600, :3].reshape(-1, 3), 0)
rgb = a[..., :3] * (1 - wipe) + blue * wipe
s = np.clip((seven - .5) * 2.4 + .5, 0, 1)[..., None]; a[..., :3] = rgb * (1 - s) + yel * s
Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA').save('watched-2027.png')

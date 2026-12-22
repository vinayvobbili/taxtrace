"""Where things sit in a vertical Short (1080 x 1920), and the recording's size that follows from it.

A Short shows the real page in a browser-like card under a headline: the wordmark top left, Tuck in the top right
corner and the pills under the card. There are no burned-in captions (a .vtt, chosen by the viewer). The page is
recorded `PAGE_PX` pixels wide and tall with the page zoomed by `ZOOM`, so its text is drawn at the
size it ends in (never a small recording scaled up).

On a phone, YouTube's own buttons cover the right edge and its title and channel cover the bottom, so everything
that must be read sits inside `SAFE` (left, top, right, bottom).
"""

from __future__ import annotations

W, H = 1080, 1920
FPS = 30

SAFE = (40, 90, 960, 1600)  # left, top, right, bottom: clear of the player's buttons, title and channel

ZOOM = 1.45  # the page lays out at PAGE_PX[0] / ZOOM CSS pixels: about 695, a narrow window
PAGE_PX = (1008, 880)  # the page as the card shows it, in frame pixels
CARD_X, CARD_Y = (W - PAGE_PX[0]) // 2, 352  # the card's left and top edge (its bar on top, the page under it)
THUMB_PAGE_MAX_H = 800  # the tallest page crop a thumbnail's browser window holds (the bottom fifth stays free)
BAR = 64  # the card's address bar
RADIUS = 30  # the card's corners
CARD = (PAGE_PX[0], BAR + PAGE_PX[1])
PAGE_AT = (CARD_X, CARD_Y + BAR)  # where the page's top left lands in the frame
ROW_Y = CARD_Y + CARD[1] + 22  # the pills under the card
TUCK = (W - 236, 70, 200)  # Tuck's corner: left, top, width

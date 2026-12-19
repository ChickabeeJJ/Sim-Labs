# Your pictures for "balls make a picture" (pixel_reveal)

Put any `.png`, `.jpg` or `.webp` here and the 2D ball-picture video uses it: ~2,500 balls pour
into the jar and come to rest as your picture.

- As soon as one picture is here, the robot uses only your pictures (picked at random each
  time it runs this template). To mix yours with the built-in drawings, set
  `"pixel_reveal_pictures": "mix"` in `config.json`.
- The jar is about square, so square pictures work best. Taller or wider ones are fitted whole
  (not cropped) and the edge colour fills the rest. Bold shapes and strong colours read best:
  each ball is one "pixel", so the picture ends up about 50 x 50 balls.
- The word shown at the end is the file name in capitals (`red_panda.png` -> RED PANDA).
  For a different word or an emoji for the title, add `pictures.json`:
  `{"red_panda.png": {"label": "RED PANDA", "emoji": "🐼"}}`
- To see one before it posts, push branch `samples-request` with
  `samples.json` = `[{"kind": "2d", "template": "pixel_reveal", "seed": 1, "params": {"pic": "red_panda.png"}}]`.
- Use pictures you made, or ones that are free for anyone to reuse (public domain or CC0), and
  record each one's source and licence in `pictures.json` (`"source"`, `"license"`). The
  videos are public. `FREE_IMAGES.md` lists famous public-domain pictures that work well.

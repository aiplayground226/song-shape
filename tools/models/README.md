# Optional model download (M1)

Weights are **not** in this repository. After you accept the model license, the
installer fetches them from the original host and SHA-256 checks them.

Default model: **Kim Vocal 2** (Mel-Band RoFormer) by Kimberley Jensen, MIT,
pinned to Hugging Face commit `ac9b0614ab3cd7f77219e18ba494dfd93956c348`.
SHA-256 `87201f4d31afb5bc79993230fc49446918425574db48c01c405e44f365c7559e`
(913,106,900 bytes). See `catalog.json`.

```
python3 tools/models/download_models.py --list
python3 tools/models/download_models.py --dest /path/to/SongShape_Tools/models --confirm
python3 tools/models/download_models.py --dest /path/to/SongShape_Tools/models --check
```

`--confirm` is required (or type `YES` at the prompt). A hash mismatch discards
the file and fails. The CPU app works without this download. viperx BS-RoFormer
ep_317 is not fetched or offered.

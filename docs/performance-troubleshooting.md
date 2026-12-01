# Scroll and top-button performance investigation

## Goal

Investigate intermittent pauses while scrolling the recipe list and delayed response from the “back to top” button. Measurements are exploratory local captures, not a controlled benchmark: browser version, device load, and exact scroll duration were not recorded.

## Findings so far

| Capture | Change / condition | Scroll long tasks | Worst frame gap | Image p95 | Top-button response |
| --- | --- | ---: | ---: | ---: | ---: |
| 2026-11-29 10:08 UTC | Before instant-scroll change | 3 tasks, 4,521 ms total; worst 1,603 ms. Not correlated to scrolling in this capture. | 1,600 ms | 103 ms | 2,194 ms |
| 2026-11-29 10:10 UTC | Instant top-button scroll; original image blur | 2 during scroll, 3,231 ms total; worst 1,627 ms | 1,617 ms | 98 ms | 12 ms |
| 2026-11-29 10:11 UTC | A/B experiment: backdrop blur disabled | 2 during scroll, 3,264 ms total; worst 1,676 ms | 1,667 ms | 99 ms | 14 ms |
| 2026-11-29 10:13 UTC | Backdrop blur restored | 1 during scroll, 1,606 ms | 1,600 ms | 98 ms | 11 ms |
| 2026-11-29 10:24 UTC | Duplicate backdrop image hidden | 2 during scroll, 3,106 ms total; worst 1,591 ms | 1,600 ms | 134 ms | 15 ms |
| 2026-11-29 13:51 UTC | Main dish images hidden; photo frame/layout retained | 0 during scroll | 17 ms | 142 ms | Not measured |
| 2026-11-29 13:54 UTC | Main images visible with async decoding; backdrop hidden | 0 during scroll | 18 ms | 94 ms | 16 ms |
| 2026-11-29 14:13 UTC | Per-recipe image timing, async decoding | 0 long tasks; 3 frame gaps over 50 ms | 116 ms | 111 ms | Not measured |
| 2026-11-29 14:20 UTC | Two oversized recipes use local WebP thumbnails | 0 long tasks | 17 ms | 97 ms | 14 ms |

Image failures were zero in all captures. The reported transfer size was zero, which is inconclusive for these image URLs and is not treated as evidence that no bytes were transferred.

## Changes and conclusions

1. The top button originally used smooth scrolling. Switching it to an immediate scroll reduced its measured response from 2,194 ms to 11–14 ms. This was a single local observation; repeat measurements are needed before presenting it as a stable benchmark.
2. Disabling the backdrop blur and hiding the duplicate backdrop image did not improve scroll metrics. Hiding the main dish image while retaining the photo frame reduced the worst frame gap from about 1,600 ms to 17 ms, with no long tasks in that capture. A follow-up capture with main images visible and async decoding also showed no jank (18 ms worst frame), but cache state and repeatability were not controlled. Image painting/decode remains the leading hypothesis, not a confirmed root cause.
3. Image load p95 ranged from 94–142 ms with no observed failures. The smooth captures despite p95 values in this range suggest network delay alone is unlikely to explain the pause. The transfer-size field is inconclusive.
4. The repeated pauses correlate strongly with the two unusually large recipe images. The Long Animation Frames observer did not return frame details, so source attribution came from the per-image measurements and the hide-image A/B capture.

The per-recipe capture identified two unusually large sources:

| Recipe | Original dimensions | Request duration | Decode promise duration |
| --- | ---: | ---: | ---: |
| Soft tofu caprese (ID 3238) | 4,372 × 5,753 px | 151 ms | 1,673 ms |
| Tomato bibim noodles (ID 3227) | 4,341 × 5,711 px | 89 ms | 2,097 ms |

Both are about 25 megapixels. Their measured decode promise times are much longer than their request durations, supporting oversized image decoding as the likely source of the menu-specific pauses. These are browser observations, not a pure decoder benchmark; asynchronous decoding was enabled during the capture.

Optimized local WebP variants were created at 912 × 1,200 px: ID 3238 is 125,102 bytes and ID 3227 is 137,818 bytes. The Streamlit component maps those recipe IDs to the local variants. A new browser capture should verify image dimensions, decode time, and scroll smoothness after this change.

The follow-up capture showed both variants loaded at 912 × 1,200 px. Tofu caprese measured 15 ms request / 14 ms decode promise; tomato bibim noodles measured 8 ms / 16 ms. That capture had zero long tasks and a 17 ms worst frame gap.

The full database scan found 1,156 recipes and 1,153 distinct image URLs. It generated 207 unique WebP files for 208 recipe IDs whose source images exceeded 1,200 px on an edge. The other 947 recipe image records were left as-is because their images already fit the target dimensions. One URL was the site root rather than an image (`recipe_id` 745), so it could not be converted; the UI now omits that invalid image URL. The generated cache contains 27.6 MB and lives in ignored `data/processed/recipe_thumbnails`; run `python etl/optimize_recipe_images.py` after setting up the database to regenerate it on another checkout or deployment.

## DevTools trace

The Chrome Performance capture narrows the selected pause to browser rendering work:

- The selected Bottom-up range attributes **2,371.9 ms (97.7%)** to `Commit`.
- `Scroll` accounts for **2.6 ms**, and the selected page function call accounts for **5.1 ms**.
- Across the full 16.45-second recording, DevTools reports **3,563 ms Painting** and **229 ms Scripting**.

This supports the finding that the pause is not spent in the app's scroll handler. It points toward rendering/commit work, but does not yet identify which visual layer or element causes it. The full-range painting total is cumulative and should not be presented as the duration of one pause. Chrome DevTools documents that Bottom-up aggregates time for an activity and its children; the selected event and range matter when interpreting these values ([Performance panel reference](https://developer.chrome.com/docs/devtools/performance/reference)).

## Next diagnostic step

All database image URLs have been scanned. High-resolution images now use local WebP thumbnails; images at or below the 1,200 px edge limit continue to use their original URLs. The cache is generated by `etl/optimize_recipe_images.py` and is not committed because it is stored under ignored `data/processed`.
